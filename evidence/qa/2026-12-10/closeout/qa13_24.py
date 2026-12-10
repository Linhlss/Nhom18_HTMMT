#!/usr/bin/env python3
"""Items 13 and 24 on the real testbed: TCP/8000 captures for A and B, missing evidence, and a busy Spine 2. Run as root in the VM.

    sudo python3 qa13_24.py <new output directory>
"""
import hashlib, json, re, socket, subprocess, sys, threading, time
from pathlib import Path
sys.path.insert(0, '/var/tmp/nhom18-check')
from vmapi import exp, http, net, op, wait
out = Path(sys.argv[1]); out.mkdir(parents=True)
utc = lambda: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
save = lambda name, value: (out / name).write_text(json.dumps(value, indent=1, ensure_ascii=False) + '\n')
shell = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout.strip()
report = {'release': Path('/opt/nhom18/current/RELEASE_SHA').read_text().strip(), 'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
          'session_id': net()['session_id'], 'started_utc': utc(), 'checks': {}}
def check(name, ok, **detail):
    report['checks'][name] = dict(ok=bool(ok), **detail); print('PASS' if ok else 'FAIL', name, json.dumps(detail, ensure_ascii=False)[:400], flush=True)
def config(name, resp=65536):
    c = json.load(open('/opt/nhom18/current/workload/configs/matrix-base.json'))
    c['config_id'] = name; c['workload'].update(concurrency=8, resp_size_bytes=resp); c['execution'].update(warmup_sec=10, duration_sec=20)
    code, record = http('/configs', c); assert code == 201, record
    return record['config_record_id']
def run(record, profile, during=lambda: None):
    code, job = http('/runs', dict(exp(), config_record_id=record, profile=profile)); assert code in (200, 202), job
    while http(f'/runs/{job["job_id"]}')[1]['state'] in ('queued', 'preparing'): time.sleep(.2)
    during()
    return wait('runs', job)
def result(job, name):
    documents = {kind: http(f'/runs/{job["job_id"]}/{kind}')[1] for kind in ('alerts', 'recommendations', 'telemetry')}
    for kind, value in documents.items(): save(f'{name}-{kind}.json', value)
    windows = {}
    for w in documents['telemetry']['data']['link_metrics']:
        if w['link_name'] in ('leaf1-spine1', 'spine1-leaf2', 'leaf1-spine2', 'spine2-leaf2'):
            windows.setdefault(w['link_name'], []).append({d: None if w[f'{d}_mbps'] is None else round(w[f'{d}_mbps'] * 100 / w['capacity_mbps'], 1) for d in ('tx', 'rx')})
    return {'run_id': job['job_id'], 'state': job['state'], 'profile': job['result']['profile'], 'method': documents['alerts']['method'],
            'alerts': [{k: a[k] for k in ('link_name', 'direction', 'assessment', 'windows', 'utilization_pct', 'start_utc', 'end_utc')}
                       | {'signals': [{k: s[k] for k in ('name', 'state', 'value', 'reference', 'reason')} for s in a['signals']]} for a in documents['alerts']['data']],
            'recommendations': documents['recommendations']['data'], 'link_peak_util_pct': documents['telemetry']['data']['link_peak_util_pct'], 'windows_util_pct': windows}

