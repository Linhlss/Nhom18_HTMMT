"""Starting after an abrupt shutdown must clean only this project's dead bridges."""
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
    """A minimal ovs-vsctl/ip stand-in which records every deletion."""
    def __init__(self):
        self.bridges = {name: {'other_config:datapath-id': f'"{i:016x}"', 'fail_mode': 'secure', 'external_ids:nhom18-session': f'"{SESSION}"', 'ports': ports_of(name)}
                        for i, name in enumerate(SWITCHES, 1)}
        self.bridges['lab-other'] = {'other_config:datapath-id': '"0000000000000009"', 'fail_mode': 'standalone', 'ports': []}
        self.interfaces = set()
        self.ip_error = None
        self.deletions = []

    def run(self, argv, check=True, timeout=15):
        out, rc, err = '', 0, ''
        if argv[0] == 'ip':
            rc = 0 if argv[-1] in self.interfaces else 1
            err = self.ip_error or (f'Device "{argv[-1]}" does not exist.' if rc else '')
            rc = 1 if self.ip_error else rc
        elif 'list-br' in argv:
            out = '\n'.join(self.bridges)
        elif 'list-ports' in argv:
            out = '\n'.join(self.bridges[argv[-1]]['ports'])
        elif 'get' in argv:
            out = self.bridges[argv[-2]].get(argv[-1], '')
        elif 'del-br' in argv:
            names = [argv[i + 1] for i, arg in enumerate(argv) if arg == 'del-br']
            self.deletions.append(names)
            for name in names:
                del self.bridges[name]
        else:
            raise AssertionError(argv)
        return subprocess.CompletedProcess(argv, rc, out + '\n', err)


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
        self.host.bridges['spine2']['ports'] = []
        self.assertEqual(runtime.remove_dead_bridges(), ['spine2'])

    def test_nothing_is_deleted_when_any_bridge_is_foreign(self):
        for key, value in (('other_config:datapath-id', '"00000000000000ff"'), ('other_config:datapath-id', ''),
                           ('fail_mode', 'standalone'), ('ports', ['eth0'])):
            with self.subTest(key=key, value=value):
                self.host.bridges['spine2'].update({'other_config:datapath-id': '"0000000000000004"',
                                                    'fail_mode': 'secure', 'ports': ports_of('spine2')})
                self.host.bridges['spine2'][key] = value
                with self.assertRaisesRegex(RuntimeError, 'does not belong'):
                    runtime.remove_dead_bridges()
                self.assertEqual(self.host.deletions, [])

    def test_an_empty_bridge_of_another_lab_is_kept_even_with_our_name_and_dpid(self):
        # Codex review of PR 21: name, DPID and fail mode alone cannot prove ownership.
        for mark in ('', 'not-a-session', '0123456789ABCDEF'):
            with self.subTest(mark=mark):
                self.host.bridges['spine2'].update({'ports': [], 'external_ids:nhom18-session': mark})
                with self.assertRaisesRegex(RuntimeError, 'without the mark.*ovs-vsctl list bridge spine2'):
                    runtime.remove_dead_bridges()
                self.assertEqual(self.host.deletions, [])

    def test_bridges_of_two_sessions_are_kept(self):
        self.host.bridges['spine2']['external_ids:nhom18-session'] = 'f' * 16
        with self.assertRaisesRegex(RuntimeError, 'different sessions'):
            runtime.remove_dead_bridges()
        self.assertEqual(self.host.deletions, [])

    def test_nothing_is_deleted_when_an_interface_state_is_unknown(self):
        self.host.ip_error = 'RTNETLINK answers: Operation not permitted'
        with self.assertRaisesRegex(RuntimeError, 'Cannot tell'):
            runtime.remove_dead_bridges()
        self.assertEqual(self.host.deletions, [])

    def test_nothing_is_deleted_while_an_interface_is_alive(self):
        # Even when OVS no longer lists the port, a live kernel interface means a testbed may be running.
        self.host.bridges['leaf1']['ports'] = []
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
