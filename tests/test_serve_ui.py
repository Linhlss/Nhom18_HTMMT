"""The dashboard server must never publish private folders of the checkout."""
import http.client
import importlib.util
from pathlib import Path
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'serve-ui.py'
spec = importlib.util.spec_from_file_location('serve_ui', SCRIPT)
serve_ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serve_ui)


class ServeUiTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ('he_thong/index.html', 'ui/dashboard.js', 'workload/configs/smoke.json', 'workload/server.py',
                     'ui/.hidden', '.local/ssh/id_ed25519', '.git/config', 'README.md', 'ui_private/x.txt'):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('FIXTURE ' + name)
        (self.root / 'ui/link.txt').symlink_to(self.root / '.local/ssh/id_ed25519')
        handler = type('Handler', (serve_ui.Handler,), {'root': self.root, 'log_message': lambda *a: None})
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def get(self, path, method='GET', host='127.0.0.1'):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=5)
        try:
            connection.putrequest(method, path, skip_host=True)
            connection.putheader('Host', host)
            connection.endheaders()
            response = connection.getresponse()
            return response.status, response.read(), dict(response.getheaders())
        finally:
            connection.close()

    def test_dashboard_files_are_served(self):
        for path in ('/he_thong/index.html', '/ui/dashboard.js', '/workload/configs/smoke.json', '/ui/dashboard.js?v=1'):
            with self.subTest(path=path):
                status, body, headers = self.get(path)
                self.assertEqual(status, 200)
                self.assertTrue(body.startswith(b'FIXTURE'))
                self.assertEqual(headers['Cache-Control'], 'no-store')
        status, _, headers = self.get('/')
        self.assertEqual((status, headers['Location']), (302, '/he_thong/index.html'))

    def test_private_files_and_listings_are_not_served(self):
        for path in ('/.local/ssh/id_ed25519', '/.git/config', '/README.md', '/workload/server.py', '/ui/.hidden',
                     '/ui/link.txt', '/ui/', '/he_thong', '/ui_private/x.txt', '/ui/../.local/ssh/id_ed25519',
                     '/ui/%2e%2e/.local/ssh/id_ed25519', '/ui/..%2f.git/config', '//.local/ssh/id_ed25519',
                     '/ui/..%5c.local%5cssh%5cid_ed25519', '/ui/%00'):
            for method in ('GET', 'HEAD'):
                with self.subTest(path=path, method=method):
                    status, body, _ = self.get(path, method)
                    self.assertEqual(status, 404)
                    self.assertNotIn(b'FIXTURE', body)

    def test_foreign_host_is_refused(self):
        for host in ('evil.example', '', '[::1'):
            with self.subTest(host=host):
                self.assertEqual(self.get('/he_thong/index.html', host=host)[0], 403)
        self.assertEqual(self.get('/he_thong/index.html', host='localhost:8080')[0], 200)


if __name__ == '__main__':
    unittest.main()
