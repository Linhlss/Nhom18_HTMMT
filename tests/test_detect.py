"""Rule nhom18-link-monitor-v2. All rows and requests here are synthetic."""
import unittest

from measurement.detect import (ALTERNATE, CONSECUTIVE, INSUFFICIENT, LINK_NAMES, RESPONSE_RATIO, SUSPECTED, UNCONFIRMED,
                                Requests, assess, response_reference)

WORKLOAD = {'req_size_bytes': 1024, 'resp_size_bytes': 65536, 'service_delay_ms': 5.0}
REFERENCE = response_reference(WORKLOAD)['app_response_p50_ms']
SLOW, FAST = REFERENCE * (RESPONSE_RATIO + 1), REFERENCE
PATHS = {'A': {'c1': {'spine': 'spine1'}, 'c2': {'spine': 'spine1'}}, 'B': {'c1': {'spine': 'spine1'}, 'c2': {'spine': 'spine2'}}}
SECOND = 10**9


def link_rows(levels, windows=10):
    """levels: {(link, direction): percent or list of percents per window}."""
    rows = []
    for index in range(1, windows + 1):
        for link in sorted(LINK_NAMES):
            capacity = 25 if 'spine' in link else 100
            row = dict(link_name=link, window_index=index, capacity_mbps=capacity, window_start_utc=str(index), window_end_utc=str(index + 1),
                       window_start_mono_ns=index * SECOND, window_end_mono_ns=(index + 1) * SECOND, tx_dropped_pkts=0, rx_dropped_pkts=0)
            for direction in ('tx', 'rx'):
                level = levels.get((link, direction), 5)
                level = level[index - 1] if isinstance(level, list) else level
                row[f'{direction}_mbps'] = None if level is None else capacity * level / 100
            rows.append(row)
    return rows


def requests(response_ms, profile='A', flows=8, rate=5, seconds=12, lost=0.0, workload=WORKLOAD):
    """response_ms: number, or a function of the client."""
    rows = []
    for flow in range(flows):
        client = 'c1' if flow % 2 == 0 else 'c2'
        for k in range(seconds * rate):
            scheduled = int(k * SECOND / rate)
            value = response_ms(client) if callable(response_ms) else response_ms
            ok = (k % 10) >= lost * 10
            rows.append(dict(client_host=client, server_host='a1' if flow % 4 < 2 else 'a2', flow_id=flow, scheduled_send_mono_ns=scheduled,
                             recv_mono_ns=scheduled + int(value * 1e6) if ok else '', status='OK' if ok else 'TIMEOUT',
                             app_response_ms=value if ok else ''))
    return Requests(rows, workload, PATHS[profile])


BUSY = {('leaf1-spine1', 'rx'): 90, ('spine1-leaf2', 'rx'): 90}


def detect(levels, log, profile='A'):
    alerts, advice, _ = assess(link_rows(levels), profile, PATHS[profile], log)
    return [(a['link_name'], a['direction'], a['assessment']) for a in alerts], advice, alerts


class FourCases(unittest.TestCase):
    def test_low_load_is_silent_however_slow_the_responses_are(self):
        self.assertEqual(detect({}, requests(SLOW))[:2], ([], []))

    def test_congestion_names_only_the_busy_link_and_direction(self):
        found, advice, alerts = detect(BUSY, requests(SLOW))
        self.assertEqual(found, [('leaf1-spine1', 'rx', SUSPECTED), ('spine1-leaf2', 'rx', SUSPECTED)])
        self.assertEqual([item['suggested_profile'] for item in advice], ['B'])
        self.assertTrue(advice[0]['operator_confirmation_required'])
        self.assertIn('90%', advice[0]['reason'])
        self.assertIn('3,0 lần', advice[0]['reason'])
        self.assertEqual((alerts[0]['windows'], alerts[0]['first_window_index'], alerts[0]['last_window_index']), (10, 1, 10))
        self.assertIn('máy chủ → client', alerts[0]['title'])

    def test_missing_evidence_is_not_a_conclusion(self):
        other = dict(WORKLOAD, resp_size_bytes=4096)  # never calibrated
        for log in (None, requests(SLOW, rate=1, flows=1), requests(SLOW, workload=other)):
            found, advice, _ = detect(BUSY, log)
            self.assertEqual({state for *_, state in found}, {INSUFFICIENT})
            self.assertEqual(advice, [])

    def test_no_switch_is_suggested_when_the_other_path_is_full(self):
        for link in ALTERNATE:
            found, advice, _ = detect(dict(BUSY, **{}) | {(link, 'rx'): 55}, requests(SLOW))
            self.assertIn(('leaf1-spine1', 'rx', SUSPECTED), found)
            self.assertEqual(advice, [])


