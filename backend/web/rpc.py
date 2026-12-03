"""Bounded local RPC client. No generic command or networkctl socket forwarding."""
import json
import socket
from backend.web.common import ServiceError, dumps

MAX_MESSAGE = 2_000_000


class WorkerClient:
    def __init__(self, path):
        self.path = str(path)

    def call(self, action, **fields):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(5)
                sock.connect(self.path)
                sock.sendall((dumps(dict(action=action, **fields)) + '\n').encode())
                with sock.makefile('rb') as stream:
                    raw = stream.readline(MAX_MESSAGE + 1)
                    if len(raw) > MAX_MESSAGE or not raw.endswith(b'\n'):
                        raise ValueError('Invalid worker response size/framing')
                    response = json.loads(raw)
            if not response.get('ok'):
                error = response['error']
                raise ServiceError(error['code'], error['message'], error.get('status', 503), error.get('details'))
            return response['data']
        except ServiceError:
            raise
        except (OSError, ValueError, KeyError) as error:
            raise ServiceError('worker_unavailable', 'Local worker is unavailable', 503) from error
