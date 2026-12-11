"""The QA scripts must run from the repository alone, without files which exist only on one VM."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

QA = Path(__file__).resolve().parents[1] / 'scripts' / 'qa'
SCRIPTS = sorted(path for path in QA.glob('*.py') if path.name != 'vmapi.py')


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


if __name__ == '__main__':
    unittest.main()
