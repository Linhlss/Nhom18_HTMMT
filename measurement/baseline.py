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
    'value_status', 'status_reason',
]

METRIC_COLUMNS = [c for c in SUMMARY_COLUMNS
                  if c.startswith(('packets_', 'icmp_', 'rtt_', 'ping_first', 'ping_last', 'iperf3_test',
                                   'iperf3_receiver', 'iperf3_sender', 'iperf3_tcp'))]


def path_note(profile, src):
    """Đường đi theo thiết kế TV1 (docs/network-handoff.md §3); chỉ là ghi chú, không phải kiểm chứng đường đi."""
    if profile == 'A':
        return 'spine1'
    if profile == 'B':
        return 'spine1' if src == 'c1' else 'spine2'
    return ''


def summarize_pair(run_id, profile, pair_dir, src, dst, iperf3_expected, invalid_reason=None, aborted=False):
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
    complete = bool(ping) and (bool(ip) or not iperf3_expected)
    if invalid_reason:
        # metrics-spec §4.3: invalid -> trống trong bảng tổng hợp, raw vẫn giữ (tên file + SHA-256 còn lại).
        for k in METRIC_COLUMNS:
            row.pop(k, None)
        row.update(value_status='invalid', status_reason=invalid_reason)
    elif complete:
        row['value_status'] = 'ok'
    else:
        row.update(value_status='missing', status_reason='run_aborted' if aborted else 'incomplete')
    return row


