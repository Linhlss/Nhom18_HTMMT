#!/usr/bin/env python3
"""Turn one matrix directory (scripts/run-matrix.py) into tables and charts for the report.

    python3 analysis/summarize_matrix.py results/raw/<matrix> --out results/<matrix>

Latency figures are recomputed from every run's requests.csv and must equal what the dashboard showed.
Tables need only the standard library. Charts are added when matplotlib is installed.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.stats import percentile_nearest_rank  # noqa: E402
from workload.config import offered_load_mbps  # noqa: E402

SPINE_LINKS = {'spine1': ('leaf1-spine1', 'spine1-leaf2'), 'spine2': ('leaf1-spine2', 'spine2-leaf2')}
METRICS = ('response_mean_ms', 'response_p50_ms', 'response_p95_ms', 'goodput_s2c_mbps',
           'spine1_util_mean_pct', 'spine2_util_mean_pct', 'busiest_util_peak_pct', 'dropped_pkts')
COLUMNS = ('cell', 'repeat', 'profile', 'flows', 'run_id', 'samples', 'offered_s2c_mbps', *METRICS,
           'response_p99_ms', 'response_max_ms', 'send_lag_max_ms', 'alerts', 'recommends_b')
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


def summarize_run(base, attempt, offered):
    directory = base / attempt['directory']
    job, metrics, telemetry = (load(directory / f'{name}.json') for name in ('job', 'metrics', 'telemetry'))
    rows = [r for r in checked_csv(directory, job) if r['is_warmup'] == '0']
    if any(r['status'] != 'OK' for r in rows):
        raise DataError(f'{directory}: a valid run contains failed requests')
    latency = [float(r['app_response_ms']) for r in rows]
    shown = metrics['data']
    if len(latency) != shown['ok_measurement_rows'] or abs(percentile_nearest_rank(latency, 95) - shown['app_response_p95_ms']) > 1e-6:
        raise DataError(f'{directory}: raw requests do not reproduce the displayed P95')
    windows = telemetry['data']['link_metrics']

    def utilization(link):
        return [max(w['tx_mbps'], w['rx_mbps']) * 100 / w['capacity_mbps'] for w in windows
                if w['link_name'] == link and w['value_status'] == 'ok']
    spine = {name: [utilization(link) for link in links] for name, links in SPINE_LINKS.items()}
    drops = [w[f'{d}_dropped_pkts'] for w in windows for d in ('tx', 'rx')]
    alerts = load(directory / 'alerts.json')['data']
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
    return result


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


def report(manifest, runs, groups, pairs, ping, missing):
    with_sd = lambda g, m: vn(g[m + '_mean']) + (' ± ' + vn(g[m + '_sd']) if g[m + '_sd'] is not None else '')  # noqa: E731
    invalid = [a for a in manifest['attempts'] if not a['valid']]
    lines = [f'# Kết quả ma trận `{manifest["label"]}`', '',
             f'Đo từ {manifest["started_utc"]} trên kernel `{manifest["kernel"]}`, phiên mạng '
             f'`{manifest["identity"]["network_session_id"]}`. {len(runs)} lượt hợp lệ, {len(invalid)} lượt không đạt.', '']
    if missing:
        lines += [f'**CHƯA ĐỦ MA TRẬN.** Thiếu: {", ".join(missing)}.', '']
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
              '| Luồng | Chỉ số | A | B | Thay đổi | Khoảng | Xu hướng ở B |', '|---:|---|---:|---:|---:|---:|---|']
    for p in pairs:
        lines.append(f'| {p["flows"]} | {names[p["metric"]]} | {vn(p["A_mean"])} | {vn(p["B_mean"])} | {vn(p["difference_pct"])}% | '
                     f'{vn(p["pair_pct_min"])}% đến {vn(p["pair_pct_max"])}% | {p["trend"]} |')
    rtt = [float(r['icmp_rtt_mean_ms']) for r in ping if r.get('icmp_rtt_mean_ms')]
    if rtt:
        lines += ['', f'RTT ICMP khi chưa có tải: trung bình {vn(statistics.mean(rtt), 2)} ms trên {len(rtt)} phép đo, '
                  f'từ {vn(min(rtt), 2)} đến {vn(max(rtt), 2)} ms.']
    if invalid:
        lines += ['', '## Lượt không đạt', ''] + [f'- `{a["cell"]}` lần {a["attempt"]} ({a["job_id"]}): {a["reason"]}' for a in invalid]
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
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest = load(args.matrix / 'manifest.json')
        valid = [a for a in manifest['attempts'] if a['valid']]
        if not valid:
            raise DataError('The matrix has no valid run')
        missing = [c['cell'] for c in manifest['plan'] if c['cell'] not in {a['cell'] for a in valid}]
        offered = {}
        for flows in {a['flows'] for a in valid}:
            config = json.loads(json.dumps(manifest['base_config']))
            config['workload']['concurrency'] = flows
            offered[flows] = offered_load_mbps(config)['server_to_client_mbps']
        runs = [summarize_run(args.matrix, a, offered[a['flows']]) for a in valid]
        hashes = {}
        for attempt in valid:
            job = load(args.matrix / attempt['directory'] / 'job.json')
            hashes.setdefault(attempt['flows'], set()).add(job['result']['workload_config_hash'])
        if any(len(h) != 1 for h in hashes.values()):
            raise DataError('Runs of one load level used different workload configurations')
    except (DataError, OSError, KeyError, TypeError) as error:
        print(f'LỖI DỮ LIỆU: {error}', file=sys.stderr)
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    groups, pairs, ping = aggregate(runs), compare(runs), idle_ping(args.matrix)
    write_csv(args.out / 'summary.csv', runs, COLUMNS)
    write_csv(args.out / 'aggregate.csv', groups)
    if pairs:
        write_csv(args.out / 'comparison.csv', pairs)
    if ping:
        write_csv(args.out / 'idle-ping.csv', ping)
    (args.out / 'report.md').write_text(report(manifest, runs, groups, pairs, ping, missing))
    drawn = charts(args.out, runs, groups)
    print(f'{len(runs)} lượt hợp lệ, thiếu {len(missing)} ô. Đã ghi {args.out}' + ('' if drawn else ' (chưa có biểu đồ: cần matplotlib)'))
    return 2 if missing else 0


if __name__ == '__main__':
    sys.exit(main())
