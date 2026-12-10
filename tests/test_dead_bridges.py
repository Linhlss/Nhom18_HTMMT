"""Starting after an abrupt shutdown must clean only this project's dead bridges."""
import json
import socket
import socketserver
import subprocess
import tempfile
import unittest
from unittest import mock

from control import networkctl
from topology import runtime
from topology.model import LINKS, SWITCHES, flow_rules


SESSION = '0123456789abcdef'


def ports_of(switch):
    return sorted(f'{node}-eth{port}' for left, right, lp, rp, *_ in LINKS
                  for node, port in ((left, lp), (right, rp)) if node == switch)


class FakeHost:
    """A minimal OVSDB/ip stand-in which records every deletion."""
    def __init__(self):
        self.bridges, self.interfaces, self.ip_error, self.deletions = {}, set(), None, []
        for i, name in enumerate(SWITCHES, 1):
            self.add(name, f'{i:016x}', ports_of(name), SESSION)
        self.add('lab-other', '0000000000000009', [], '', 'standalone')
        self.before_delete = lambda: None

    def add(self, name, dpid, ports, owner, fail_mode='secure'):
        ids = [['nhom18-session', owner]] if owner else []
        self.bridges[name] = {'_uuid': ['uuid', f'{name}-{len(self.bridges)}-{dpid}-{owner}'], 'name': name, 'external_ids': ['map', ids],
                              'other_config': ['map', [['datapath-id', dpid]] if dpid else []], 'fail_mode': fail_mode,
                              'ports': ['set', [['uuid', port] for port in (*ports, name)]]}

    def run(self, argv, check=True, timeout=15):
        if argv[0] == 'ip':
            rc = 0 if argv[-1] in self.interfaces and not self.ip_error else 1
            return subprocess.CompletedProcess(argv, rc, '', self.ip_error or f'Device "{argv[-1]}" does not exist.')
        if argv[0] != 'ovsdb-client':
            raise AssertionError(argv)
        return subprocess.CompletedProcess(argv, 0, json.dumps(self.transact(json.loads(argv[-1])[1:])), '')

    def transact(self, operations):
        if operations[-1]['op'] == 'mutate':
            self.before_delete()
        results = []
        for operation in operations:
            if operation['op'] == 'select':
                rows = list(self.bridges.values()) if operation['table'] == 'Bridge' else [
                    {'_uuid': uuid, 'name': uuid[1]} for row in self.bridges.values() for uuid in row['ports'][1]]
                results.append({'rows': [{column: row[column] for column in operation['columns']} for row in rows]})
            elif operation['op'] == 'wait':
                [[column, _, uuid]] = operation['where']
                now = [{c: row[c] for c in operation['columns']} for row in self.bridges.values() if row[column] == uuid]
                if now != operation['rows']:
                    return results + [{'error': 'timed out', 'details': '"where" clause test failed'}]
                results.append({})
            else:
                [[column, action, [_, uuids]]] = operation['mutations']
                assert (operation['table'], column, action) == ('Open_vSwitch', 'bridges', 'delete')
                gone = [name for name, row in self.bridges.items() if row['_uuid'] in uuids]
                self.deletions.append(gone)
                for name in gone:
                    del self.bridges[name]
                results.append({'count': 1})
        return results


