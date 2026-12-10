"""Bottleneck rule nhom18-link-monitor-v2 (docs/thresholds.md).

A link is a suspected bottleneck only when, in the same windows and on the traffic which crosses that link:
it stays highly utilized, and either response time or throughput confirms that requests suffer.
"""
import json
from pathlib import Path

from tools.stats import percentile_nearest_rank
from topology.model import LINKS

METHOD = 'nhom18-link-monitor-v2'
HIGH = 80
CONSECUTIVE = 3
MIN_SAMPLES = 20
RESPONSE_RATIO = 2.0
GOODPUT_RATIO = 0.9
LINK_NAMES = {f'{left}-{right}' for left, right, *_ in LINKS}
PRIMARY = {'leaf1-spine1', 'spine1-leaf2'}
ALTERNATE = {'leaf1-spine2', 'spine2-leaf2'}
REFERENCES = Path(__file__).with_name('response_reference.json')
SUSPECTED, UNCONFIRMED, INSUFFICIENT = 'suspected_bottleneck', 'high_utilization_only', 'insufficient_data'
TITLES = {SUSPECTED: 'Nghi nghẽn tại {}', UNCONFIRMED: 'Tải cao tại {}, chưa có dấu hiệu nghẽn',
          INSUFFICIENT: 'Tải cao tại {}, chưa đủ dữ liệu để kết luận nghẽn'}
# Every link is listed client side first, so its own interface receives the responses.
DIRECTIONS = {'tx': 'client → máy chủ', 'rx': 'máy chủ → client'}


def response_reference(workload):
    """Median response of the calibration run with the same payload, or None when it was never measured."""
    key = {name: workload.get(name) for name in ('req_size_bytes', 'resp_size_bytes', 'service_delay_ms')}
    return next((item for item in json.loads(REFERENCES.read_text())['references'] if item['workload'] == key), None)


class Requests:
    """Application log of one run, restricted to the traffic and the time of one alert."""
    def __init__(self, rows, workload, paths):
        self.workload, self.paths = workload, paths
        self.reference = response_reference(workload)
        self.rows = [dict(client=row['client_host'], server=row['server_host'], flow=row['flow_id'],
                          scheduled=int(row['scheduled_send_mono_ns']),
                          received=int(row['recv_mono_ns']) if row['status'] == 'OK' else None,
                          response_ms=float(row['app_response_ms']) if row['status'] == 'OK' else None) for row in rows]

    def crosses(self, link, row):
        left, right = link.split('-')
        if left in ('c1', 'c2'):
            return row['client'] == left
        if right in ('a1', 'a2'):
            return row['server'] == right
        spine = next((node for node in (left, right) if node.startswith('spine')), None)
        return spine is None or self.paths.get(row['client'], {}).get('spine') == spine

    def signals(self, link, direction, start_ns, end_ns):
        rows = [row for row in self.rows if self.crosses(link, row)]
        offered = [row for row in rows if start_ns <= row['scheduled'] < end_ns]
        completed = sum(row['received'] is not None and start_ns <= row['received'] < end_ns for row in rows)
        responses = [row['response_ms'] for row in offered if row['response_ms'] is not None]
        return [self.response_signal(responses), self.throughput_signal(offered, completed, direction, (end_ns - start_ns) / 1e9)]

    def response_signal(self, responses):
        signal = {'name': 'app_response_p50', 'unit': 'ms', 'samples': len(responses), 'value': None, 'reference': None,
                  'criterion': f'>= {RESPONSE_RATIO:g} x reference', 'state': 'unknown', 'reason': None}
        if self.reference is None:
            signal['reason'] = 'no reference measured for this payload'
        elif len(responses) < MIN_SAMPLES:
            signal['reason'] = f'fewer than {MIN_SAMPLES} responses in these windows'
        else:
            value, reference = percentile_nearest_rank(responses, 50), self.reference['app_response_p50_ms']
            signal.update(value=value, reference=reference, reference_run_id=self.reference['run_id'],
                          state='met' if value >= RESPONSE_RATIO * reference else 'not_met')
        return signal

    def throughput_signal(self, offered, completed, direction, seconds):
        """Goodput against offered load. Flows send in step, so one burst may straddle the edge of the windows."""
        size = self.workload['resp_size_bytes' if direction == 'rx' else 'req_size_bytes']
        mbps = lambda count: count * size * 8 / seconds / 1e6  # noqa: E731
        signal = {'name': 'goodput', 'unit': 'Mbps', 'samples': len(offered), 'value': mbps(completed), 'reference': mbps(len(offered)),
                  'criterion': f'< {GOODPUT_RATIO:g} x offered load and more than one burst short', 'state': 'unknown', 'reason': None}
        if len(offered) < MIN_SAMPLES:
            signal['reason'] = f'fewer than {MIN_SAMPLES} requests in these windows'
        else:
            burst = len({row['flow'] for row in offered})
            short = completed < GOODPUT_RATIO * len(offered) and len(offered) - completed > burst
            signal['state'] = 'met' if short else 'not_met'
        return signal