# ---- item 24
FLOW = re.compile(r'IP (\S+)\.(\d+) > (\S+)\.(\d+):')
def capture(profile):
    """tcpdump on the two spine ports which face leaf1, in the root namespace; both packet directions."""
    entries = []
    def go():
        time.sleep(14)  # inside the measurement window
        procs = []
        for spine in ('spine1', 'spine2'):
            interface = f'{spine}-eth1'; path = out / f'tcp8000-{profile}-{interface}.pcap'
            argv = ['timeout', '6', 'tcpdump', '-n', '-i', interface, '-s', '96', '-c', '2500', '-w', str(path), 'tcp', 'port', '8000']
            procs.append((interface, path, argv, utc(), subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
        for interface, path, argv, started, process in procs:
            log = process.communicate()[0]
            count = {}
            for line in shell('tcpdump', '-n', '-r', str(path)).splitlines():
                m = FLOW.search(line)
                if m:
                    side = f'{m[1]} -> {m[3]} (port 8000)' if m[4] == '8000' else f'{m[1]} (port 8000) -> {m[3]}'
                    count[side] = count.get(side, 0) + 1
            entries.append({'profile': profile, 'interface': interface, 'namespace': 'root (Open vSwitch port, not a Mininet host)', 'faces': 'leaf1', 'filter': 'tcp port 8000',
                            'command': ' '.join(argv), 'started_utc': started, 'ended_utc': utc(), 'exit_code': process.returncode, 'packet_count_by_direction': count,
                            'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'tcpdump_log': log.strip().splitlines()[-3:]})
    thread = threading.Thread(target=go); thread.start()
    return thread, entries
def captured(record, profile):
    box = []
    job = run(record, profile, lambda: box.append(capture(profile)))
    box[0][0].join()
    for e in box[0][1]: e['run_id'] = job['job_id']
    return job, box[0][1]
def clients(entries, interface):
    return {ip for e in entries if e['interface'] == interface for side in e['packet_count_by_direction'] for ip in re.findall(r'10\.18\.[12]\.10', side)}
C1, C2 = '10.18.1.10', '10.18.2.10'

assert net()['available'] and net()['profile'] == 'A', net()
shared = config('qa-tcp-f8')
job_a, entries = captured(shared, 'A'); report['tcp_captures'] = entries
a = report['control_A'] = result(job_a, 'control-A')
check('24: A carries both clients over Spine 1 only', (clients(entries, 'spine1-eth1'), clients(entries, 'spine2-eth1')) == ({C1, C2}, set()), run_id=a['run_id'])
check('13: control, a normal busy A recommends B', [r['suggested_profile'] for r in a['recommendations']] == ['B'], run_id=a['run_id'])

# ---- item 13, missing evidence: a payload which was never calibrated, so the response time has no reference
job = run(config('qa-uncalibrated-f8', 65000), 'A'); x = report['insufficient_data'] = result(job, 'insufficient')
check('13: high load without evidence is insufficient_data and recommends nothing',
      bool(x['alerts']) and {i['assessment'] for i in x['alerts']} == {'insufficient_data'} and x['recommendations'] == [], run_id=x['run_id'], alerts=[(i['link_name'], i['assessment'], [s['reason'] for s in i['signals']]) for i in x['alerts']])

# ---- item 13, Spine 2 busy: real frames of an experimental EtherType sent out of leaf1's port towards spine2
def background(stop, mbps=15, size=1500):
    sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW); sock.bind(('leaf1-eth3', 0))
    frame = bytes.fromhex('020000000018' '020000000019' '88b5') + bytes(size - 14)
    start, sent = time.monotonic(), 0
    while not stop.is_set():
        due = int((time.monotonic() - start) * mbps * 1e6 / 8 / size)
        while sent < due:
            try: sock.send(frame)
            except OSError: pass
            sent += 1
        time.sleep(.004)
    report['background_traffic'] = {'interface': 'leaf1-eth3 (leaf1 towards spine2)', 'frames': sent, 'frame_bytes': size, 'target_mbps': mbps, 'ethertype': '0x88b5', 'stopped_utc': utc()}
forwarded = lambda: int(Path('/sys/class/net/spine2-eth2/statistics/tx_packets').read_text())
stop, count = threading.Event(), forwarded()
thread = threading.Thread(target=background, args=(stop,)); thread.start()
try: job = run(shared, 'A')
finally: stop.set(); thread.join()
x = report['spine2_busy'] = result(job, 'spine2-busy')
x['htb'] = {i: shell('tc', 'class', 'show', 'dev', i) for i in ('leaf1-eth2', 'leaf1-eth3')}
x['frames_spine2_forwarded_towards_leaf2'] = forwarded() - count
x['spine2_flows'] = shell('ovs-ofctl', '-O', 'OpenFlow13', 'dump-flows', 'spine2')
check('13: Spine 1 suspected, but a busy Spine 2 blocks the advice', {(i['link_name'], i['assessment']) for i in x['alerts'] if i['link_name'] in ('leaf1-spine1', 'spine1-leaf2')}
      == {('leaf1-spine1', 'suspected_bottleneck'), ('spine1-leaf2', 'suspected_bottleneck')} and x['link_peak_util_pct']['leaf1-spine2'] >= 50 and x['recommendations'] == [],
      run_id=x['run_id'], leaf1_spine2_peak=x['link_peak_util_pct']['leaf1-spine2'], leaf1_spine1_peak=x['link_peak_util_pct']['leaf1-spine1'])
verified = op('verify', **exp()); check('13: the testbed is healthy after the background traffic stopped', verified['state'] == 'succeeded' and net()['datapath_ok'], job=verified['job_id'])

# ---- B with the same configuration
applied = op('decisions', **exp(), profile='B', decision='apply', confirmed=True); check('24: B applied', applied['state'] == 'succeeded' and net()['profile'] == 'B', job=applied['job_id'])
job_b, entries = captured(shared, 'B'); report['tcp_captures'] += entries
b = report['run_B'] = result(job_b, 'run-B')
check('24: B carries c1 over Spine 1 and c2 over Spine 2', (clients(entries, 'spine1-eth1'), clients(entries, 'spine2-eth1')) == ({C1}, {C2}), run_id=b['run_id'])
code, pair = http('/compare', {'run_a_id': job_a['job_id'], 'run_b_id': job_b['job_id']}); save('compare.json', pair)
check('24: Compare accepts the two captured runs', code == 200 and pair['data_status'] == 'ready', p95=pair.get('data', {}).get('application', {}).get('p95_ms'))
back = op('decisions', **exp(), profile='A', decision='apply', confirmed=True); check('restored to A', back['state'] == 'succeeded' and net()['profile'] == 'A', job=back['job_id'])
report['ended_utc'] = utc(); save('report.json', report); sys.exit(0 if all(c['ok'] for c in report['checks'].values()) else 1)
