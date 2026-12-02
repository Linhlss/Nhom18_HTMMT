#!/usr/bin/python3
"""N18-007 (TV3, tuần 2) — kịch bản đo baseline ping/iperf3, lưu raw có timestamp (docs/metrics-spec.md §7).

Trình tự cho mỗi cặp client→server (mặc định c1→a1, c1→a2, c2→a1, c2→a2):
  Pha 1 — baseline idle: `ping -D -n -c N -i 0.2 -W 2 <server>` lần lượt từng cặp, KHÔNG có iperf3/workload.
  Pha 2 — chẩn đoán capacity: iperf3 TCP `-t T -O W -J` lần lượt từng cặp, chạy SAU khi xong toàn bộ ping.
Raw stdout của ping/iperf3 lưu nguyên văn; CSV sinh bằng measurement/to_csv.py; mọi bước ghi vào baseline-log.jsonl
với started_utc/finished_utc. Đây là phép đo chẩn đoán hạ tầng, KHÔNG phải benchmark AI inference.

    sudo /usr/bin/python3 control/networkctl.py start --profile A
    sudo /usr/bin/python3 measurement/baseline.py --label baseline-a
    sudo /usr/bin/python3 measurement/baseline.py --label baseline-a-ping --no-iperf3 --pairs c1-a1,c2-a2
    python3 measurement/baseline.py --dry-run          # chỉ in kế hoạch lệnh, không cần root/VM

Kết quả: results/raw/<UTC>-<label>/ (đổi bằng --out-root). Exit 0 chỉ khi testbed chạy, không có lệnh
workload khác, mọi ping/iperf3 exit 0, mất gói ICMP = 0 và mọi chuyển đổi CSV thành công.
"""
import argparse
import contextlib
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from measurement.to_csv import main as to_csv  # noqa: E402
from tools.evidence import (chown_to_sudo_user, check_label, environment, exec_argv, networkctl,  # noqa: E402
                            require_vm_root, run_stamp, save_json, sha256_file, source_manifest, utc_iso)
from topology.model import IPS  # noqa: E402

CLIENTS, SERVERS = ('c1', 'c2'), ('a1', 'a2')
DEFAULT_PAIRS = [(c, s) for c in CLIENTS for s in SERVERS]
IPERF_PORT = 5201
MIN_PING_COUNT = 20  # metrics-spec §7: baseline idle >= 20 gói


# ----------------------------------------------------------------------------- pure helpers (unit-tested)

def parse_pairs(text):
    """'c1-a1,c2-a2' -> [('c1','a1'), ('c2','a2')]; chỉ cho phép client c1/c2 -> server a1/a2, không trùng."""
    pairs = []
    for item in (t.strip() for t in text.split(',') if t.strip()):
        src, sep, dst = item.partition('-')
        if not sep or src not in CLIENTS or dst not in SERVERS:
            raise ValueError(f'cặp không hợp lệ {item!r}; dạng c1-a1, client ∈ {CLIENTS}, server ∈ {SERVERS}')
        if (src, dst) in pairs:
            raise ValueError(f'cặp bị lặp {item!r}')
        pairs.append((src, dst))
    if not pairs:
        raise ValueError('cần ít nhất một cặp')
    return pairs


def ping_argv(dst, count, interval):
    return ['ping', '-D', '-n', '-c', str(count), '-i', f'{interval:g}', '-W', '2', IPS[dst]]


def ping_timeout(count, interval):
    return int(count * interval + 2 + 10)


def iperf3_server_argv(port=IPERF_PORT):
    return ['iperf3', '-s', '-1', '-p', str(port), '-J']


def iperf3_client_argv(dst, seconds, omit, port=IPERF_PORT):
    return ['iperf3', '-c', IPS[dst], '-p', str(port), '-P', '1', '-t', str(seconds), '-O', str(omit), '-J']


def build_plan(pairs, count, interval, iperf3, seconds, omit):
    """Danh sách bước theo đúng thứ tự chạy: mọi ping trước, rồi mọi iperf3 (không chồng lấn)."""
    plan = [{'phase': 'baseline_idle_ping', 'src': s, 'dst': d, 'argv': ping_argv(d, count, interval),
             'timeout': ping_timeout(count, interval)} for s, d in pairs]
    if iperf3:
        plan += [{'phase': 'capacity_diagnostic_iperf3', 'src': s, 'dst': d,
                  'server_argv': iperf3_server_argv(), 'argv': iperf3_client_argv(d, seconds, omit),
                  'timeout': seconds + omit + 20} for s, d in pairs]
    return plan