def write_summary(path, rows):
    with Path(path).open('w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=SUMMARY_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({k: ('' if r.get(k) is None else r.get(k)) for k in SUMMARY_COLUMNS})


# ----------------------------------------------------------------------------- testbed access

APPLY_AUDIT = Path('/run/nhom18/apply.jsonl')


class NetworkctlRunner:
    """Gọi control/networkctl.py (cần root trong Ubuntu VM). Tests thay bằng runner giả.

    run/finish không ném lỗi timeout/JSON: trả dict có 'error' để baseline luôn ghi log bước lỗi (R2)."""

    def status(self):
        return networkctl('status')

    def apply_events(self):
        """Đếm Apply trong audit. networkctl tạo file khi có quyết định đầu tiên."""
        try:
            lines = APPLY_AUDIT.read_text(encoding='utf-8').splitlines()
        except FileNotFoundError:
            return 0
        count = 0
        for line in lines:
            entry = json.loads(line)
            if not isinstance(entry, dict) or entry.get('decision') not in ('apply', 'ignore'):
                raise ValueError('Bản ghi audit Apply không hợp lệ')
            count += entry['decision'] == 'apply'
        return count

    @staticmethod
    def _parse(out, err, rc):
        if not out.strip():
            return {'success': False, 'returncode': None, 'error': 'empty_cli_output', 'cli_returncode': rc,
                    'cli_stderr': err}
        try:
            return json.loads(out)
        except json.JSONDecodeError as error:
            return {'success': False, 'returncode': None, 'error': f'cli_json_error: {error}',
                    'cli_returncode': rc, 'cli_stdout_partial': out[-4000:], 'cli_stderr': err}

    def run(self, host, argv, timeout):
        try:
            p = subprocess.run(exec_argv(host, argv, timeout), text=True, capture_output=True, timeout=timeout + 20)
        except subprocess.TimeoutExpired as error:
            partial = error.stdout.decode() if isinstance(error.stdout, bytes) else (error.stdout or '')
            return {'success': False, 'returncode': None, 'error': 'cli_timeout', 'cli_stdout_partial': partial}
        return self._parse(p.stdout, p.stderr, p.returncode)

    def start(self, host, argv, timeout):
        return subprocess.Popen(exec_argv(host, argv, timeout), text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def finish(self, proc, timeout):
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            # Chỉ dừng tiến trình CLI do chính lượt này tạo; tiến trình iperf3 trong namespace
            # sẽ bị networkctl dừng khi hết --timeout của lệnh exec. Không pkill toàn cục.
            proc.kill()
            out, err = proc.communicate(timeout=10)
            result = self._parse(out, err, proc.returncode)
            result.update(success=False, error='finish_timeout_local_cli_killed')
            return result
        return self._parse(out, err, proc.returncode)

    def listening(self, host, port):
        r = networkctl('exec', '--timeout', '5', host, '--', 'ss', '-ltnH', f'sport = :{port}')
        result = r.get('result', {})
        if r.get('cli_returncode') != 0 or result.get('returncode') != 0 or result.get('success') is not True:
            reason = result.get('error') or result.get('stderr') or r.get('cli_stderr') or 'lệnh ss trả lỗi'
            raise RuntimeError(f'không đọc được cổng {host}:{port}: {reason}')
        return bool(result['stdout'].strip())

    def sleep(self, seconds):
        time.sleep(seconds)


class NetworkChanged(RuntimeError):
    """Session/profile/config hash đổi (hoặc có Apply mới) so với lúc bắt đầu lượt (R1)."""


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


def state_tuple(status_result):
    return {'session_id': status_result.get('session_id'), 'profile': status_result.get('profile'),
            'config_hash': status_result.get('config_hash')}


def safe_call(fn, *a):
    """Gọi runner; exception (timeout, JSON, OSError...) thành dict lỗi để không mất log bước (R2)."""
    try:
        return fn(*a)
    except Exception as error:  # noqa: BLE001
        partial = getattr(error, 'stdout', None)
        if isinstance(partial, bytes):
            partial = partial.decode(errors='replace')
        return {'success': False, 'returncode': None, 'error': f'{type(error).__name__}: {error}',
                **({'cli_stdout_partial': partial} if partial else {})}


def run_baseline(out, run_id, args, runner):
    """Chạy toàn bộ kế hoạch vào thư mục out. Trả về dict result (cũng ghi result.json)."""
    pairs = args.pairs
    result = {'run_id': run_id, 'task': 'N18-007', 'started_utc': utc_iso(), 'success': False,
              'measurement_kind': 'diagnostic baseline (ping idle + iperf3 capacity), not AI-inference benchmark',
              'pairs': [f'{s}-{d}' for s, d in pairs], 'checks': {}}
    checks = result['checks']
    log = StepLog(out / 'baseline-log.jsonl')
    conv_log = StepLog(out / 'convert-log.jsonl')
    state_log = StepLog(out / 'state-checks.jsonl')
    invalid = {}   # tag -> lý do: dữ liệu của cặp không còn gắn được với trạng thái mạng đã chốt
    expected = {}
    rows_written = False

    def csv_ok(kind, raw, common):
        rc, text = convert([kind, str(raw), *common])
        conv_log.write({'kind': kind, 'raw': str(raw.relative_to(out)), 'returncode': rc, 'output': text})
        return rc == 0

    def verify_state(when):
        """R1: đọc lại status, so với tuple đã chốt và số Apply trong audit. Không xét active_commands
        ở đây vì iperf3 server của chính lượt có thể đang chạy."""
        status = safe_call(runner.status)
        st = status.get('result', {}) if isinstance(status, dict) else {}
        actual = state_tuple(st)
        applies = safe_call(runner.apply_events) if hasattr(runner, 'apply_events') else None
        audit_error = applies.get('error') if isinstance(applies, dict) else None
        if audit_error:
            applies = None
        reason = None
        if not st.get('success'):
            reason = 'status_unavailable'
        elif actual != expected['state']:
            reason = 'network_changed'
        elif audit_error:
            reason = 'apply_audit_unavailable'
        elif expected['apply_events'] is not None and applies != expected['apply_events']:
            reason = 'network_changed_apply_audit'
        state_log.write({'when': when, 'checked_utc': utc_iso(), 'ok': reason is None, 'reason': reason,
                         'expected': expected['state'], 'actual': actual,
                         'apply_events_expected': expected['apply_events'], 'apply_events_actual': applies,
                         **({'status_error': status.get('error')} if status.get('error') else {}),
                         **({'apply_audit_error': audit_error} if audit_error else {})})
        if reason:
            raise NetworkChanged(f'{reason} tại {when}: expected={expected["state"]} actual={actual}')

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
        expected['state'] = state_tuple(st)
        expected['apply_events'] = runner.apply_events() if hasattr(runner, 'apply_events') else None
        result['network_state'] = {**expected['state'], 'apply_events_at_start': expected['apply_events'],
                                   'note': 'kiểm lại trạng thái và audit Apply trước/sau mỗi bước'}
        save_json(out / 'environment.json', environment({
            'runner': 'measurement/baseline.py', 'argv': sys.argv,
            'network_session_id': st.get('session_id'), 'network_config_hash': st.get('config_hash')}))
        save_json(out / 'source-manifest.json', source_manifest(['measurement', 'tools', 'control', 'topology']))

        for index, step in enumerate(plan):
            src, dst = step['src'], step['dst']
            tag = f'{src}-{dst}'
            pair_dir = out / tag
            pair_dir.mkdir(exist_ok=True)
            common = ['--run-id', run_id, '--profile', profile, '--src', src, '--dst', dst, '--out-dir', str(pair_dir)]
            verify_state(f'before step {index} {step["phase"]} {tag}')
            rec = {'step': index, 'phase': step['phase'], 'pair': tag, 'host': src, 'argv': step['argv'],
                   'timeout_s': step['timeout'], 'started_utc': utc_iso()}
            if step['phase'] == 'baseline_idle_ping':
                res = safe_call(runner.run, src, step['argv'], step['timeout'])
                raw = pair_dir / f'ping-{tag}.txt'
                raw.write_text(res.get('stdout', '') or res.get('cli_stdout_partial', ''), encoding='utf-8')
                rec.update(finished_utc=utc_iso(), raw_file=f'{tag}/{raw.name}', raw_sha256=sha256_file(raw),
                           **_meta(res))
                log.write(rec)
                checks[f'{tag}_ping_exit_0'] = res.get('returncode') == 0
                checks[f'{tag}_ping_csv_ok'] = csv_ok('ping', raw, common)
                if checks[f'{tag}_ping_csv_ok']:
                    s = read_one_row(pair_dir / 'ping-summary.csv')
                    checks[f'{tag}_ping_no_loss'] = s['packets_tx'] == str(args.count) and s['packets_rx'] == str(args.count)
            else:
                raw = pair_dir / f'iperf3-{tag}-client.json'
                srv_raw = pair_dir / f'iperf3-{tag}-server.json'
                rec.update(server_host=dst, server_argv=step['server_argv'], server_started=False,
                           server_listening=False, client={'error': 'not_run'}, server={'error': 'not_collected'},
                           cleanup_verified=False)
                srv = None
                res = {'returncode': None, 'error': 'not_run'}
                try:
                    rec['port_free_before_start'] = not runner.listening(dst, IPERF_PORT)
                    if not rec['port_free_before_start']:
                        raise RuntimeError(f'cổng iperf3 {dst}:{IPERF_PORT} đã có listener')
                    srv = runner.start(dst, step['server_argv'], step['timeout'] + 20)
                    rec['server_started'] = True
                    for _ in range(50):
                        if runner.listening(dst, IPERF_PORT):
                            rec['server_listening'] = True
                            break
                        runner.sleep(0.2)
                    if rec['server_listening']:
                        res = safe_call(runner.run, src, step['argv'], step['timeout'])
                    else:
                        res = {'returncode': None, 'error': 'server_not_listening_client_skipped'}
                    rec['client'] = _meta(res)
                    raw.write_text(res.get('stdout', '') or res.get('cli_stdout_partial', ''), encoding='utf-8')
                except Exception as error:  # noqa: BLE001 — lỗi khởi động server; ghi lại, vẫn đi tới finally
                    rec['error'] = f'{type(error).__name__}: {error}'
                finally:
                    if srv is not None:
                        server = safe_call(runner.finish, srv, step['timeout'] + 50)
                        rec['server'] = _meta(server)
                        srv_raw.write_text(server.get('stdout', '') or server.get('cli_stdout_partial', ''),
                                           encoding='utf-8')
                        rec['server_raw_file'] = f'{tag}/{srv_raw.name}'
                        listening = safe_call(runner.listening, dst, IPERF_PORT)
                        rec['cleanup_verified'] = listening is False
                        if isinstance(listening, dict):
                            rec['cleanup_probe_error'] = listening['error']
                    else:
                        rec['cleanup_verified'] = rec.get('port_free_before_start') is True
                    if raw.exists():
                        rec.update(raw_file=f'{tag}/{raw.name}', raw_sha256=sha256_file(raw))
                    rec['finished_utc'] = utc_iso()
                    log.write(rec)
                checks[f'{tag}_iperf3_server_listening'] = rec['server_listening']
                checks[f'{tag}_iperf3_client_exit_0'] = res.get('returncode') == 0
                checks[f'{tag}_iperf3_server_exit_0'] = rec['server'].get('returncode') == 0
                checks[f'{tag}_iperf3_cleanup_verified'] = rec['cleanup_verified']
                checks[f'{tag}_iperf3_csv_ok'] = raw.exists() and csv_ok('iperf3', raw, common)
                if not rec['cleanup_verified']:
                    raise RuntimeError(f'không xác minh được iperf3 server {dst}:{IPERF_PORT} đã dừng; '
                                       'không chạy tiếp, không kết luận testbed rảnh')
            try:
                verify_state(f'after step {index} {step["phase"]} {tag}')
            except NetworkChanged:
                invalid[tag] = 'network_changed_during_step'
                raise
        verify_state('before summary')
        checks['network_state_unchanged'] = True
    except NetworkChanged as error:
        checks['network_state_unchanged'] = False
        result['invalid_reason'] = 'network_changed'
        result['error'] = f'NetworkChanged: {error}'
    except Exception as error:  # noqa: BLE001 — mọi lỗi đều phải ghi vào result.json
        result['error'] = f'{type(error).__name__}: {error}'
    finally:
        if expected.get('state'):
            # Summary luôn được ghi (kể cả khi dừng giữa chừng) để chỉ rõ cặp nào hợp lệ/không.
            aborted = 'error' in result
            rows = [summarize_pair(run_id, profile, out / f'{s}-{d}', s, d, not args.no_iperf3,
                                   invalid_reason=invalid.get(f'{s}-{d}') or
                                   ('run_aborted_network_changed' if result.get('invalid_reason') else None),
                                   aborted=aborted)
                    for s, d in pairs]
            write_summary(out / 'baseline-summary.csv', rows)
            rows_written = True
            for tag, reason in invalid.items():
                # CSV trong thư mục cặp được sinh trước khi phát hiện đổi trạng thái: đánh dấu ngay cạnh chúng.
                save_json(out / tag / 'INVALID.json', {'pair': tag, 'reason': reason,
                                                       'labelled_state': expected['state'],
                                                       'see': 'state-checks.jsonl, result.json'})
            checks['summary_all_pairs_ok'] = all(r['value_status'] == 'ok' for r in rows)
        result['success'] = rows_written and 'error' not in result and all(checks.values())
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