class DeadBridgeTests(unittest.TestCase):
    def setUp(self):
        self.host = FakeHost()
        patch = mock.patch.object(runtime, 'run', self.host.run)
        patch.start()
        self.addCleanup(patch.stop)

    def test_reboot_leftovers_are_removed_in_one_transaction(self):
        self.assertEqual(runtime.remove_dead_bridges(), list(SWITCHES))
        self.assertEqual(self.host.deletions, [list(SWITCHES)])
        self.assertEqual(list(self.host.bridges), ['lab-other'])
        self.assertEqual(runtime.remove_dead_bridges(), [])

    def test_partial_leftovers_are_removed(self):
        for name in SWITCHES[:3]:
            del self.host.bridges[name]
        self.host.add('spine2', '0000000000000004', [], SESSION)
        self.host.bridges['spine2']['ports'] = ['uuid', 'spine2']  # a set of one element is sent bare
        with mock.patch.object(self.host, 'transact', wraps=self.host.transact) as transact:
            transact.side_effect = lambda ops: ([{'rows': [self.host.bridges['spine2']]}, {'rows': [{'_uuid': ['uuid', 'spine2'], 'name': 'spine2'}]}]
                                                if ops[0]['op'] == 'select' else mock.DEFAULT)
            self.assertEqual(runtime.remove_dead_bridges(), ['spine2'])
        self.assertEqual(self.host.deletions, [['spine2']])

    def test_nothing_is_deleted_when_any_bridge_is_foreign(self):
        for dpid, ports, fail_mode in (('00000000000000ff', [], 'secure'), ('', [], 'secure'), ('0000000000000004', [], 'standalone'),
                                       ('0000000000000004', [], ['set', []]), ('0000000000000004', ['eth0'], 'secure')):
            with self.subTest(dpid=dpid, ports=ports, fail_mode=fail_mode):
                self.host.add('spine2', dpid, ports, SESSION, fail_mode)
                with self.assertRaisesRegex(RuntimeError, 'does not belong'):
                    runtime.remove_dead_bridges()
                self.assertEqual(self.host.deletions, [])

    def test_an_empty_bridge_of_another_lab_is_kept_even_with_our_name_and_dpid(self):
        # Codex review of PR 21: name, DPID and fail mode alone cannot prove ownership.
        for mark in ('', 'not-a-session', '0123456789ABCDEF'):
            with self.subTest(mark=mark):
                self.host.add('spine2', '0000000000000004', [], mark)
                with self.assertRaisesRegex(RuntimeError, 'without the mark.*ovs-vsctl list bridge spine2'):
                    runtime.remove_dead_bridges()
                self.assertEqual(self.host.deletions, [])

    def test_bridges_of_two_sessions_are_kept(self):
        self.host.add('spine2', '0000000000000004', [], 'f' * 16)
        with self.assertRaisesRegex(RuntimeError, 'different sessions'):
            runtime.remove_dead_bridges()
        self.assertEqual(self.host.deletions, [])

    def test_a_bridge_replaced_or_changed_after_the_check_is_kept(self):
        # Codex re-review of PR 21: another lab takes over the name between the check and the deletion.
        def replace():
            del self.host.bridges['spine2']
            self.host.add('spine2', '0000000000000004', [], '')

        def relabel():
            self.host.bridges['spine2']['external_ids'] = ['map', []]

        def extend():
            self.host.bridges['spine2']['ports'] = ['set', [['uuid', 'eth0']]]

        for change in (replace, relabel, extend, lambda: self.host.bridges.pop('spine2')):
            with self.subTest(change=change):
                self.host.add('spine2', '0000000000000004', ports_of('spine2'), SESSION)
                self.host.before_delete = change
                with self.assertRaisesRegex(RuntimeError, 'changed while they were being checked, so none was deleted'):
                    runtime.remove_dead_bridges()
                self.assertEqual(self.host.deletions, [])
                self.assertIn('leaf1', self.host.bridges)

    def test_nothing_is_deleted_when_an_interface_state_is_unknown(self):
        self.host.ip_error = 'RTNETLINK answers: Operation not permitted'
        with self.assertRaisesRegex(RuntimeError, 'Cannot tell'):
            runtime.remove_dead_bridges()
        self.assertEqual(self.host.deletions, [])

    def test_nothing_is_deleted_while_an_interface_is_alive(self):
        # Even when OVS no longer lists the port, a live kernel interface means a testbed may be running.
        self.host.add('leaf1', '0000000000000001', [], SESSION)
        self.host.interfaces = {'leaf1-eth2'}
        with self.assertRaisesRegex(RuntimeError, 'live interfaces'):
            runtime.remove_dead_bridges()
        self.assertEqual(self.host.deletions, [])


class StartMessageTests(unittest.TestCase):
    def test_the_operator_sees_why_a_start_was_refused(self):
        log = ('*** Error: Warning: sch_htb: quantum is big\n{"event": "dead_bridges_removed", "bridges": []}\n'
               '{"success": false, "error": "Bridge spine2 already exists without the mark"}\n')
        self.assertEqual(networkctl.failure_reason(log), 'Bridge spine2 already exists without the mark')
        self.assertIsNone(networkctl.failure_reason('*** Error: Warning: sch_htb'))


class ControlSocketTests(unittest.TestCase):
    def test_a_burst_of_requests_waits_instead_of_failing(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as directory:
            path = directory + '/s'
            with networkctl.ControlServer(path, socketserver.StreamRequestHandler):  # bound, but not accepting yet
                clients = []
                try:
                    for _ in range(40):
                        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                        clients.append(client)
                        client.settimeout(2)
                        client.connect(path)
                finally:
                    for client in clients:
                        client.close()


class DatapathStatusTests(unittest.TestCase):
    """An Open vSwitch restart leaves the daemon alive but the switches empty."""
    def setUp(self):
        self.net = runtime.Network('/nonexistent')
        self.net.profile = 'A'
        self.flows = {s: '\n'.join(flow_rules('A')[s]) for s in SWITCHES}
        self.limits = True
        self.net.dumps = lambda: self.flows
        patch = mock.patch.object(runtime, 'run', self.run_command)
        patch.start()
        self.addCleanup(patch.stop)

    def run_command(self, argv, check=True, timeout=15):
        out = ''
        if argv[0] == 'tc' and self.limits:
            rate = next(rate for left, right, lp, rp, rate, *_ in LINKS
                        if argv[-1] in (f'{left}-eth{lp}', f'{right}-eth{rp}'))
            out = f'class htb 5:1 root prio 0 rate {rate}Mbit ceil {rate}Mbit burst 15Kb\n'
        return subprocess.CompletedProcess(argv, 0, out, '')

    def test_healthy_switches(self):
        status = self.net.status()
        self.assertTrue(status['success'])
        self.assertEqual((status['datapath_ok'], status['datapath_problems']), (True, []))

    def test_lost_rules_and_limits_are_reported(self):
        self.flows = dict.fromkeys(SWITCHES, 'OFPST_FLOW reply (OF1.3) (xid=0x2):')
        self.limits = False
        status = self.net.status()
        self.assertTrue(status['success'])  # the daemon itself still answers, so Stop remains possible
        self.assertIs(status['datapath_ok'], False)
        text = ' '.join(status['datapath_problems'])
        for expected in (*SWITCHES, 'leaf1-eth2: 25 Mbit/s', 'leaf2-eth3: 100 Mbit/s'):
            self.assertIn(expected, text)
        self.assertNotIn('c1-eth0', text)

    def test_wrong_profile_rules_are_reported(self):
        self.flows = {s: '\n'.join(flow_rules('B')[s]) for s in SWITCHES}
        self.assertIs(self.net.status()['datapath_ok'], False)


if __name__ == '__main__':
    unittest.main()