class Signals(unittest.TestCase):
    def test_high_utilization_alone_is_reported_but_not_as_a_bottleneck(self):
        found, advice, alerts = detect(BUSY, requests(FAST))
        self.assertEqual({state for *_, state in found}, {UNCONFIRMED})
        self.assertEqual(advice, [])
        self.assertIn('chưa có dấu hiệu nghẽn', alerts[0]['title'])

    def test_lost_goodput_confirms_even_when_surviving_responses_are_fast(self):
        found, _, alerts = detect(BUSY, requests(FAST, lost=0.5))
        self.assertEqual({state for *_, state in found}, {SUSPECTED})
        self.assertEqual({s['name']: s['state'] for s in alerts[0]['signals']}, {'app_response_p50': 'not_met', 'goodput': 'met'})

    def test_one_burst_crossing_the_window_edge_is_not_lost_goodput(self):
        _, _, alerts = detect(BUSY, requests(190))  # every last burst arrives after the windows end
        self.assertEqual(next(s for s in alerts[0]['signals'] if s['name'] == 'goodput')['state'], 'not_met')

    def test_only_traffic_which_crosses_the_link_counts(self):
        # Profile B: c2 is slow, but its requests never cross spine1.
        found, _, _ = detect({('leaf1-spine1', 'rx'): 90}, requests(lambda client: SLOW if client == 'c2' else FAST, 'B'), 'B')
        self.assertEqual(found, [('leaf1-spine1', 'rx', UNCONFIRMED)])
        found, advice, _ = detect({('leaf1-spine2', 'rx'): 90}, requests(lambda client: SLOW if client == 'c2' else FAST, 'B'), 'B')
        self.assertEqual((found, advice), ([('leaf1-spine2', 'rx', SUSPECTED)], []))

    def test_drops_and_responses_outside_the_alert_windows_are_left_out(self):
        # Codex review of PR 21: 55 packets lost before the alert were added to its evidence.
        levels = {('leaf1-spine1', 'rx'): [5, 5, 5, 5, 90, 90, 90, 5, 5, 5]}
        rows = link_rows(levels)
        for row in rows:
            if row['link_name'] == 'leaf1-spine1':
                row['rx_dropped_pkts'] = 55 if row['window_index'] < 5 else 2
                row['tx_dropped_pkts'] = 1000  # the other direction
        log = requests(FAST)
        for row in log.rows:
            if not 5 * SECOND <= row['scheduled'] < 8 * SECOND:
                row['response_ms'] = SLOW * 10
        [item], _, _ = assess(rows, 'A', PATHS['A'], log)
        self.assertEqual((item['dropped_pkts'], item['windows'], item['start_mono_ns'], item['end_mono_ns']), (6, 3, 5 * SECOND, 8 * SECOND))
        self.assertEqual(item['assessment'], UNCONFIRMED)
        self.assertEqual(item['signals'][0]['samples'], 120)

    def test_unknown_drops_stay_unknown(self):
        rows = link_rows(BUSY)
        rows[4]['rx_dropped_pkts'] = None
        alerts = assess(rows, 'A', PATHS['A'], requests(SLOW))[0]
        self.assertEqual([a['dropped_pkts'] for a in alerts if a['link_name'] == rows[4]['link_name']], [None])


class Streaks(unittest.TestCase):
    def test_short_or_interrupted_series_do_not_alert(self):
        for levels in ([90, 90, 5] * 3 + [90], [90, None, 90, 90, None, 90, 90, None, 90, 90], [79.9] * 10):
            self.assertEqual(detect({('leaf1-spine1', 'rx'): levels}, requests(SLOW))[0], [])

    def test_a_missing_window_breaks_the_series(self):
        rows = [row for row in link_rows({('leaf1-spine1', 'rx'): 90}, windows=CONSECUTIVE + 1) if row['window_index'] != 2]
        self.assertEqual(assess(rows, 'A', PATHS['A'], requests(SLOW))[0], [])

    def test_two_separate_series_are_two_alerts(self):
        found, _, _ = detect({('leaf1-spine1', 'rx'): [90] * 4 + [5] + [90] * 5}, requests(SLOW))
        self.assertEqual(len(found), 2)


if __name__ == '__main__':
    unittest.main()
