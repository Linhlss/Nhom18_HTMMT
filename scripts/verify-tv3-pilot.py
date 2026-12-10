#!/usr/bin/env python3
"""Run one guarded A/B pilot through the Ubuntu VM's existing localhost API."""
import argparse
import json
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import uuid

ROOT = Path(__file__).resolve().parents[1]
TERMINAL = {'succeeded', 'failed', 'cancelled', 'recovery_required'}
ACTOR = 'TV1-TV3-pilot'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--confirm-apply', action='store_true', required=True)
    args = parser.parse_args()
    token = Path('/etc/nhom18/api.token').read_text().strip()
    args.out.mkdir(mode=0o700)

    def save(name, obj):
        (args.out / (name + '.json')).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')

    def http(path, payload=None, expected=200):
        headers = {'Authorization': 'Bearer ' + token}
        raw = None if payload is None else json.dumps(payload).encode()
        if raw is not None:
            headers.update({'Content-Type': 'application/json', 'Idempotency-Key': uuid.uuid4().hex})
        try:
            with urlopen(Request('http://127.0.0.1:8080/api/v1' + path, raw, headers), timeout=12) as response:
                body, code = json.load(response), response.status
        except HTTPError as error:
            body, code = json.load(error), error.code
        if code != expected:
            save('http-error', {'path': path, 'status': code, 'response': body})
            raise RuntimeError(f'{path} returned HTTP {code}, expected {expected}')
        return body

    def idle():
        net = http('/network/status')
        groups = (http('/runs')['runs'], http('/operations')['operations'])
        require(all(job['state'] in TERMINAL - {'recovery_required'} for group in groups for job in group),
                'An active or unreconciled job already exists')
        require(net.get('active_commands', 0) == 0, 'Namespace commands are already active')
        if net.get('available'):
            journal = json.loads(Path('/var/lib/nhom18-worker/state/journal.json').read_text())
            require(journal['owned_session_id'] == net['session_id'], 'Testbed does not belong to the installed worker')
        return net

    def wait(kind, submit, name):
        deadline = time.monotonic() + 150
        while time.monotonic() < deadline:
            job = http(f'/{kind}/{submit["job_id"]}')
            if job['state'] in TERMINAL:
                save(name, job)
                require(job['state'] == 'succeeded', f'{name} failed: {job.get("error")}')
                return job
            time.sleep(.3)
        raise RuntimeError(f'Timed out waiting for {name}: {submit["job_id"]}')

    try:
        http('/health/ready')
        config = json.loads((ROOT / 'workload/configs/example-benchmark-4flow.json').read_text())
        config.update(config_id='tv3_pilot_' + uuid.uuid4().hex[:12],
                      description='Pilot kiểm tra collector, cảnh báo và Compare ở cùng tải A/B.')
        config['execution'].update(warmup_sec=2, duration_sec=15)
        record = http('/configs', config, 201)
        save('config', record)
        runs = {}
        measured = {}
        for profile in ('A', 'B'):
            net = idle()
            if not net.get('available'):
                wait('operations', http('/network/start', {'profile': profile, 'actor': ACTOR}, 202), f'start-{profile}')
            elif net['profile'] != profile:
                decision = {'expected_session_id': net['session_id'], 'expected_network_config_hash': net['config_hash'],
                            'actor': ACTOR, 'profile': profile, 'decision': 'apply', 'confirmed': args.confirm_apply}
                wait('operations', http('/network/decisions', decision, 202), f'apply-{profile}')
            net = idle()
            require(net['available'] and net['profile'] == profile, f'Expected profile {profile}')
            expected = {'expected_session_id': net['session_id'], 'expected_network_config_hash': net['config_hash']}
            verification = wait('operations', http('/network/verify', dict(expected, actor=ACTOR), 202), f'verify-{profile}')
            require(verification['result']['outcome']['success'] is True, f'Verify failed for {profile}')
            runs[profile] = wait('runs', http('/runs', dict(expected, profile=profile,
                                         config_record_id=record['config_record_id']), 202), f'run-{profile}')
            run_id = runs[profile]['job_id']
            measured[profile] = {}
            for kind in ('metrics', 'telemetry', 'alerts', 'recommendations'):
                data = http(f'/runs/{run_id}/{kind}')
                save(f'{profile}-{kind}', data)
                require(data.get('data_status') == 'ready', f'{profile} {kind} is {data.get("data_status")}')
                measured[profile][kind] = data['data']
            links = {row['link_name'] for row in measured[profile]['telemetry']['link_metrics'] if row['value_status'] == 'ok'}
            require(len(links) == 10, f'{profile} did not report ten valid links')
            paths = measured[profile]['telemetry']['paths']
            require(paths['c1']['spine'] == 'spine1' and paths['c2']['spine'] == ('spine1' if profile == 'A' else 'spine2'),
                    f'Unexpected measured paths for {profile}')
        require(any(a['link_name'] in ('leaf1-spine1', 'spine1-leaf2') for a in measured['A']['alerts']),
                'A did not raise a measured Spine 1 high-utilization alert')
        require(any(r.get('suggested_profile') == 'B' for r in measured['A']['recommendations']),
                'A did not produce a Profile B recommendation')
        require(not measured['B']['alerts'] and not measured['B']['recommendations'],
                'B unexpectedly raised an alert or recommendation at the pilot load')
        compare = http('/compare', {'run_a_id': runs['A']['job_id'], 'run_b_id': runs['B']['job_id']})
        save('compare', compare)
        require(compare.get('data_status') == 'ready' and compare['validity']['network_condition_equivalent'],
                'Compare did not verify equivalent conditions')
        final = idle()
        result = {'success': True, 'jobs': {profile: job['job_id'] for profile, job in runs.items()},
                  'profile_after': final['profile'], 'app': compare['data']['application']}
        save('result', result)
        print(json.dumps(result, ensure_ascii=False))
    except Exception as error:
        save('result', {'success': False, 'error': str(error)})
        raise


if __name__ == '__main__':
    main()
