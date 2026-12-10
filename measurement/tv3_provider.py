"""Publish measured NetLab inputs and compare verified runs."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

from backend.adapters.csv_parser_adapter import parse_csv_file
from backend.web.common import atomic_json, digest
from measurement.link_monitor import link_windows, observed_paths, verified_shaping
from topology.model import LINKS
from workload.config import offered_load_mbps

METHOD = 'nhom18-link-monitor-v1'
HIGH = 80
CONSECUTIVE = 3
LINK_NAMES = {f'{left}-{right}' for left, right, *_ in LINKS}
PRIMARY = {'leaf1-spine1', 'spine1-leaf2'}
ALTERNATE = {'leaf1-spine2', 'spine2-leaf2'}


def assess(rows, profile, paths):
    active = {}
    alerts = []
    peaks = {}
    for row in rows:
        link = row['link_name']
        for direction in ('tx', 'rx'):
            key = (link, direction)
            value = row[f'{direction}_mbps']
            utilization = value * 100 / row['capacity_mbps'] if value is not None else None
            if utilization is not None:
                peaks[link] = max(peaks.get(link, 0.0), utilization)
            streak = active.setdefault(key, [])
            if (utilization is None or utilization < HIGH or
                    streak and streak[-1]['window_index'] + 1 != row['window_index']):
                streak.clear()
            if utilization is None or utilization < HIGH:
                continue
            streak.append(row)
            if len(streak) == CONSECUTIVE:
                alerts.append({'code': 'high_link_utilization', 'title': f'Tải cao tại {link} ({direction.upper()})',
                               'link_name': link, 'direction': direction, 'threshold_pct': HIGH,
                               'windows_required': CONSECUTIVE, 'start_utc': streak[0]['window_start_utc'],
                               'end_utc': row['window_end_utc'], 'utilization_pct': utilization,
                               'assessment': 'suspected_bottleneck'})
    recommendations = []
    busy = [alert['link_name'] for alert in alerts if alert['link_name'] in PRIMARY]
    if (profile == 'A' and len(paths) == 2 and busy
            and max(peaks[link] for link in ALTERNATE) < 50
            and max(peaks[link] for link in ('c1-gw', 'c2-gw')) * 4 < HIGH):
        recommendations.append({'code': 'review_profile_b', 'title': 'Cân nhắc thử Profile B',
                                'reason': 'Spine 1 có tải cao; cả hai client phát tải và Spine 2 còn dung lượng.',
                                'links': sorted(set(busy)), 'suggested_profile': 'B',
                                'operator_confirmation_required': True})
    return alerts, recommendations, peaks


def supporting_evidence(alert, rows, application, offered):
    """Other signals at the same time. They describe the effect; only utilization decides the alert."""
    drops = [row[f'{alert["direction"]}_dropped_pkts'] for row in rows if row['link_name'] == alert['link_name']]
    goodput = application['goodput_s2c_mbps']
    return {'dropped_pkts': None if None in drops else sum(drops),
            'offered_s2c_mbps': offered, 'goodput_s2c_mbps': goodput,
            'goodput_ratio': goodput / offered if goodput is not None and offered else None,
            'app_response_mean_ms': application['mean_ms'], 'app_response_p95_ms': application['p95_ms'],
            'failed_samples': application['failed_samples']}


def publish(provider, directory, summary, api_gid):
    """Publish one run and return whether every link was covered, so alerts could be assessed.

    A run whose requests failed under overload is still published: its kernel counters are valid and
    show where the traffic saturated. Compare only accepts succeeded runs with a sustained load.
    """
    sources = list(directory.glob('run-*/tv3-capture.json'))
    if len(sources) != 1:
        raise ValueError('Expected one runner link capture')
    source = sources[0]
    capture = json.loads(source.read_text())
    before, after = capture['before'], capture['after']
    if capture.get('error') or not before or not after:
        raise ValueError(capture.get('error') or 'Missing testbed condition snapshots')
    if any(before[key] != after[key] for key in ('shaping', 'boot_id', 'apply_size')):
        raise ValueError('Testbed conditions changed during capture')
    rates = verified_shaping(before['shaping'])
    paths = observed_paths(before['flows'], after['flows'], summary['profile'],
                           [f['client_host'] for f in summary['flows']])
    windows = summary['windows']
    if not windows['measurement_window_complete']:
        raise ValueError('The workload did not complete its measurement window')
    rows = link_windows(capture['samples'], windows, rates)
    counts = Counter(row['link_name'] for row in rows if row['value_status'] == 'ok')
    if not counts:
        raise ValueError('No valid post-warm-up link windows to publish')
    coverage = (set(counts) == LINK_NAMES and min(counts.values()) >= CONSECUTIVE
                and sum(counts.values()) == len(rows))
    alerts, recommendations, peaks = assess(rows, summary['profile'], paths) if coverage else ([], [], {})
    if summary['load_sustained'] is not True:
        # An empty list would read as "nothing to do" exactly when the network is overloaded.
        for item in recommendations:
            item['load_sustained'] = False
            item['reason'] += (' Lượt này chưa duy trì được tải hoặc có yêu cầu lỗi: '
                               'dùng để chẩn đoán, không dùng làm cặp so sánh A/B.')
    metrics = parse_csv_file(directory / 'requests.csv', data_source='real',
                             window_duration_s=windows['expected_window_s'],
                             measurement_start_ns=windows['measurement_start_mono_ns'])
    application = {'p95_ms': metrics.app_response_p95_ms, 'mean_ms': metrics.app_response_mean_ms,
                   'goodput_s2c_mbps': metrics.goodput.resp_s2c_mbps,
                   'goodput_c2s_mbps': metrics.goodput.req_c2s_mbps,
                   'samples': metrics.ok_measurement_rows,
                   'failed_samples': metrics.measurement_rows - metrics.ok_measurement_rows}
    config = directory / 'workload-config.json'
    offered = offered_load_mbps(json.loads(config.read_text()))['server_to_client_mbps'] if config.exists() else None
    for alert in alerts:
        alert['supporting_evidence'] = supporting_evidence(alert, rows, application, offered)
    run_id = summary['run_id']
    dest = provider / run_id
    if dest.exists():
        raise FileExistsError(f'TV3 provider output already exists for {run_id}')
    staging = Path(tempfile.mkdtemp(prefix='.tv3-', dir=provider))
    try:
        raw = []
        for file, name in ((source, 'kernel-counters.json'), (directory / 'requests.csv', 'requests.csv'),
                           (directory / 'summary.json', 'runner-summary.json')):
            target = staging / name
            shutil.copyfile(file, target)
            raw.append({'relative_path': f'{run_id}/{name}',
                        'sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
        common = {key: summary[key] for key in ('run_id', 'workload_config_hash', 'profile', 'network_session_id',
                                                'network_config_hash', 'windows')}
        common.update(schema_version=1, data_source='real', method=METHOD, sample_count=sum(counts.values()),
                      units={'throughput': 'Mbps', 'utilization': '%', 'latency': 'ms', 'window': 's', 'drops': 'packets'},
                      validity={'shaping_verified': True, 'paths_verified': True, 'complete_link_coverage': coverage,
                                'all_requests_ok': summary['status'] == 'OK', 'load_sustained': summary['load_sustained']},
                      raw_source=raw)
        atomic_json(staging / 'metrics.json', dict(common, data={
            'link_metrics': rows, 'paths': paths, 'link_peak_util_pct': peaks,
            'boot_id': before['boot_id'], 'shaping_hash': digest(before['shaping']),
            'application': application,
        }))
        if coverage:
            atomic_json(staging / 'alerts.json', dict(common, data=alerts))
            atomic_json(staging / 'recommendations.json', dict(common, data=recommendations))
        for path in staging.iterdir():
            if api_gid is not None:
                os.chown(path, -1, api_gid)
            path.chmod(0o640)
        if api_gid is not None:
            os.chown(staging, -1, api_gid)
        staging.chmod(0o750)
        staging.rename(dest)
        return coverage
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def flow_rates(summary):
    return {(f['flow_id'], f['client_host'], f['server_host']): f['actual_rate_rps'] for f in summary['flows']}


def compare_measured(job_a, job_b, measured_a, measured_b):
    """Treat a pilot as one paired measurement, with no estimate of repeat variability."""
    a, b = measured_a['data'], measured_b['data']
    if (not all(item['validity']['complete_link_coverage'] and item['validity']['shaping_verified']
                and item['validity']['paths_verified'] for item in (measured_a, measured_b))
            or any(a[key] != b[key] for key in ('boot_id', 'shaping_hash'))
            or measured_a['network_session_id'] != measured_b['network_session_id']
            or job_a['payload']['config_record_id'] != job_b['payload']['config_record_id']
            or a['application']['samples'] != b['application']['samples']):
        raise ValueError('Compare requires matched VM, testbed, HTB, configuration, measured samples and verified link/path data')
    left, right = flow_rates(job_a['result']), flow_rates(job_b['result'])
    if (not left or left.keys() != right.keys() or
            any(not left[k] or not right[k] or abs(left[k] - right[k]) / left[k] > .1 for k in left)):
        raise ValueError('Per-flow measured offered rates or endpoints do not match')
    result = {}
    for key in ('p95_ms', 'mean_ms', 'goodput_s2c_mbps', 'goodput_c2s_mbps'):
        va, vb = a['application'][key], b['application'][key]
        if va is None or vb is None:
            raise ValueError(f'Missing application metric: {key}')
        result[key] = {'A': va, 'B': vb, 'delta': vb - va,
                       'delta_pct': (vb - va) * 100 / va if va else None}
    return {
        'schema_version': 1, 'data_source': 'real', 'method': METHOD,
        'input_provenance': {job['job_id']: {k: job['result'][k] for k in ('workload_config_hash', 'network_config_hash',
                           'network_session_id', 'profile', 'windows')} for job in (job_a, job_b)},
        'validity': {'network_condition_equivalent': True, 'pair_count': 1},
        'raw_source': measured_a['raw_source'] + measured_b['raw_source'],
        'data': {'application': result, 'paths': {p: r['paths'] for p, r in (('A', a), ('B', b))},
                 'peak_util_pct': {p: r['link_peak_util_pct'] for p, r in (('A', a), ('B', b))}},
    }
