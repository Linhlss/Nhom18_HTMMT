#!/usr/bin/python3
"""Additional real VM HTTP edge cases. Requires an idle testbed; owns its own session."""
import argparse
import concurrent.futures
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('web_acceptance', ROOT / 'scripts/verify-web-backend.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    args.benchmark = False
    args.fault_injection = False
    if sys.platform != 'linux' or os.geteuid() != 0:
        parser.error('Run with sudo in Ubuntu VM')
    test = module.Acceptance(args)
    test.report['edge_driver_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    code = 0
    try:
        test.ready()
        test.check('edge-testbed-initially-idle', not test.network().get('available'))
        started = test.operation('/api/v1/network/start', {'profile': 'A', 'actor': 'codex-edge-test'})
        test.check('edge-start-network', started['state'] == 'succeeded', started)
        test.owned_session = started['result']['session_id']
        base = test.config(3)
        cfg = base['config']
        cfg['network']['clients'].reverse()
        cfg['network']['servers'].reverse()
        cfg['config_id'] = 'ordered_edge_' + uuid.uuid4().hex[:12]
        cfg['execution']['warmup_sec'] = 1
        status, record, _ = test.http('POST', '/api/v1/configs', cfg)
        test.check('edge-config-reordered-saved', status == 201, record if status != 201 else None)
        job, _ = test.start(record, 'A')
        done = test.wait(job['run_id'], run=True)
        test.owned_run = None
        test.check('three-flow-cap-and-assignment', done['state'] == 'succeeded'
                   and done['result']['total_requests'] == 9
                   and [(f['client_host'], f['server_host']) for f in done['result']['flows']] == [('c2', 'a2'), ('c1', 'a1'), ('c2', 'a2')], done)
        status, metrics, _ = test.http('GET', f'/api/v1/runs/{job["run_id"]}/metrics')
        test.check('warmup-only-no-measurement-fallback', status == 200 and metrics['data']['measurement_rows'] == 0
                   and metrics['data']['app_response_mean_ms'] is None and metrics['data']['app_response_p95_ms'] is None, metrics)
        test.assert_idle()
        record = test.config(2, duration=20, count=80)
        network = test.network()
        payload = dict(config_record_id=record['config_record_id'], profile='A', expected_session_id=network['session_id'],
                       expected_network_config_hash=network['config_hash'])
        key = uuid.uuid4().hex
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            requests = list(pool.map(lambda _: test.http('POST', '/api/v1/runs', payload, key), range(8)))
        identities = {body.get('run_id') for _, body, _ in requests}
        if len(identities) == 1 and None not in identities:
            test.owned_run = next(iter(identities))
        test.check('eight-concurrent-http-retries-one-run', len(identities) == 1 and None not in identities
                   and sum(status == 202 for status, _, _ in requests) == 1
                   and all(status in (200, 202) for status, _, _ in requests), {'ids': list(identities), 'statuses': [r[0] for r in requests]})
        test.http('POST', f'/api/v1/runs/{test.owned_run}/cancel')
        done = test.wait(test.owned_run, run=True)
        test.owned_run = None
        test.check('early-cancel-after-concurrent-start', done['state'] == 'cancelled' and done['cleanup']['verified'], done)
        test.assert_idle()
        test.report['status'] = 'passed'
    except Exception as error:
        test.report.update(status='failed', error=str(error))
        print(str(error), file=sys.stderr)
        code = 1
    finally:
        try:
            test.finish()
        except Exception as error:
            test.report['cleanup_error'] = str(error)
            test.save()
            print(str(error), file=sys.stderr)
            code = 1
    return code


if __name__ == '__main__':
    raise SystemExit(main())
