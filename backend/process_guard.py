#!/usr/bin/python3
"""Register a process identity durably before exec, including namespace commands.

Internal only. The root worker chooses directory/argv from its protected release.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.web.common import atomic_json


def identity(pid):
    try:
        fields = Path(f'/proc/{pid}/stat').read_text().rsplit(') ', 1)[1].split()
        return {'pid': int(pid), 'pgid': int(fields[2]), 'start_ticks': int(fields[19]),
                'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(), 'state': fields[0]}
    except (FileNotFoundError, ProcessLookupError):
        return None


def matches(record):
    current = identity(record['pid'])
    return current is not None and current['state'] != 'Z' and all(current[k] == record[k] for k in ('pid', 'pgid', 'start_ticks', 'boot_id'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', required=True)
    parser.add_argument('--label', required=True)
    parser.add_argument('argv', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', args.label):
        parser.error('Invalid internal process label')
    argv = args.argv[1:] if args.argv[:1] == ['--'] else args.argv
    if not argv:
        parser.error('Missing command')
    record = identity(os.getpid())
    record.update(label=args.label, argv=argv)
    directory = Path(args.directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Shared launch lock closes the register/check/exec race with recovery cleanup.
    # Python opens descriptors non-inheritable, so exec releases this lock.
    launch = os.open(directory / 'launch.lock', os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(launch, fcntl.LOCK_SH)
    atomic_json(directory / f'{args.label}-{os.getpid()}.json', record)
    if (directory / 'cancel').exists():
        return 130
    os.execv(argv[0], argv)


if __name__ == '__main__':
    raise SystemExit(main())
