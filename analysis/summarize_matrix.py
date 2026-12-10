#!/usr/bin/env python3
"""Turn one matrix directory (scripts/run-matrix.py) into tables and charts for the report.

    python3 analysis/summarize_matrix.py results/raw/<matrix> --out results/<matrix>

Latency figures are recomputed from every run's requests.csv and must equal what the dashboard showed, and
every A/B pair is checked again against the saved Compare result. Result tables appear only when every planned
cell and pair passes. Otherwise the directory gets diagnostic.md and attempts.csv instead.

Exit code: 0 results written, 1 unusable data, 2 matrix incomplete (diagnostics only).
Tables need only the standard library. Charts are added when matplotlib is installed.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analysis.pairs import pair_problem  # noqa: E402
from measurement.detect import SUSPECTED  # noqa: E402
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


def load(path):
    return json.loads(Path(path).read_text())


def checked_csv(directory, job):
    """requests.csv of one run, verified against the checksum recorded by the worker."""
    path = directory / 'raw' / 'requests.csv'
    expected = next((a['sha256'] for a in job['artifacts'] if a['name'] == 'requests.csv'), None)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise DataError(f'{path}: checksum differs from the worker manifest')
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def summarize_run(base, attempt, offered, expected_samples):
    directory = base / attempt['directory']
    job, metrics, telemetry = (load(directory / f'{name}.json') for name in ('job', 'metrics', 'telemetry'))
    rows = [r for r in checked_csv(directory, job) if r['is_warmup'] == '0']
    if any(r['status'] != 'OK' for r in rows):
        raise DataError(f'{directory}: a valid run contains failed requests')
    latency = [float(r['app_response_ms']) for r in rows]
    if len(latency) != expected_samples:
        raise DataError(f'{directory}: {len(latency)} samples instead of {expected_samples}')
    shown = metrics['data']
    if len(latency) != shown['ok_measurement_rows'] or abs(percentile_nearest_rank(latency, 95) - shown['app_response_p95_ms']) > 1e-6:
        raise DataError(f'{directory}: raw requests do not reproduce the displayed P95')
    windows = telemetry['data']['link_metrics']

    def utilization(link):
        return [max(w['tx_mbps'], w['rx_mbps']) * 100 / w['capacity_mbps'] for w in windows
                if w['link_name'] == link and w['value_status'] == 'ok']
    spine = {name: [utilization(link) for link in links] for name, links in SPINE_LINKS.items()}
    drops = [w[f'{d}_dropped_pkts'] for w in windows for d in ('tx', 'rx')]
    alerts = [a for a in load(directory / 'alerts.json')['data'] if a['assessment'] == SUSPECTED]
    return {'cell': attempt['cell'], 'repeat': attempt['repeat'], 'profile': attempt['profile'], 'flows': attempt['flows'],
            'run_id': attempt['job_id'], 'samples': len(latency), 'offered_s2c_mbps': offered,
            'response_mean_ms': statistics.mean(latency),
            'response_p50_ms': percentile_nearest_rank(latency, 50),
            'response_p95_ms': percentile_nearest_rank(latency, 95),
            'response_p99_ms': percentile_nearest_rank(latency, 99), 'response_max_ms': max(latency),
            'send_lag_max_ms': max(float(r['send_lag_ms']) for r in rows),
            'goodput_s2c_mbps': shown['goodput']['resp_s2c_mbps'],
            'spine1_util_mean_pct': max(statistics.mean(x) for x in spine['spine1']),
            'spine2_util_mean_pct': max(statistics.mean(x) for x in spine['spine2']),
            'busiest_util_peak_pct': max(max(x) for links in spine.values() for x in links),
            'dropped_pkts': None if None in drops else sum(drops),
            'alerts': ' '.join(sorted({a['link_name'] for a in alerts})),
            'recommends_b': any(r.get('suggested_profile') == 'B' for r in load(directory / 'recommendations.json')['data'])}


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


def compare(runs):
    """B against A at the same load. Only three or more repeats moving the same way show a direction."""
    by_cell = {(r['flows'], r['repeat'], r['profile']): r for r in runs}
    result = []
    for flows in sorted({r['flows'] for r in runs}):
        repeats = sorted(n for f, n, p in by_cell if f == flows and p == 'A' and (f, n, 'B') in by_cell)
        for metric in COMPARED:
            pairs = [(by_cell[flows, n, 'A'][metric], by_cell[flows, n, 'B'][metric]) for n in repeats]
            if not pairs:
                continue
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


def pair_rows(runs):
    by_cell = {(r['flows'], r['repeat'], r['profile']): r for r in runs}
    rows = []
    for (flows, repeat, profile), a in sorted(by_cell.items()):
        b = by_cell.get((flows, repeat, 'B'))
        if profile == 'A' and b:
            for metric in COMPARED:
                rows.append({'flows': flows, 'repeat': repeat, 'run_a_id': a['run_id'], 'run_b_id': b['run_id'], 'metric': metric,
                             'A': a[metric], 'B': b[metric], 'delta': b[metric] - a[metric],
                             'delta_pct': (b[metric] - a[metric]) * 100 / a[metric] if a[metric] else None})
    return rows


def alert_rows(base, attempts):
    rows = []
    for attempt in attempts:
        for a in load(base / attempt['directory'] / 'alerts.json')['data']:
            signals = {s['name']: s for s in a['signals']}
            rows.append({'cell': attempt['cell'], 'run_id': attempt['job_id'], 'link': a['link_name'], 'direction': a['direction'],
                         'assessment': a['assessment'], 'windows': a['windows'], 'start_utc': a['start_utc'], 'end_utc': a['end_utc'],
                         'utilization_mean_pct': a['utilization_pct'], 'utilization_peak_pct': a['utilization_peak_pct'],
                         'dropped_pkts': a['dropped_pkts'],
                         **{f'{name}_{key}': signals.get(name, {}).get(key) for name in ('app_response_p50', 'goodput')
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


def problems(base, manifest):
    """Everything which keeps this matrix from being published."""
    found, valid = [], {}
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
    return found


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
              'Ở 1 luồng, A và B đi cùng một đường nên chênh lệch ở đó là mức nhiễu của phép đo.', '',
              '| Luồng | Chỉ số | A | B | Thay đổi | Khoảng | Xu hướng ở B | Vượt nhiễu ở 1 luồng |', '|---:|---|---:|---:|---:|---:|---|---|']
    for p in pairs:
        lines.append(f'| {p["flows"]} | {names[p["metric"]]} | {vn(p["A_mean"])} | {vn(p["B_mean"])} | {vn(p["difference_pct"])}% | '
                     f'{vn(p["pair_pct_min"])}% đến {vn(p["pair_pct_max"])}% | {p["trend"]} | '
                     f'{ {True: "có", False: "không", None: "—"}[p["exceeds_noise"]] } |')
    lines += ['', '## Điểm nghi nghẽn', '']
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
        found = problems(args.matrix, manifest)
        attempts = attempt_rows(args.matrix, manifest)
        valid = [a for a in manifest['attempts'] if a['valid']]
        runs = []
        if not found:
            offered = {}
            workload, execution = manifest['base_config']['workload'], manifest['base_config']['execution']
            for flows in {a['flows'] for a in valid}:
                config = json.loads(json.dumps(manifest['base_config']))
                config['workload']['concurrency'] = flows
                offered[flows] = offered_load_mbps(config)['server_to_client_mbps']
            per_flow = round(workload['rate_rps_per_flow'] * execution['duration_sec'])
            runs = [summarize_run(args.matrix, a, offered[a['flows']], per_flow * a['flows']) for a in valid]
            hashes = {}
            for attempt in valid:
                job = load(args.matrix / attempt['directory'] / 'job.json')
                hashes.setdefault(attempt['flows'], set()).add(job['result']['workload_config_hash'])
            if any(len(h) != 1 for h in hashes.values()):
                raise DataError('Runs of one load level used different workload configurations')
            alerts = alert_rows(args.matrix, valid)
    except (DataError, OSError, KeyError, TypeError, ValueError, StopIteration) as error:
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
    groups, pairs, ping = aggregate(runs), compare(runs), idle_ping(args.matrix)
    write_csv(args.out / 'summary.csv', runs, COLUMNS)
    write_csv(args.out / 'aggregate.csv', groups)
    write_csv(args.out / 'comparison.csv', pairs)
    write_csv(args.out / 'pairs.csv', pair_rows(runs))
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