def read_one_row(path):
    with Path(path).open(encoding='utf-8', newline='') as fh:
        return next(csv.DictReader(fh), None)


SUMMARY_COLUMNS = [
    'run_id', 'config_id', 'profile', 'src_host', 'dst_host', 'path_note',
    'packets_tx', 'packets_rx', 'icmp_loss_pct', 'rtt_sample_count',
    'icmp_rtt_min_ms', 'icmp_rtt_mean_ms', 'icmp_rtt_p50_ms', 'icmp_rtt_p95_ms', 'icmp_rtt_p99_ms',
    'icmp_rtt_max_ms', 'ping_first_sample_utc', 'ping_last_sample_utc', 'ping_raw_file', 'ping_raw_sha256',
    'iperf3_test_start_utc', 'iperf3_receiver_seconds', 'iperf3_receiver_goodput_mbps',
    'iperf3_sender_goodput_mbps', 'iperf3_tcp_retransmits', 'iperf3_raw_file', 'iperf3_raw_sha256',
    'value_status',
]


def path_note(profile, src):
    """Đường đi theo thiết kế TV1 (docs/network-handoff.md §3); chỉ là ghi chú, không phải kiểm chứng đường đi."""
    if profile == 'A':
        return 'spine1'
    if profile == 'B':
        return 'spine1' if src == 'c1' else 'spine2'
    return ''


def summarize_pair(run_id, profile, pair_dir, src, dst, iperf3_expected):
    """Gộp ping-summary.csv + iperf3-summary.csv của một cặp thành một dòng; thiếu dữ liệu -> ô trống."""
    ping = read_one_row(pair_dir / 'ping-summary.csv') if (pair_dir / 'ping-summary.csv').exists() else None
    ip = read_one_row(pair_dir / 'iperf3-summary.csv') if (pair_dir / 'iperf3-summary.csv').exists() else None
    row = {'run_id': run_id, 'config_id': '', 'profile': profile, 'src_host': src, 'dst_host': dst,
           'path_note': path_note(profile, src)}
    if ping:
        for k in ('packets_tx', 'packets_rx', 'icmp_loss_pct', 'rtt_sample_count', 'icmp_rtt_min_ms',
                  'icmp_rtt_mean_ms', 'icmp_rtt_p50_ms', 'icmp_rtt_p95_ms', 'icmp_rtt_p99_ms', 'icmp_rtt_max_ms'):
            row[k] = ping[k]
        row.update(ping_first_sample_utc=ping['first_sample_utc'], ping_last_sample_utc=ping['last_sample_utc'],
                   ping_raw_file=f'{pair_dir.name}/{ping["raw_file"]}', ping_raw_sha256=ping['raw_sha256'])
    if ip:
        row.update(iperf3_test_start_utc=ip['test_start_utc'], iperf3_receiver_seconds=ip['receiver_seconds'],
                   iperf3_receiver_goodput_mbps=ip['receiver_goodput_mbps'],
                   iperf3_sender_goodput_mbps=ip['sender_goodput_mbps'],
                   iperf3_tcp_retransmits=ip['tcp_retransmits'],
                   iperf3_raw_file=f'{pair_dir.name}/{ip["raw_file"]}', iperf3_raw_sha256=ip['raw_sha256'])
    row['value_status'] = 'ok' if ping and (ip or not iperf3_expected) else 'missing'
    return row


