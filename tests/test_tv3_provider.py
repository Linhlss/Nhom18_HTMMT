from pathlib import Path
import tempfile
import unittest

from measurement.link_monitor import link_windows, observed_paths, verified_shaping
from measurement.tv3_provider import METHOD, assess, compare_measured, LINK_NAMES, publish
from topology.model import LINKS, SWITCHES, flow_rules


def counters(ifindex, rx):
    return {'ifindex': ifindex, 'stats64': {
        'tx': {'bytes': 0, 'packets': 0, 'dropped': 0},
        'rx': {'bytes': rx, 'packets': rx, 'dropped': 0},
    }}


def sample(ns, rx, ifindex=1):
    return {host: {'monotonic_ns': ns, 'utc': str(ns), 'read_ns': 1000,
                   'ports': {f'{node}-eth{port}': counters(ifindex, rx)
                             for node, _, port, *_ in LINKS}}
            for host in ('root', 'c1', 'c2', 'gw', 'fw', 'a1', 'a2')}


class LinkMonitorTests(unittest.TestCase):
    def test_publish_reads_capture_next_to_runner_outputs(self):
        with tempfile.TemporaryDirectory() as scratch:
            run = Path(scratch) / 'run-x'
            run.mkdir()
            capture = run / 'tv3-capture.json'
            capture.write_text('{"before":null,"after":null,"error":"read timed out"}')
            with self.assertRaisesRegex(ValueError, 'read timed out'):
                publish(Path(scratch), Path(scratch), {'run_id': 'example'}, None)

    def test_real_window_throughput_and_reset(self):
        measured = {'measurement_start_mono_ns': 2_000_000_000, 'measurement_end_mono_ns': 5_000_000_000}
        snapshots = [sample(1_000_000_000, 0), sample(2_000_000_000, 100),
                     sample(3_200_000_000, 1_500_100), sample(4_200_000_000, 500, ifindex=2)]
        rates = {f'{left}-eth{port}': rate for left, _, port, _, rate, *_ in LINKS}
        rows = link_windows(snapshots, measured, rates)
        link = [row for row in rows if row['link_name'] == 'leaf1-spine1']
        self.assertEqual(len(link), 2)
        self.assertEqual(link[0]['window_s'], 1.2)
        self.assertAlmostEqual(link[0]['rx_mbps'], 10.0)
        self.assertEqual(link[1]['value_status'], 'counter_reset')
        self.assertIsNone(link[1]['rx_mbps'])

    def test_shaping_requires_htb_and_correct_rate_on_both_ends(self):
        data = {}
        for left, right, lp, rp, rate, delay, queue in LINKS:
            for endpoint in (f'{left}-eth{lp}', f'{right}-eth{rp}'):
                data[endpoint] = {'class': f'class htb 5:1 root rate {rate}Mbit ceil {rate}Mbit',
                                  'qdisc': f'qdisc htb 5: root\nqdisc netem 10: parent 5:1 limit {queue} delay {delay}'}
        self.assertEqual(len(verified_shaping(data)), 20)
        data['spine1-eth1']['class'] = 'class htb 5:1 root rate 100Mbit ceil 100Mbit'
        with self.assertRaisesRegex(ValueError, 'spine1-eth1'):
            verified_shaping(data)

    def test_paths_require_matching_real_counters_on_expected_rules(self):
        def dump(profile, packets):
            return {switch: '\n'.join(rule.replace('priority=', f'n_packets={packets},priority=')
                                      for rule in flow_rules(profile)[switch]) for switch in SWITCHES}
        for profile, c2 in (('A', 'spine1'), ('B', 'spine2')):
            result = observed_paths(dump(profile, 0), dump(profile, 5), profile, ['c1', 'c2'])
            self.assertEqual(result['c2'], {'spine': c2, 'packets_delta': 5})
        with self.assertRaisesRegex(ValueError, 'No positive'):
            observed_paths(dump('A', 5), dump('A', 5), 'A', ['c2'])


class Tv3RulesTests(unittest.TestCase):
    def setUp(self):
        self.rows = [{'link_name': link, 'window_index': i, 'capacity_mbps': 25 if 'spine' in link else 100,
                      'window_start_utc': str(i), 'window_end_utc': str(i+1), 'tx_mbps': 0,
                      'rx_mbps': 22 if link == 'leaf1-spine1' else 10}
                     for i in range(1, 4) for link in sorted(LINK_NAMES)]

    def test_sustained_high_detected_once_and_a_recommends_b_with_headroom(self):
        alerts, recs, _ = assess(self.rows, 'A', {'c1': {}, 'c2': {}})
        self.assertEqual([(a['link_name'], a['direction']) for a in alerts], [('leaf1-spine1', 'rx')])
        self.assertEqual(recs[0]['suggested_profile'], 'B')
        self.assertTrue(recs[0]['operator_confirmation_required'])
        self.assertFalse(assess(self.rows, 'B', {'c1': {}, 'c2': {}})[1])

    def test_non_consecutive_low_or_no_alternative(self):
        for row in self.rows:
            if row['window_index'] == 2:
                row['rx_mbps'] = 1
        self.assertFalse(assess(self.rows, 'A', {'c1': {}, 'c2': {}})[0])
        for row in self.rows:
            if row['link_name'] in ('leaf1-spine1', 'leaf1-spine2'):
                row['rx_mbps'] = 22
        self.assertFalse(assess(self.rows, 'A', {'c1': {}, 'c2': {}})[1])

    def test_compare_withholds_result_when_shaping_or_offered_rate_differs(self):
        def example(profile, rate):
            job = {'job_id': profile, 'payload': {'config_record_id': 'fixed'},
                   'result': dict(profile=profile, network_session_id='one', windows={}, workload_config_hash='w',
                                  network_config_hash=profile, flows=[dict(flow_id=0, client_host='c2',
                                  server_host='a1', actual_rate_rps=rate)])}
            measured = {'method': METHOD, 'network_session_id': 'one', 'raw_source': [],
                        'validity': dict(complete_link_coverage=True, shaping_verified=True, paths_verified=True),
                        'data': dict(boot_id='boot', shaping_hash='same', paths={}, link_peak_util_pct={},
                                     application=dict(p95_ms=12 if profile == 'A' else 8, mean_ms=7,
                                                      goodput_s2c_mbps=4, goodput_c2s_mbps=.1, samples=4))}
            return job, measured
        a, left = example('A', 10)
        b, right = example('B', 10)
        result = compare_measured(a, b, left, right)
        self.assertEqual(result['data']['application']['p95_ms']['delta'], -4)
        b['result']['flows'][0]['actual_rate_rps'] = 6
        with self.assertRaisesRegex(ValueError, 'rates'):
            compare_measured(a, b, left, right)
        right['data']['shaping_hash'] = 'different'
        with self.assertRaisesRegex(ValueError, 'HTB'):
            compare_measured(a, b, left, right)
