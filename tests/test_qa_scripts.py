"""The QA scripts must run from the repository alone, without files which exist only on one VM."""
from pathlib import Path
import subprocess
import runpy
import sys
import tempfile
import unittest
from unittest import mock

QA = Path(__file__).resolve().parents[1] / 'scripts' / 'qa'
SCRIPTS = sorted(path for path in QA.glob('*.py') if path.name not in {'vmapi.py', 'pcap.py'})


class QaScriptTests(unittest.TestCase):
    def run_script(self, path, *arguments):
        with tempfile.TemporaryDirectory() as elsewhere:
            return subprocess.run([sys.executable, '-B', str(path), *arguments], cwd=elsewhere, capture_output=True, text=True, timeout=30)

    def test_every_script_starts_from_any_directory(self):
        self.assertEqual([path.name for path in SCRIPTS], ['bridge_race.py', 'operator_cycle.py', 'qa07.py', 'qa13_24.py'])
        for path in SCRIPTS:
            with self.subTest(path=path.name):
                result = self.run_script(path, '--help')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn('/var/tmp/nhom18-check', path.read_text())

    def test_switching_profiles_needs_the_operators_approval(self):
        for name in ('operator_cycle.py', 'qa07.py', 'qa13_24.py'):
            result = self.run_script(QA / name, '--out', '/nonexistent/out')
            self.assertEqual(result.returncode, 2)
            self.assertIn('--confirm-apply', result.stderr)

    def test_the_testbed_is_brought_to_the_profile_from_any_state(self):
        with mock.patch.object(sys, 'path', [str(QA), *sys.path]):
            import vmapi
        def state(profile):
            return {'available': profile is not None, 'profile': profile, 'session_id': 's', 'config_hash': 'h'}
        for before, expected in ((None, ['start']), ('B', ['decisions']), ('A', [])):
            with self.subTest(before=before):
                current, asked = [before], []

                def op(name, **body):
                    asked.append(name)
                    current[0] = body['profile']
                    return {'state': 'succeeded', 'job_id': 'j'}

                with mock.patch.object(vmapi, 'net', lambda: state(current[0])), mock.patch.object(vmapi, 'op', op):
                    vmapi.testbed_at('A')
                self.assertEqual(asked, expected)
        with mock.patch.object(vmapi, 'net', lambda: state('B')), mock.patch.object(vmapi, 'op', lambda *a, **k: {'state': 'rejected', 'error': 'busy'}):
            with self.assertRaisesRegex(SystemExit, 'busy'):
                vmapi.testbed_at('A')


    def test_bridge_cleanup_selects_and_detaches_only_owned_uuids(self):
        script = runpy.run_path(str(QA / 'bridge_race.py'))
        owner = 'this-invocation'
        condition = ['external_ids', 'includes', ['map', [['nhom18-bridge-race', owner]]]]
        owned_uuid = ['uuid', 'owned']
        with mock.patch.object(script['runtime'], 'ovsdb', side_effect=[
                [{'rows': [{'_uuid': owned_uuid}]}], [{}, {'count': 1}]]) as ovsdb:
            script['delete_owned_bridges'](owner)
        select, = ovsdb.call_args_list[0].args
        self.assertEqual(select['where'], [condition])
        guard, detach = ovsdb.call_args_list[1].args
        self.assertEqual(guard['where'], [['_uuid', '==', owned_uuid], condition])
        self.assertEqual(detach['mutations'], [['bridges', 'delete', ['set', [owned_uuid]]]])
        with mock.patch.object(script['runtime'], 'ovsdb', return_value=[{'rows': []}]) as ovsdb:
            script['delete_owned_bridges'](owner)
        self.assertEqual(ovsdb.call_count, 1)

    def test_a_path_requires_two_captures_including_a_readable_empty_capture(self):
        pcap = runpy.run_path(str(QA / 'pcap.py'))
        matches_profile = pcap['matches_profile']
        spine1 = {'interface': 'spine1-eth1', 'packet_count_by_direction': {'10.18.1.10 -> 10.18.3.11': 1,
                                                                          '10.18.2.10 -> 10.18.3.11': 1}}
        spine2 = {'interface': 'spine2-eth1', 'packet_count_by_direction': {}}
        self.assertTrue(matches_profile([spine1, spine2], 'A'))
        self.assertFalse(matches_profile([spine1], 'A'))
        self.assertFalse(matches_profile([spine1, spine1], 'A'))
        spine2['packet_count_by_direction']['10.18.9.10 -> 10.18.3.11'] = 1
        self.assertFalse(matches_profile([spine1, spine2], 'A'))

    def test_capture_failure_cannot_be_interpreted_as_zero_packets(self):
        pcap = runpy.run_path(str(QA / 'pcap.py'))
        capture_log = 'listening on spine2-eth1, link-type EN10MB\n0 packets captured\n0 packets dropped by kernel\n'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'empty.pcap'
            with self.assertRaisesRegex(RuntimeError, 'did not finish cleanly'):
                pcap['read_capture'](path, 124, capture_log)
            path.touch()
            with mock.patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')) as decode:
                self.assertEqual(pcap['read_capture'](path, 124, capture_log), {})
                self.assertTrue(decode.call_args.kwargs['check'])
            with mock.patch.object(subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'tcpdump')):
                with self.assertRaises(subprocess.CalledProcessError):
                    pcap['read_capture'](path, 124, capture_log)
            for code, log in ((1, capture_log), (124, 'tcpdump failed'), (0, capture_log),
                              (124, capture_log.replace('0 packets dropped', '1 packet dropped'))):
                with self.subTest(code=code, log=log), self.assertRaisesRegex(RuntimeError, 'did not finish cleanly'):
                    pcap['read_capture'](path, code, log)


if __name__ == '__main__':
    unittest.main()
