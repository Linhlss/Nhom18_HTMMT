"""Small client of the local API, shared by the QA scripts beside it. Runs as root in the Ubuntu VM.

It reads the token from /etc/nhom18/api.token and never prints it.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import uuid

API = 'http://127.0.0.1:8080/api/v1'
TOKEN_FILE = Path('/etc/nhom18/api.token')
RELEASE = Path('/opt/nhom18/current')
TERMINAL = {'succeeded', 'failed', 'cancelled', 'recovery_required'}


def arguments(doc):
    """Every QA script takes a new output directory and the operator's approval to switch between A and B."""
    parser = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', type=Path, required=True, help='new directory for the results')
    parser.add_argument('--confirm-apply', action='store_true', required=True, help='the operator approves switching between A and B')
    args = parser.parse_args()
    if sys.platform != 'linux' or os.geteuid() != 0:
        parser.error('run with sudo in the Ubuntu VM')
    if args.out.exists():
        parser.error(f'{args.out} already exists')
    return args


def http(path, payload=None):
    """(status code, body) of one request. A payload makes it a POST."""
    headers, raw = {'Authorization': 'Bearer ' + TOKEN_FILE.read_text().strip()}, None
    if payload is not None:
        raw = json.dumps(payload).encode()
        headers.update({'Content-Type': 'application/json', 'Idempotency-Key': uuid.uuid4().hex})
    try:
        with urlopen(Request(API + path, raw, headers), timeout=15) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


def wait(kind, job, limit=200):
    end = time.monotonic() + limit
    while time.monotonic() < end:
        current = http(f'/{kind}/{job["job_id"]}')[1]
        if current['state'] in TERMINAL:
            return current
        time.sleep(.4)
    raise SystemExit(f'Timed out waiting for {job["job_id"]}')


def net():
    return http('/network/status')[1]


def exp():
    """The session and configuration which an operation expects, as the dashboard sends them."""
    status = net()
    return {'expected_session_id': status['session_id'], 'expected_network_config_hash': status['config_hash']}


def op(name, **body):
    """A network operation, finished. A refusal comes back as {'state': 'rejected', ...}."""
    code, job = http(f'/network/{name}', dict(body, actor='qa-script'))
    return wait('operations', job) if code in (200, 202) else {'state': 'rejected', 'http': code, 'error': job.get('error')}


def run(record, profile):
    code, job = http('/runs', dict(exp(), config_record_id=record, profile=profile))
    return wait('runs', job) if code in (200, 202) else {'state': 'rejected', 'http': code, 'error': job.get('error')}


def testbed_at(profile):
    """Start the testbed or switch it, so a script does not depend on what ran before it."""
    status = net()
    if not status.get('available'):
        job = op('start', profile=profile)
    elif status['profile'] != profile:
        job = op('decisions', **exp(), profile=profile, decision='apply', confirmed=True)
    else:
        return None
    if job['state'] != 'succeeded' or net().get('profile') != profile:
        raise SystemExit(f'The testbed could not be brought to profile {profile}: {job.get("error")}')
    return job['job_id']


def release():
    return (RELEASE / 'RELEASE_SHA').read_text().strip()


def boot_id():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


def utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
