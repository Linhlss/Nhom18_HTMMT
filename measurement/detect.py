"""Bottleneck rule nhom18-link-monitor-v3 (docs/thresholds.md).

A link is a suspected bottleneck only when, in the same windows and on the traffic which crosses that link:
in the same direction it stays highly utilized, and either transfer time or throughput confirms that requests suffer.
"""
import json
from pathlib import Path

from tools.stats import percentile_nearest_rank
from topology.model import LINKS

METHOD = 'nhom18-link-monitor-v3'
HIGH = 80
CONSECUTIVE = 3
MIN_SAMPLES = 20
TRANSFER_RATIO = 2.0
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
    """Transfer times of the calibration run with the same payload, or None when it was never measured."""
    key = {name: workload.get(name) for name in ('req_size_bytes', 'resp_size_bytes', 'service_delay_ms')}
    return next((item for item in json.loads(REFERENCES.read_text())['references'] if item['workload'] == key), None)


def server_times(directory):
    """When each request reached the server and when its response left, from the server logs of one run.

    Client and servers run on one kernel, so their monotonic clocks are the same clock.
    """
    times = {}
    for path in sorted(directory.glob('run-*/*/server-events.jsonl')):
        for line in path.read_text().splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue  # the last line of a server which was stopped while writing
            if event.get('event') == 'request':
                times[str(event['req_id'])] = (event['server_recv_mono_ns'], event['server_send_mono_ns'])
    return times


class Requests:
    """Application log of one run, restricted to the traffic, the direction and the time of one alert.

    In each direction a message leaves one end and arrives at the other: tx is the request, from the client's
    send to the server's receipt; rx is the response, from the server's send to the client's receipt.
    """
    def __init__(self, rows, workload, paths, served):
        self.workload, self.paths = workload, paths
        self.reference = response_reference(workload)
        self.rows = []
        for row in rows:
            reached, answered = served.get(str(row['req_id']), (None, None))
            received = int(row['recv_mono_ns']) if row['status'] == 'OK' else None
            self.rows.append({'client': row['client_host'], 'server': row['server_host'], 'flow': row['flow_id'],
                              'scheduled': int(row['scheduled_send_mono_ns']), 'status': row['status'],
                              'tx': (int(row['send_mono_ns']) if row['send_mono_ns'] else None, reached),
                              'rx': (answered, received)})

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
        return [self.transfer_signal(rows, direction, start_ns, end_ns), self.throughput_signal(rows, direction, start_ns, end_ns)]

    def transfer_signal(self, rows, direction, start_ns, end_ns):
        """Only messages which both left and arrived inside the windows. The slowest ones may arrive later and
        are left out, which can only lower the median, never raise an alert."""
        times = [(arrived - left) / 1e6 for left, arrived in (row[direction] for row in rows)
                 if left is not None and arrived is not None and start_ns <= left and arrived < end_ns]
        signal = {'name': 'transfer_time_p50', 'unit': 'ms', 'samples': len(times), 'value': None, 'reference': None,
                  'criterion': f'>= {TRANSFER_RATIO:g} x reference', 'state': 'unknown', 'reason': None}
        if self.reference is None:
            signal['reason'] = 'no reference measured for this payload'
        elif len(times) < MIN_SAMPLES:
            signal['reason'] = f'fewer than {MIN_SAMPLES} transfers in this direction inside these windows'
        else:
            value, reference = percentile_nearest_rank(times, 50), self.reference[f'{direction}_transfer_p50_ms']
            signal.update(value=value, reference=reference, reference_run_id=self.reference['run_id'],
                          state='met' if value >= TRANSFER_RATIO * reference else 'not_met')
        return signal

    def throughput_signal(self, rows, direction, start_ns, end_ns):
        """Goodput against offered load. Flows send in step, so one burst may straddle the edge of the windows."""
        offered = [row for row in rows if start_ns <= row['scheduled'] < end_ns]
        arrivals = [row[direction][1] for row in rows]
        completed = sum(arrived is not None and start_ns <= arrived < end_ns for arrived in arrivals)
        size = self.workload['resp_size_bytes' if direction == 'rx' else 'req_size_bytes']
        mbps = lambda count: count * size * 8 / ((end_ns - start_ns) / 1e9) / 1e6  # noqa: E731
        signal = {'name': 'goodput', 'unit': 'Mbps', 'samples': len(offered), 'value': None, 'reference': mbps(len(offered)),
                  'criterion': f'< {GOODPUT_RATIO:g} x offered load and more than one burst short', 'state': 'unknown', 'reason': None}
        if len(offered) < MIN_SAMPLES:
            signal['reason'] = f'fewer than {MIN_SAMPLES} requests in these windows'
        elif direction == 'tx' and any(row['tx'][1] is None for row in rows if row['scheduled'] < end_ns):
            # The server logs a request once it was answered, so a request it never logged may still have arrived.
            signal['reason'] = 'the server log does not show when every request arrived'
        else:
            burst = len({row['flow'] for row in offered})
            short = completed < GOODPUT_RATIO * len(offered) and len(offered) - completed > burst
            signal.update(value=mbps(completed), state='met' if short else 'not_met')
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
        transfer = next((s for item in busy for s in item['signals'] if s['name'] == 'transfer_time_p50' and s['value'] is not None), None)
        reason = f'Spine 1 chạy trung bình {worst:.0f}% dung lượng trong các cửa sổ cảnh báo, Spine 2 cao nhất {spare:.0f}%; cả hai client đều phát tải.'
        if transfer:
            ratio = f'{transfer["value"] / transfer["reference"]:.1f}'.replace('.', ',')
            reason += f' Thời gian truyền theo chiều đó gấp {ratio} lần mức tham chiếu.'
        recommendations.append({'code': 'review_profile_b', 'title': 'Cân nhắc thử Profile B', 'reason': reason,
                                'links': sorted({item['link_name'] for item in busy}), 'suggested_profile': 'B',
                                'operator_confirmation_required': True})
    return alerts, recommendations, peaks