def write_summary(path, rows):
    with Path(path).open('w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=SUMMARY_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({k: ('' if r.get(k) is None else r.get(k)) for k in SUMMARY_COLUMNS})


# ----------------------------------------------------------------------------- testbed access

class NetworkctlRunner:
    """Gọi control/networkctl.py (cần root trong Ubuntu VM). Tests thay bằng runner giả."""

    def status(self):
        return networkctl('status')

    def run(self, host, argv, timeout):
        p = subprocess.run(exec_argv(host, argv, timeout), text=True, capture_output=True, timeout=timeout + 20)
        return json.loads(p.stdout) if p.stdout.strip() else {'success': False, 'cli_stderr': p.stderr}

    def start(self, host, argv, timeout):
        return subprocess.Popen(exec_argv(host, argv, timeout), text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def finish(self, proc, timeout):
        out, err = proc.communicate(timeout=timeout)
        return json.loads(out) if out.strip() else {'success': False, 'cli_stderr': err}

    def listening(self, host, port):
        r = networkctl('exec', '--timeout', '5', host, '--', 'ss', '-ltnH', f'sport = :{port}')
        return f':{port}' in r['result'].get('stdout', '')

    def sleep(self, seconds):
        time.sleep(seconds)


class StepLog:
    def __init__(self, path):
        self.path = path

    def write(self, record):
        with self.path.open('a', encoding='utf-8') as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + '\n')


def convert(argv):
    """Gọi to_csv, giữ stdout JSON của nó (ghi vào convert-log.jsonl) thay vì in ra màn hình."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = to_csv(argv)
    return rc, buf.getvalue().strip()


def _meta(result):
    return {k: v for k, v in result.items() if k not in ('stdout',)}


def run_baseline(out, run_id, args, runner):
    """Chạy toàn bộ kế hoạch vào thư mục out. Trả về dict result (cũng ghi result.json)."""
    pairs = args.pairs
    result = {'run_id': run_id, 'task': 'N18-007', 'started_utc': utc_iso(), 'success': False,
              'measurement_kind': 'diagnostic baseline (ping idle + iperf3 capacity), not AI-inference benchmark',
              'pairs': [f'{s}-{d}' for s, d in pairs], 'checks': {}}
    checks = result['checks']
    log = StepLog(out / 'baseline-log.jsonl')
    conv_log = StepLog(out / 'convert-log.jsonl')

    def csv_ok(kind, raw, common):
        rc, text = convert([kind, str(raw), *common])
        conv_log.write({'kind': kind, 'raw': str(raw.relative_to(out)), 'returncode': rc, 'output': text})
        return rc == 0

    plan = build_plan(pairs, args.count, args.interval, not args.no_iperf3, args.iperf3_time, args.iperf3_omit)
    result['plan'] = plan
    profile = None
    try:
        status = runner.status()
        save_json(out / 'network-status.json', status)
        st = status.get('result', {})
        profile = st.get('profile')
        result['profile'] = profile
        checks['testbed_running_profile_A_or_B'] = bool(st.get('success')) and profile in ('A', 'B')
        if not checks['testbed_running_profile_A_or_B']:
            raise RuntimeError(f'cần testbed đang chạy ở profile A hoặc B (nhận {profile!r})')
        checks['no_other_active_commands'] = not st.get('active_commands')
        if not checks['no_other_active_commands']:
            raise RuntimeError('đang có lệnh workload khác; baseline idle cần testbed rảnh')
        save_json(out / 'environment.json', environment({
            'runner': 'measurement/baseline.py', 'argv': sys.argv,
            'network_session_id': st.get('session_id'), 'network_config_hash': st.get('config_hash')}))
        save_json(out / 'source-manifest.json', source_manifest(['measurement', 'tools', 'control', 'topology']))

        rows = []
        for step in plan:
            src, dst = step['src'], step['dst']
            tag = f'{src}-{dst}'
            pair_dir = out / tag
            pair_dir.mkdir(exist_ok=True)
            common = ['--run-id', run_id, '--profile', profile, '--src', src, '--dst', dst, '--out-dir', str(pair_dir)]
            rec = {'phase': step['phase'], 'pair': tag, 'host': src, 'argv': step['argv'], 'started_utc': utc_iso()}
            if step['phase'] == 'baseline_idle_ping':
                res = runner.run(src, step['argv'], step['timeout'])
                raw = pair_dir / f'ping-{tag}.txt'
                raw.write_text(res.get('stdout', ''), encoding='utf-8')
                rec.update(finished_utc=utc_iso(), raw_file=f'{tag}/{raw.name}', raw_sha256=sha256_file(raw),
                           **_meta(res))
                log.write(rec)
                checks[f'{tag}_ping_exit_0'] = res.get('returncode') == 0
                checks[f'{tag}_ping_csv_ok'] = csv_ok('ping', raw, common)
                if checks[f'{tag}_ping_csv_ok']:
                    s = read_one_row(pair_dir / 'ping-summary.csv')
                    checks[f'{tag}_ping_no_loss'] = s['packets_tx'] == str(args.count) and s['packets_rx'] == str(args.count)
            else:
                srv = runner.start(dst, step['server_argv'], step['timeout'] + 20)
                listening = False
                for _ in range(50):
                    if runner.listening(dst, IPERF_PORT):
                        listening = True
                        break
                    runner.sleep(0.2)
                checks[f'{tag}_iperf3_server_listening'] = listening
                res = runner.run(src, step['argv'], step['timeout'])
                raw = pair_dir / f'iperf3-{tag}-client.json'
                raw.write_text(res.get('stdout', ''), encoding='utf-8')
                server = runner.finish(srv, step['timeout'] + 50)
                srv_raw = pair_dir / f'iperf3-{tag}-server.json'
                srv_raw.write_text(server.get('stdout', ''), encoding='utf-8')
                rec.update(finished_utc=utc_iso(), server_host=dst, server_argv=step['server_argv'],
                           raw_file=f'{tag}/{raw.name}', raw_sha256=sha256_file(raw),
                           server_raw_file=f'{tag}/{srv_raw.name}', client=_meta(res), server=_meta(server))
                log.write(rec)
                checks[f'{tag}_iperf3_client_exit_0'] = res.get('returncode') == 0
                checks[f'{tag}_iperf3_server_exit_0'] = server.get('returncode') == 0
                checks[f'{tag}_iperf3_csv_ok'] = csv_ok('iperf3', raw, common)
        for src, dst in pairs:
            rows.append(summarize_pair(run_id, profile, out / f'{src}-{dst}', src, dst, not args.no_iperf3))
        write_summary(out / 'baseline-summary.csv', rows)
        checks['summary_all_pairs_ok'] = all(r['value_status'] == 'ok' for r in rows)
        result['success'] = all(checks.values())
    except Exception as error:  # noqa: BLE001 — mọi lỗi đều phải ghi vào result.json
        result['error'] = f'{type(error).__name__}: {error}'
    finally:
        result['finished_utc'] = utc_iso()
        save_json(out / 'result.json', result)
        (out / 'exit-code.txt').write_text('0\n' if result['success'] else '1\n')
    return result


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--label', default='baseline')
    p.add_argument('--pairs', default=','.join(f'{s}-{d}' for s, d in DEFAULT_PAIRS),
                   help='danh sách cặp client-server, ví dụ c1-a1,c2-a2 (mặc định cả 4 cặp)')
    p.add_argument('--count', type=int, default=20, help=f'số gói ping mỗi cặp (>= {MIN_PING_COUNT})')
    p.add_argument('--interval', type=float, default=0.2, help='khoảng cách gói ping, giây (0.2..1)')
    p.add_argument('--no-iperf3', action='store_true', help='chỉ đo ping baseline idle')
    p.add_argument('--iperf3-time', type=int, default=10, help='thời lượng đo iperf3 sau omit, giây')
    p.add_argument('--iperf3-omit', type=int, default=2, help='số giây đầu iperf3 bỏ qua (-O)')
    p.add_argument('--out-root', default=str(ROOT / 'results' / 'raw'))
    p.add_argument('--dry-run', action='store_true', help='in kế hoạch lệnh rồi thoát, không chạy gì')
    args = p.parse_args(argv)
    try:
        args.pairs = parse_pairs(args.pairs)
        check_label(args.label)
    except ValueError as error:
        p.error(str(error))
    if args.count < MIN_PING_COUNT:
        p.error(f'--count phải >= {MIN_PING_COUNT} (metrics-spec §7)')
    if not 0.2 <= args.interval <= 1.0:
        p.error('--interval phải trong khoảng 0.2..1.0 giây')
    if not 1 <= args.iperf3_time <= 60 or not 0 <= args.iperf3_omit <= 10:
        p.error('--iperf3-time 1..60, --iperf3-omit 0..10')
    return args


def main(argv=None, runner=None):
    args = parse_args(argv)
    if args.dry_run:
        plan = build_plan(args.pairs, args.count, args.interval, not args.no_iperf3, args.iperf3_time, args.iperf3_omit)
        print(json.dumps(plan, indent=2, ensure_ascii=False))
        return 0
    if runner is None:
        require_vm_root()
        runner = NetworkctlRunner()
    run_id = f'{run_stamp()}-{args.label}'
    out = Path(args.out_root) / run_id
    out.mkdir(parents=True)
    result = run_baseline(out, run_id, args, runner)
    chown_to_sudo_user(out)
    if 'error' in result:
        print(f'FAIL {result["error"]}', flush=True)
    for k, v in result['checks'].items():
        print(('PASS ' if v else 'FAIL ') + k, flush=True)
    try:
        shown = out.relative_to(ROOT)
    except ValueError:
        shown = out
    print('EVIDENCE ' + str(shown), flush=True)
    return 0 if result['success'] else 1


if __name__ == '__main__':
    sys.exit(main())
