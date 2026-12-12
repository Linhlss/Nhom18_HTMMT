#!/usr/bin/env python3
"""Serve only the NetLab dashboard files on localhost.

Do not use `python3 -m http.server` at the repository root: it also publishes .local/ (VM SSH key,
backup key) and .git/ to every program on this computer. This server answers only for the folders
below, only on loopback, and only when the request names a loopback host.
"""
import argparse
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
HOME = '/he_thong/index.html'
PUBLIC = ('he_thong', 'ui', 'workload/configs')
HOSTS = ('127.0.0.1', 'localhost')


def public_file(root, url_path):
    """Return the served file for a URL path, or None when it must not be published."""
    relative = unquote(urlsplit(url_path).path).lstrip('/')
    if '\\' in relative or '\x00' in relative:
        return None
    root = Path(root).resolve()
    # resolve() follows symlinks and "..", so the check below sees the real target.
    target = (root / relative).resolve()
    if not any(target.is_relative_to(root / folder) for folder in PUBLIC):
        return None
    if any(part.startswith('.') for part in target.relative_to(root).parts):
        return None
    return target if target.is_file() else None


class Handler(SimpleHTTPRequestHandler):
    root = ROOT
    # Windows may map .js to text/plain in its registry.
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json'}

    def send_head(self):
        try:
            host = urlsplit('//' + self.headers.get('Host', '')).hostname
        except ValueError:
            host = None
        if host not in HOSTS:
            self.send_error(HTTPStatus.FORBIDDEN, 'Use 127.0.0.1 or localhost')
            return None
        if urlsplit(self.path).path == '/':
            self.send_response(HTTPStatus.FOUND)
            self.send_header('Location', HOME)
            self.end_headers()
            return None
        if public_file(self.root, self.path) is None:
            self.send_error(HTTPStatus.NOT_FOUND)
            return None
        return super().send_head()

    def translate_path(self, path):
        target = public_file(self.root, path)
        return str(target) if target else str(self.root / '.not-public')

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        super().end_headers()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--port', type=int, default=8080)
    args = parser.parse_args(argv)
    try:
        server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    except OSError as error:
        print(f'Không mở được cổng {args.port}: {error}', file=sys.stderr)
        return 1
    print(f'NetLab: http://127.0.0.1:{server.server_address[1]}{HOME}  (Ctrl+C để dừng)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
