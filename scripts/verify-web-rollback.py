#!/usr/bin/python3
"""HTTP Apply rollback and unknown-profile recovery on a session this script owns.

Deliberately breaks only its own testbed. Restores its link/firewall rule and stops its session.
"""
import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from control import networkctl
spec = importlib.util.spec_from_file_location('web_acceptance', ROOT / 'scripts/verify-web-backend.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    args.benchmark = args.fault_injection = False
    if os.geteuid() != 0 or sys.platform != 'linux':
        parser.error('Run with sudo inside Ubuntu VM')
    test = module.Acceptance(args)
    test.report['rollback_driver_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    code = 0
    link_down = firewall_rule = False
    rule = ['FORWARD', '-p', 'icmp', '-j', 'REJECT', '--reject-with', 'icmp-host-unreachable']
    try:
        test.ready()
        test.check('rollback-initially-idle', not test.network().get('available'))
        started = test.operation('/api/v1/network/start', {'profile': 'A', 'actor': 'rollback-acceptance'})
        test.check('rollback-started-owned-A', started['state'] == 'succeeded', started)
        test.owned_session = started['result']['session_id']
        test.command('break-only-owned-spine2-link', ['ip', 'link', 'set', 'spine2-eth1', 'down'])
        link_down = True
        applied = test.operation('/api/v1/network/decisions', dict(test.expected(), profile='B', decision='apply', confirmed=True))
        outcome = (applied.get('result') or {}).get('outcome', {})
        test.check('apply-fails-and-rolls-back-A', applied['state'] == 'failed' and outcome.get('rollback_ok') is True
                   and applied['result']['after']['profile'] == 'A', applied)
        test.command('restore-owned-spine2-link', ['ip', 'link', 'set', 'spine2-eth1', 'up'])
        link_down = False
        rejected = networkctl.request({'action': 'exec', 'host': 'fw', 'argv': ['iptables', '-I', *rule], 'timeout': 10}, timeout=15)
        test.check('inject-owned-firewall-verification-failure', rejected.get('success'), rejected)
        firewall_rule = True
        applied = test.operation('/api/v1/network/decisions', dict(test.expected(), profile='B', decision='apply', confirmed=True))
        outcome = (applied.get('result') or {}).get('outcome', {})
        test.check('failed-rollback-exposes-unknown-profile', applied['state'] == 'failed' and outcome.get('rollback_ok') is False
                   and applied['result']['after']['profile'] is None and applied['result']['after']['config_hash'] is None, applied)
        restored = networkctl.request({'action': 'exec', 'host': 'fw', 'argv': ['iptables', '-D', *rule], 'timeout': 10}, timeout=15)
        test.check('restore-owned-firewall-rule', restored.get('success'), restored)
        firewall_rule = False
        stopped = test.operation('/api/v1/network/stop', test.expected())
        test.check('stop-owned-unknown-profile-with-null-hash', stopped['state'] == 'succeeded', stopped)
        test.owned_session = None
        test.report['status'] = 'passed'
    except Exception as error:
        test.report.update(status='failed', error=str(error))
        print(str(error), file=sys.stderr, flush=True)
        code = 1
    finally:
        try:
            current = test.network()
            if current.get('session_id') == test.owned_session:
                if link_down:
                    subprocess.run(['ip', 'link', 'set', 'spine2-eth1', 'up'], check=True)
                if firewall_rule:
                    networkctl.request({'action': 'exec', 'host': 'fw', 'argv': ['iptables', '-D', *rule], 'timeout': 10}, timeout=15)
            test.finish()
        except Exception as error:
            test.report['cleanup_error'] = str(error)
            test.save()
            print('Inspect owned testbed cleanup: ' + str(error), file=sys.stderr)
            code = 1
    return code


if __name__ == '__main__':
    raise SystemExit(main())