def utilization(row, direction):
    value = row[f'{direction}_mbps']
    return None if value is None else value * 100 / row['capacity_mbps']


def high_streaks(rows):
    """Every maximal series of consecutive windows at or above the limit, per link and direction."""
    streaks = []
    for link in sorted({row['link_name'] for row in rows}):
        windows = sorted((row for row in rows if row['link_name'] == link), key=lambda row: row['window_index'])
        for direction in ('tx', 'rx'):
            streak = []
            for row in (*windows, None):
                high = row is not None and (utilization(row, direction) or 0) >= HIGH
                if streak and (not high or streak[-1]['window_index'] + 1 != row['window_index']):
                    if len(streak) >= CONSECUTIVE:
                        streaks.append((link, direction, streak))
                    streak = []
                if high:
                    streak.append(row)
    return streaks


def alert(link, direction, streak, requests):
    levels = [utilization(row, direction) for row in streak]
    drops = [row[f'{direction}_dropped_pkts'] for row in streak]
    start, end = streak[0].get('window_start_mono_ns'), streak[-1].get('window_end_mono_ns')
    signals = requests.signals(link, direction, start, end) if requests is not None and None not in (start, end) else []
    states = {signal['state'] for signal in signals}
    assessment = SUSPECTED if 'met' in states else INSUFFICIENT if not signals or 'unknown' in states else UNCONFIRMED
    return {'code': 'high_link_utilization', 'title': TITLES[assessment].format(f'{link} ({DIRECTIONS[direction]})'),
            'assessment': assessment, 'link_name': link, 'direction': direction, 'threshold_pct': HIGH, 'windows_required': CONSECUTIVE,
            'windows': len(streak), 'first_window_index': streak[0]['window_index'], 'last_window_index': streak[-1]['window_index'],
            'start_utc': streak[0]['window_start_utc'], 'end_utc': streak[-1]['window_end_utc'],
            'start_mono_ns': start, 'end_mono_ns': end,
            'utilization_pct': sum(levels) / len(levels), 'utilization_peak_pct': max(levels),
            'dropped_pkts': None if None in drops else sum(drops), 'signals': signals}


def assess(rows, profile, paths, requests=None):
    alerts = [alert(link, direction, streak, requests) for link, direction, streak in high_streaks(rows)]
    peaks = {}
    for row in rows:
        for direction in ('tx', 'rx'):
            value = utilization(row, direction)
            if value is not None:
                peaks[row['link_name']] = max(peaks.get(row['link_name'], 0.0), value)
    recommendations = []
    busy = [item for item in alerts if item['link_name'] in PRIMARY and item['assessment'] == SUSPECTED]
    if (profile == 'A' and len(paths) == 2 and busy and ALTERNATE | {'c1-gw', 'c2-gw'} <= set(peaks)
            and max(peaks[link] for link in ALTERNATE) < 50
            and max(peaks[link] for link in ('c1-gw', 'c2-gw')) * 4 < HIGH):
        worst, spare = max(item['utilization_pct'] for item in busy), max(peaks[link] for link in ALTERNATE)
        response = next((s for item in busy for s in item['signals'] if s['name'] == 'app_response_p50' and s['value'] is not None), None)
        reason = f'Spine 1 chạy trung bình {worst:.0f}% dung lượng trong các cửa sổ cảnh báo, Spine 2 cao nhất {spare:.0f}%; cả hai client đều phát tải.'
        if response:
            reason += f' Thời gian phản hồi gấp {response["value"] / response["reference"]:.1f} lần mức tham chiếu.'.replace('.', ',', 1)
        recommendations.append({'code': 'review_profile_b', 'title': 'Cân nhắc thử Profile B', 'reason': reason,
                                'links': sorted({item['link_name'] for item in busy}), 'suggested_profile': 'B',
                                'operator_confirmation_required': True})
    return alerts, recommendations, peaks
