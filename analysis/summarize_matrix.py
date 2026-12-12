#!/usr/bin/env python3
"""Turn one matrix directory (scripts/run-matrix.py) into tables and charts for the report.

    python3 analysis/summarize_matrix.py results/raw/<matrix> --out results/<matrix>

Latency figures are recomputed from every run's requests.csv and must equal what the dashboard showed. Link
figures and alerts are recomputed from the raw counters with the current rule of measurement/detect.py. Every A/B pair is checked again against the saved Compare result, and only those checked pairs are compared. Result tables appear only when every planned
cell and pair passes. Otherwise the directory gets diagnostic.md and attempts.csv instead.

Exit code: 0 results written, 1 unusable data, 2 matrix incomplete (diagnostics only).
Tables need only the standard library. Charts are added when matplotlib is installed.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analysis.pairs import pair_problem  # noqa: E402
from backend.adapters.csv_parser_adapter import goodput_mbps  # noqa: E402
from measurement.detect import METHOD, SUSPECTED  # noqa: E402
from measurement.tv3_provider import assess_run  # noqa: E402
from tools.stats import percentile_nearest_rank  # noqa: E402
from workload.config import offered_load_mbps  # noqa: E402

SPINE_LINKS = {'spine1': ('leaf1-spine1', 'spine1-leaf2'), 'spine2': ('leaf1-spine2', 'spine2-leaf2')}
METRICS = ('response_mean_ms', 'response_p50_ms', 'response_p95_ms', 'response_p99_ms', 'goodput_s2c_mbps',
           'spine1_util_mean_pct', 'spine2_util_mean_pct', 'busiest_util_peak_pct', 'dropped_pkts')
COLUMNS = ('cell', 'repeat', 'profile', 'flows', 'run_id', 'samples', 'offered_s2c_mbps', *METRICS,
           'response_max_ms', 'send_lag_max_ms', 'alerts', 'recommends_b')
COMPARED = ('response_mean_ms', 'response_p95_ms', 'goodput_s2c_mbps', 'busiest_util_peak_pct')


class DataError(ValueError):
    """The matrix data is inconsistent; no table may be produced from it."""


# What damaged or incomplete files can raise while they are read.
UNUSABLE = (DataError, OSError, LookupError, TypeError, ValueError, AttributeError, StopIteration, csv.Error)


def load(path):
    return json.loads(Path(path).read_text())


def checked_csv(directory, job):
    """requests.csv of one run, verified against the checksum recorded by the worker."""
    path = directory / 'raw' / 'requests.csv'
    expected = next((a['sha256'] for a in job['artifacts'] if a['name'] == 'requests.csv'), None)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise DataError(f'{path}: checksum differs from the worker manifest')
    return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline='')))


def checked_links(directory, job, telemetry):
    """Link windows and alerts of one run, recomputed from its raw counters after verifying their checksum."""
    sources = list((directory / 'raw').glob('run-*/tv3-capture.json'))
    recorded = next((s['sha256'] for s in telemetry['raw_source'] if s['relative_path'].endswith('/kernel-counters.json')), None)
    if len(sources) != 1 or hashlib.sha256(sources[0].read_bytes()).hexdigest() != recorded:
        raise DataError(f'{directory}: the raw link counters differ from the published ones')
    return assess_run(directory / 'raw', job['result'])


def summarize_run(base, attempt, offered, expected_samples):
    directory = base / attempt['directory']
    job, metrics, telemetry = (load(directory / f'{name}.json') for name in ('job', 'metrics', 'telemetry'))
    if len(job['result']['flows']) != attempt['flows']:
        raise DataError(f'{directory}: {len(job["result"]["flows"])} flows instead of {attempt["flows"]}')
    rows = [r for r in checked_csv(directory, job) if r['is_warmup'] == '0']
    if any(r['status'] != 'OK' for r in rows):
        raise DataError(f'{directory}: a valid run contains failed requests')
    latency = [float(r['app_response_ms']) for r in rows]
    if len(latency) != expected_samples:
        raise DataError(f'{directory}: {len(latency)} samples instead of {expected_samples}')
    shown = metrics['data']
    if len(latency) != shown['ok_measurement_rows'] or abs(percentile_nearest_rank(latency, 95) - shown['app_response_p95_ms']) > 1e-6:
        raise DataError(f'{directory}: raw requests do not reproduce the displayed P95')
    window_s = float(job['result']['windows']['expected_window_s'])
    response_bytes = [int(row['resp_bytes_received']) for row in rows]
    if not math.isfinite(window_s) or window_s <= 0 or any(size < 0 for size in response_bytes):
        raise DataError(f'{directory}: invalid measurement window or response byte counts for goodput')
    goodput = goodput_mbps(sum(response_bytes), window_s)
    if goodput != shown['goodput']['resp_s2c_mbps']:
        raise DataError(f'{directory}: raw requests do not reproduce the displayed goodput')
    links = checked_links(directory, job, telemetry)
    if not links['coverage']:
        raise DataError(f'{directory}: some link windows are missing')
    windows = links['rows']

    def utilization(link):
        return [max(w['tx_mbps'], w['rx_mbps']) * 100 / w['capacity_mbps'] for w in windows
                if w['link_name'] == link and w['value_status'] == 'ok']
    spine = {name: [utilization(link) for link in links] for name, links in SPINE_LINKS.items()}
    drops = [w[f'{d}_dropped_pkts'] for w in windows for d in ('tx', 'rx')]
    alerts = [a for a in links['alerts'] if a['assessment'] == SUSPECTED]
    return {'cell': attempt['cell'], 'repeat': attempt['repeat'], 'profile': attempt['profile'], 'flows': attempt['flows'],
            'run_id': attempt['job_id'], 'samples': len(latency), 'offered_s2c_mbps': offered,
            'response_mean_ms': statistics.mean(latency),
            'response_p50_ms': percentile_nearest_rank(latency, 50),
            'response_p95_ms': percentile_nearest_rank(latency, 95),
            'response_p99_ms': percentile_nearest_rank(latency, 99), 'response_max_ms': max(latency),
            'send_lag_max_ms': max(float(r['send_lag_ms']) for r in rows),
            'goodput_s2c_mbps': goodput,
            'spine1_util_mean_pct': max(statistics.mean(x) for x in spine['spine1']),
            'spine2_util_mean_pct': max(statistics.mean(x) for x in spine['spine2']),
            'busiest_util_peak_pct': max(max(x) for links in spine.values() for x in links),
            'dropped_pkts': None if None in drops else sum(drops),
            'alerts': ' '.join(sorted({a['link_name'] for a in alerts})),
            'recommends_b': any(r['suggested_profile'] == 'B' for r in links['recommendations']), 'all_alerts': links['alerts']}


def aggregate(runs):
    groups = {}
    for run in runs:
        groups.setdefault((run['flows'], run['profile']), []).append(run)
    result = []
    for (flows, profile), members in sorted(groups.items()):
        row = {'flows': flows, 'profile': profile, 'runs': len(members), 'offered_s2c_mbps': members[0]['offered_s2c_mbps'],
               'runs_with_alert': sum(bool(m['alerts']) for m in members)}
        for metric in METRICS:
            values = [m[metric] for m in members if m[metric] is not None]
            row.update({f'{metric}_mean': statistics.mean(values) if values else None,
                        f'{metric}_sd': statistics.stdev(values) if len(values) > 1 else None,
                        f'{metric}_min': min(values, default=None), f'{metric}_max': max(values, default=None)})
        result.append(row)
    return result


def compare(runs, checked):
    """B against A at the same load. Only three or more repeats moving the same way show a direction."""
    by_id = {r['run_id']: r for r in runs}
    result = []
    for flows in sorted({pair['flows'] for pair in checked}):
        sides = [(by_id[pair['run_a_id']], by_id[pair['run_b_id']]) for pair in checked if pair['flows'] == flows]
        for metric in COMPARED:
            pairs = [(a[metric], b[metric]) for a, b in sides]
            a, b = (statistics.mean(side) for side in zip(*pairs))
            changes = [(y - x) * 100 / x if x else None for x, y in pairs]
            signs = {0 if abs(y - x) < 1e-3 * abs(x) else (1 if y > x else -1) for x, y in pairs}
            trend = ('không đổi' if signs == {0} else 'chưa đủ lần lặp' if len(pairs) < 3 else
                     'tăng' if signs == {1} else 'giảm' if signs == {-1} else 'không nhất quán')
            result.append({'flows': flows, 'metric': metric, 'pairs': len(pairs), 'A_mean': a, 'B_mean': b, 'difference': b - a,
                           'difference_pct': (b - a) * 100 / a if a else None,
                           'pair_pct_min': None if None in changes else min(changes),
                           'pair_pct_max': None if None in changes else max(changes),
                           'trend': trend})
    # One flow takes the same path in A and B, so its differences show what the measurement itself varies by.
    for row in result:
        control = next((r for r in result if r['metric'] == row['metric'] and r['flows'] == 1), None)
        limits = [abs(control[k]) for k in ('pair_pct_min', 'pair_pct_max') if control[k] is not None] if control else []
        row['control_noise_pct'] = max(limits, default=None)
        row['exceeds_noise'] = None if row['flows'] == 1 or not limits or row['difference_pct'] is None else abs(row['difference_pct']) > max(limits)
    return result


def pair_rows(runs, checked):
    by_id = {r['run_id']: r for r in runs}
    rows = []
    for pair in sorted(checked, key=lambda p: (p['flows'], p['repeat'])):
        a, b = by_id[pair['run_a_id']], by_id[pair['run_b_id']]
        for metric in COMPARED:
            rows.append({'flows': pair['flows'], 'repeat': pair['repeat'], 'run_a_id': a['run_id'], 'run_b_id': b['run_id'], 'metric': metric,
                         'A': a[metric], 'B': b[metric], 'delta': b[metric] - a[metric],
                         'delta_pct': (b[metric] - a[metric]) * 100 / a[metric] if a[metric] else None})
    return rows


def alert_rows(runs):
    rows = []
    for run in runs:
        for a in run['all_alerts']:
            signals = {s['name']: s for s in a['signals']}
            rows.append({'cell': run['cell'], 'run_id': run['run_id'], 'method': METHOD, 'link': a['link_name'], 'direction': a['direction'],
                         'assessment': a['assessment'], 'windows': a['windows'], 'start_utc': a['start_utc'], 'end_utc': a['end_utc'],
                         'utilization_mean_pct': a['utilization_pct'], 'utilization_peak_pct': a['utilization_peak_pct'],
                         'dropped_pkts': a['dropped_pkts'],
                         **{f'{name}_{key}': signals.get(name, {}).get(key) for name in ('transfer_time_p50', 'goodput')
                            for key in ('state', 'value', 'reference')}})
    return rows


def attempt_rows(base, manifest):
    """Every attempt, so a reader can judge what the refused ones would have changed."""
    rows = []
    for a in manifest['attempts']:
        row = {key: a.get(key) for key in ('cell', 'attempt', 'job_id', 'state', 'valid', 'reason', 'worst_send_lag_ms', 'heartbeat_worst_ms')}
        shown = load(base / a['directory'] / 'metrics.json').get('data') or {}
        rows.append(dict(row, response_mean_ms=shown.get('app_response_mean_ms'), response_p95_ms=shown.get('app_response_p95_ms')))
    return rows


def cell_name(cell):
    return f'r{cell["repeat"]}-{cell["profile"]}-f{cell["flows"]}'


def plan_problems(manifest):
    """Every label used to group or pair runs must agree with the plan, and the plan must hold whole pairs."""
    plan = {cell['cell']: cell for cell in manifest['plan']}
    found = [f'plan: {name} is labelled {cell_name(cell)}' for name, cell in plan.items() if name != cell_name(cell)]
    if len(plan) != len(manifest['plan']):
        found.append('plan: a cell is listed twice')
    for repeat, flows in sorted({(c['repeat'], c['flows']) for c in plan.values()}):
        found += [f'plan: r{repeat}-{profile}-f{flows} is missing' for profile in 'AB' if f'r{repeat}-{profile}-f{flows}' not in plan]
    for attempt in manifest['attempts']:
        cell = plan.get(attempt['cell'])
        if cell is None:
            found.append(f'{attempt["cell"]}: measured outside the plan')
        elif any(attempt[key] != cell[key] for key in ('repeat', 'profile', 'flows')):
            found.append(f'{attempt["cell"]}: labelled {cell_name(attempt)}')
    jobs = [attempt['job_id'] for attempt in manifest['attempts']]
    found += [f'run {job} is listed more than once' for job in sorted({job for job in jobs if jobs.count(job) > 1})]
    names = [pair['pair'] for pair in manifest.get('pairs', [])]
    planned = {f'r{cell["repeat"]}-f{cell["flows"]}' for cell in plan.values()}
    found += [f'pair {name}: not in the plan' for name in sorted(set(names) - planned)]
    found += [f'pair {name}: listed more than once' for name in sorted({name for name in names if names.count(name) > 1})]
    return found


def check(base, manifest):
    """Everything which keeps this matrix from being published, and the A/B pairs which passed every check.

    Tables are made from the returned pairs only, never by pairing the runs a second time.
    """
    found, valid, checked = plan_problems(manifest), {}, []
    for attempt in manifest['attempts']:
        if attempt['valid'] and attempt['cell'] in valid:
            found.append(f'{attempt["cell"]}: more than one valid run')
        elif attempt['valid']:
            valid[attempt['cell']] = attempt
    found += [f'{cell["cell"]}: no valid run' for cell in manifest['plan'] if cell['cell'] not in valid]
    recorded = {pair['pair']: pair for pair in manifest.get('pairs', [])}
    for repeat, flows in sorted({(c['repeat'], c['flows']) for c in manifest['plan']}):
        name, sides = f'r{repeat}-f{flows}', [valid.get(f'r{repeat}-{profile}-f{flows}') for profile in 'AB']
        pair = recorded.get(name)
        if None in sides:
            continue  # already reported as a missing run
        if pair is None or pair['state'] != 'ready':
            found.append(f'pair {name}: {pair["state"] if pair else "missing"}: {pair["reason"] if pair else "Compare was never asked"}')
            continue
        if [pair['run_a_id'], pair['run_b_id']] != [side['job_id'] for side in sides]:
            found.append(f'pair {name}: the manifest pairs other runs')
            continue
        raw = (base / pair['file']).read_bytes()
        if hashlib.sha256(raw).hexdigest() != pair['sha256']:
            found.append(f'pair {name}: the Compare file changed after the measurement')
            continue
        runs = [{kind: load(base / side['directory'] / f'{kind}.json') for kind in ('job', 'telemetry')} for side in sides]
        if [run['job']['job_id'] for run in runs] != [side['job_id'] for side in sides]:
            found.append(f'pair {name}: a run directory holds another run')
            continue
        reason = pair_problem(json.loads(raw), *runs, manifest['identity'])
        if reason:
            found.append(f'pair {name}: {reason}')
        else:
            checked.append({'pair': name, 'repeat': repeat, 'flows': flows, 'run_a_id': pair['run_a_id'], 'run_b_id': pair['run_b_id']})
    return found, checked


def examine(base, manifest):
    """(problems, checked pairs, attempts, runs, alerts): every check the tables depend on, or an UNUSABLE error.

    scripts/run-matrix.py calls this too, so it never reports a complete matrix which would be refused here.
    """
    found, checked = check(base, manifest)
    attempts = attempt_rows(base, manifest)
    if found:
        return found, checked, attempts, [], []
    valid = [a for a in manifest['attempts'] if a['valid']]
    offered = {}
    workload, execution = manifest['base_config']['workload'], manifest['base_config']['execution']
    for flows in {a['flows'] for a in valid}:
        config = json.loads(json.dumps(manifest['base_config']))
        config['workload']['concurrency'] = flows
        offered[flows] = offered_load_mbps(config)['server_to_client_mbps']
    per_flow = round(workload['rate_rps_per_flow'] * execution['duration_sec'])
    runs = [summarize_run(base, a, offered[a['flows']], per_flow * a['flows']) for a in valid]
    hashes = {}
    for attempt in valid:
        job = load(base / attempt['directory'] / 'job.json')
        hashes.setdefault(attempt['flows'], set()).add(job['result']['workload_config_hash'])
    if any(len(h) != 1 for h in hashes.values()):
        raise DataError('Runs of one load level used different workload configurations')
    return found, checked, attempts, runs, alert_rows(runs)


def idle_ping(base):
    rows = []
    for path in sorted((base / 'baseline').glob('*/baseline-summary.csv')):
        with path.open(newline='') as stream:
            rows += [dict(row, source=path.parent.name) for row in csv.DictReader(stream)]
    return rows


def write_csv(path, rows, columns=None):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, columns or list(rows[0]), extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()})


def vn(value, digits=1):
    return '—' if value is None else f'{value:.{digits}f}'.replace('.', ',')


def official(manifest):
    """Three repeats of the full plan, measured on a committed release."""
    cells = {(c['profile'], c['flows']) for c in manifest['plan']}
    return (cells == {(p, f) for p in 'AB' for f in (1, 2, 4, 8)} and max(c['repeat'] for c in manifest['plan']) >= 3
            and bool(re.fullmatch('[0-9a-f]{40}', manifest['identity'].get('release', ''))))


def report(manifest, runs, groups, pairs, ping, alerts):
    with_sd = lambda g, m: vn(g[m + '_mean']) + (' ± ' + vn(g[m + '_sd']) if g[m + '_sd'] is not None else '')  # noqa: E731
    invalid = [a for a in manifest['attempts'] if not a['valid']]
    lines = [f'# Kết quả ma trận `{manifest["label"]}`', '',
             f'Đo từ {manifest["started_utc"]} trên kernel `{manifest["kernel"]}`, phiên mạng '
             f'`{manifest["identity"]["network_session_id"]}`, bản cài `{manifest["identity"].get("release")}`. '
             f'{len(runs)} lượt hợp lệ, {len(manifest.get("pairs", []))} cặp Compare đạt, {len(invalid)} lượt không đạt.', '']
    if not official(manifest):
        lines += ['**ĐỢT THỬ, không phải số liệu chính thức.**', '']
    lines += ['Giá trị là trung bình ± độ lệch chuẩn mẫu giữa các lần lặp. P95 tính theo hạng gần nhất trong từng lượt.', '',
              '| Luồng | Profile | Lượt | Tải đưa vào (Mbit/s) | Phản hồi TB (ms) | P95 (ms) | Goodput (Mbit/s) | Spine 1 TB (%) | Spine 2 TB (%) | Đỉnh tải spine (%) | Gói rơi | Lượt có cảnh báo |',
              '|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for g in groups:
        lines.append(f'| {g["flows"]} | {g["profile"]} | {g["runs"]} | {vn(g["offered_s2c_mbps"])} | {with_sd(g, "response_mean_ms")} | '
                     f'{with_sd(g, "response_p95_ms")} | {with_sd(g, "goodput_s2c_mbps")} | {with_sd(g, "spine1_util_mean_pct")} | '
                     f'{with_sd(g, "spine2_util_mean_pct")} | {with_sd(g, "busiest_util_peak_pct")} | {vn(g["dropped_pkts_mean"], 0)} | '
                     f'{g["runs_with_alert"]}/{g["runs"]} |')
    names = {'response_mean_ms': 'Phản hồi TB (ms)', 'response_p95_ms': 'P95 (ms)', 'goodput_s2c_mbps': 'Goodput (Mbit/s)',
             'busiest_util_peak_pct': 'Đỉnh tải spine (%)'}
    lines += ['', '## B so với A ở cùng mức tải', '',
              'Khoảng là thay đổi nhỏ nhất và lớn nhất giữa các cặp lặp. Chỉ kết luận tăng hoặc giảm khi mọi lần lặp cùng chiều. '
              'Ở 1 luồng, A và B đi cùng một đường. Cột cuối cho biết thay đổi có lớn hơn chênh lệch lớn nhất quan sát được ở 1 luồng hay không.', '',
              '| Luồng | Chỉ số | A | B | Thay đổi | Khoảng | Xu hướng ở B | Lớn hơn chênh lệch ở 1 luồng |', '|---:|---|---:|---:|---:|---:|---|---|']
    for p in pairs:
        lines.append(f'| {p["flows"]} | {names[p["metric"]]} | {vn(p["A_mean"])} | {vn(p["B_mean"])} | {vn(p["difference_pct"])}% | '
                     f'{vn(p["pair_pct_min"])}% đến {vn(p["pair_pct_max"])}% | {p["trend"]} | '
                     f'{ {True: "có", False: "không", None: "—"}[p["exceeds_noise"]] } |')
    lines += ['', '## Điểm nghi nghẽn', '', f'Tính lại từ bộ đếm và nhật ký gốc bằng luật `{METHOD}`.', '']
    suspected = {}
    for a in alerts:
        if a['assessment'] == SUSPECTED:
            suspected.setdefault((a['cell'].split('-', 1)[1], a['link'], a['direction']), set()).add(a['cell'])
    if suspected:
        lines += ['| Profile và tải | Liên kết | Chiều | Lượt có cảnh báo |', '|---|---|---|---:|']
        lines += [f'| {cell} | {link} | {"máy chủ → client" if direction == "rx" else "client → máy chủ"} | {len(cells)} |'
                  for (cell, link, direction), cells in sorted(suspected.items())]
    else:
        lines.append('Không có.')
    rtt = [float(r['icmp_rtt_mean_ms']) for r in ping if r.get('icmp_rtt_mean_ms')]
    if rtt:
        lines += ['', f'RTT ICMP khi chưa có tải: trung bình {vn(statistics.mean(rtt), 2)} ms trên {len(rtt)} phép đo, '
                  f'từ {vn(min(rtt), 2)} đến {vn(max(rtt), 2)} ms.']
    if invalid:
        lines += ['', '## Lượt không đạt', '', 'Số đo của các lượt này nằm trong `attempts.csv`, không tính vào các bảng trên.', ''] + [f'- `{a["cell"]}` lần {a["attempt"]} ({a["job_id"]}): {a["reason"]}' for a in invalid]
    return '\n'.join(lines) + '\n'


CHARTS = (('response_p95_ms', 'P95 thời gian phản hồi theo số luồng', 'mili giây', None),
          ('response_mean_ms', 'Thời gian phản hồi trung bình theo số luồng', 'mili giây', None),
          ('busiest_util_peak_pct', 'Mức sử dụng cao nhất của liên kết leaf–spine', '% dung lượng 25 Mbit/s', 80))
SERIES = {'A': ('#2a78d6', 'o', 'A: một đường'), 'B': ('#eb6834', 's', 'B: hai đường')}


def charts(out, runs, groups):
    try:
        import matplotlib
    except ModuleNotFoundError:
        return []
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    plt.rcParams.update({'font.size': 10, 'pdf.fonttype': 42, 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.edgecolor': '#c9c9c9', 'text.color': '#191919', 'axes.labelcolor': '#666666',
                         'xtick.color': '#666666', 'ytick.color': '#666666'})
    flows = sorted({r['flows'] for r in runs})
    written = []
    for metric, title, unit, threshold in CHARTS:
        figure, axis = plt.subplots(figsize=(5.6, 3.4))
        axis.grid(axis='y', color='#e6e6e6', linewidth=.8)
        axis.set_axisbelow(True)
        for (profile, (color, marker, label)), shift in zip(SERIES.items(), (-.06, .06)):
            mean = [g for g in groups if g['profile'] == profile]
            axis.plot([flows.index(g['flows']) + shift for g in mean], [g[f'{metric}_mean'] for g in mean], color=color, linewidth=2,
                      marker=marker, markersize=8, markeredgecolor='white', markeredgewidth=1.5, label=label, zorder=3)
            members = [r for r in runs if r['profile'] == profile]
            axis.scatter([flows.index(r['flows']) + shift for r in members], [r[metric] for r in members], s=14, color=color,
                         marker=marker, alpha=.45, linewidths=0, zorder=2)
        if threshold:
            axis.axhline(threshold, color='#666666', linewidth=1)
            axis.text(-.36, threshold + 1.5, f'ngưỡng cảnh báo {threshold}%', ha='left', va='bottom', color='#666666', fontsize=9)
        axis.set_xticks(range(len(flows)), [str(f) for f in flows])
        axis.set_xlim(-.4, len(flows) - .6)
        axis.set_ylim(0, 105 if threshold else 1.1 * max(r[metric] for r in runs))
        axis.set_xlabel('Số luồng')
        axis.set_ylabel(unit)
        axis.set_title(title, loc='left', fontsize=11, pad=28)
        axis.legend(frameon=False, loc='lower left', bbox_to_anchor=(-.02, 1), ncol=2, borderaxespad=.2)
        figure.text(.98, .02, 'Điểm mờ: từng lần lặp. Đường: trung bình.', ha='right', fontsize=8, color='#666666')
        figure.tight_layout(rect=(0, .05, 1, 1))
        for suffix in ('pdf', 'png'):
            path = out / f'{metric}.{suffix}'
            figure.savefig(path, dpi=200)
            written.append(path.name)
        plt.close(figure)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('matrix', type=Path)
    parser.add_argument('--out', type=Path, required=True, help='new or empty directory')
    args = parser.parse_args(argv)
    if args.out.exists() and any(args.out.iterdir()):
        parser.error('--out must be new or empty, so results of two matrices cannot mix')
    try:
        manifest = load(args.matrix / 'manifest.json')
        found, checked, attempts, runs, alerts = examine(args.matrix, manifest)
    except UNUSABLE as error:
        print(f'LỖI DỮ LIỆU: {error}', file=sys.stderr)
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    if attempts:
        write_csv(args.out / 'attempts.csv', attempts)
    if found:
        (args.out / 'diagnostic.md').write_text(f'# Ma trận `{manifest["label"]}` CHƯA ĐẠT\n\nKhông xuất bảng kết quả vì:\n\n'
                                                + ''.join(f'- {item}\n' for item in found))
        print('CHƯA ĐẠT, không xuất bảng kết quả:\n' + '\n'.join(f'  {item}' for item in found), file=sys.stderr)
        return 2
    groups, pairs, ping = aggregate(runs), compare(runs, checked), idle_ping(args.matrix)
    write_csv(args.out / 'summary.csv', runs, COLUMNS)
    write_csv(args.out / 'aggregate.csv', groups)
    write_csv(args.out / 'comparison.csv', pairs)
    write_csv(args.out / 'pairs.csv', pair_rows(runs, checked))
    if alerts:
        write_csv(args.out / 'alerts.csv', alerts)
    if ping:
        write_csv(args.out / 'idle-ping.csv', ping)
    (args.out / 'report.md').write_text(report(manifest, runs, groups, pairs, ping, alerts))
    drawn = charts(args.out, runs, groups)
    print(f'{len(runs)} lượt, {len(manifest["pairs"])} cặp đạt. Đã ghi {args.out}' + ('' if drawn else ' (chưa có biểu đồ: cần matplotlib)'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
