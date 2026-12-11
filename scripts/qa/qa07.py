#!/usr/bin/env python3
"""Item 7: interrupt scripts/run-matrix.py during a run, resume it, and compare the manifests. Run as root in the VM.

    sudo python3 qa07.py <new output directory>
"""
import json, os, shutil, signal, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, '/var/tmp/nhom18-check')
from vmapi import http, net
out = Path(sys.argv[1]); out.mkdir(parents=True); matrix = out / 'matrix'
command = ['/usr/bin/python3', '-u', '/opt/nhom18/current/scripts/run-matrix.py', '--out', str(matrix), '--confirm-apply',
           '--flows', '1,8', '--repeats', '1', '--label', 'qa07']
utc = lambda: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
where = lambda: {'release': Path('/opt/nhom18/current/RELEASE_SHA').read_text().strip(), 'session_id': net().get('session_id'),
                 'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(), 'utc': utc()}
report = {'command': command, 'before': where()}
with (out / 'runner-1.log').open('w') as log:
    runner = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
    while True:
        assert runner.poll() is None, 'the runner ended before it could be interrupted'
        try: m = json.loads((matrix / 'manifest.json').read_text())
        except (OSError, ValueError): m = {}
        if any(a['valid'] for a in m.get('attempts', [])) and (m.get('pending') or {}).get('job_id'): break
        time.sleep(.3)
    time.sleep(8)
    job = m['pending']['job_id']
    report['interrupted'] = {'utc': utc(), 'runner_pid': runner.pid, 'pending_job': job, 'pending_state': http(f'/runs/{job}')[1]['state']}
    os.kill(runner.pid, signal.SIGINT); report['interrupted']['exit_code'] = runner.wait()
shutil.copy(matrix / 'manifest.json', out / 'manifest-before.json')
before = json.loads((out / 'manifest-before.json').read_text())
report['at_resume'] = where()
with (out / 'runner-2.log').open('w') as log:
    report['resume_exit_code'] = subprocess.run([*command, '--resume'], stdout=log, stderr=subprocess.STDOUT).returncode
shutil.copy(matrix / 'manifest.json', out / 'manifest-after.json')
after = json.loads((out / 'manifest-after.json').read_text()); report['after'] = where()
row = lambda a: {k: a[k] for k in ('cell', 'attempt', 'job_id', 'valid', 'reason')}
report['attempts_before'], report['attempts_after'] = [list(map(row, x['attempts'])) for x in (before, after)]
ids = [a['job_id'] for a in after['attempts']]
done = {a['cell'] for a in before['attempts'] if a['valid']}
later = [a['cell'] for a in after['attempts'][len(before['attempts']):]]
report['checks'] = {
    'same boot, release and session': all(report[k][f] == report['before'][f] for k in ('at_resume', 'after') for f in ('release', 'session_id', 'boot_id')),
    'finished runs kept their ids': after['attempts'][:len(before['attempts'])] == before['attempts'],
    'the pending job was collected, once': ids.count(job) == 1 and after['attempts'][len(before['attempts'])]['job_id'] == job,
    'no finished cell was measured again': not done & set(later),
    'every run is used once': len(ids) == len(set(ids)),
    '4 cells and 2 pairs': len({a['cell'] for a in after['attempts'] if a['valid']}) == 4 and [p['state'] for p in after['pairs']] == ['ready'] * 2 and after['complete'],
    'interrupted with 130, resumed with 0': (report['interrupted']['exit_code'], report['resume_exit_code']) == (130, 0)}
(out / 'report.json').write_text(json.dumps(report, indent=1, ensure_ascii=False) + '\n')
print(json.dumps(report, indent=1, ensure_ascii=False)); sys.exit(0 if all(report['checks'].values()) else 1)
