import csv
import json
from pathlib import Path
import tempfile
import unittest

from unittest import mock

from measurement import link_monitor
from measurement.link_monitor import INTERFACES, link_windows, observed_paths, verified_shaping
from measurement.tv3_provider import METHOD, compare_measured, publish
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

    def test_snapshot_reads_queue_drops_which_interface_counters_miss(self):
        links = [dict(counters(1, 0), ifname=name) for name in ('leaf1-eth2', 'lo')]
        qdiscs = [{'kind': 'htb', 'dev': 'leaf1-eth2', 'root': True, 'drops': 459},
                  {'kind': 'netem', 'dev': 'leaf1-eth2', 'parent': '5:1', 'drops': 459},
                  {'kind': 'noqueue', 'dev': 'lo', 'root': True, 'drops': 0}]
        output = json.dumps(links) + '\n' + json.dumps(qdiscs) + '\n\n'
        with mock.patch.object(link_monitor, 'read_command', return_value=output):
            ports = link_monitor.counter_snapshot('root')['ports']
        self.assertEqual(list(ports), ['leaf1-eth2'])
        self.assertEqual(ports['leaf1-eth2']['qdisc_drops'], 459)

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

    def test_far_end_drops_need_the_same_time_and_the_same_interface(self):
        # Codex re-review of PR 21: drops read two seconds later, or across a recreated interface, were added.
        second = 10**9
        measured = {'measurement_start_mono_ns': 0, 'measurement_end_mono_ns': 9 * second}
        rates = {f'{left}-eth{port}': rate for left, _, port, _, rate, *_ in LINKS}

        def drops(late_ns=0, ifindex=1, read_ns=1000):
            snapshots = [sample(i * second, 0) for i in (2, 3)]
            for i, snapshot in enumerate(snapshots):
                far = dict(counters(ifindex if i else 1, 0), qdisc_drops=55 * i)
                snapshot['c1']['ports']['c1-eth0']['qdisc_drops'] = 0
                snapshot['gw']['ports']['gw-eth0'] = far
                snapshot['gw'].update(monotonic_ns=snapshot['gw']['monotonic_ns'] + late_ns, read_ns=read_ns)
            return next(r for r in link_windows(snapshots, measured, rates) if r['link_name'] == 'c1-gw')['rx_dropped_pkts']

        self.assertEqual(drops(), 55)
        self.assertEqual(drops(late_ns=50_000_000), 55)
        for broken in ({'late_ns': 2 * second}, {'late_ns': -2 * second}, {'ifindex': 2}, {'read_ns': 400_000_000}):
            with self.subTest(broken=broken):
                self.assertIsNone(drops(**broken))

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


class OverloadedRunTests(unittest.TestCase):
    """Synthetic capture of a saturated profile A run; these are not measured values."""
    def publish(self, status, sustained):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        directory, provider = root / 'job', root / 'provider'
        (directory / 'run-x').mkdir(parents=True)
        provider.mkdir()
        second = 10**9
        rates = {f'{left}-eth{port}': rate for left, _, port, _, rate, *_ in LINKS}
        busy = {'leaf1-eth2', 'spine1-eth2'}
        samples = [sample(i * second, 0) for i in range(6)]
        for i, snapshot in enumerate(samples):
            for left, right, lp, rp, *_ in LINKS:  # far ends are only read for their queue drops
                far = f'{right}-eth{rp}'
                snapshot[INTERFACES[far]]['ports'].setdefault(far, counters(1, 0))
            for item in snapshot.values():
                for name, port in item['ports'].items():
                    port['stats64']['rx']['bytes'] = int(i * (24 if name in busy else 1) * 1e6 / 8)
                    port['qdisc_drops'] = 0
        shaping = {}
        for left, right, lp, rp, rate, delay, queue in LINKS:
            for endpoint in (f'{left}-eth{lp}', f'{right}-eth{rp}'):
                shaping[endpoint] = {'class': f'class htb 5:1 root rate {rate}Mbit ceil {rate}Mbit',
                                     'qdisc': f'qdisc htb 5: root\nqdisc netem 10: parent 5:1 limit {queue} delay {delay}'}
        self.assertEqual(len(rates), len(LINKS))
        conditions = [{'shaping': shaping, 'boot_id': 'b', 'apply_size': 0,
                       'flows': {switch: '\n'.join(rule.replace('priority=', f'n_packets={packets},priority=')
                                                   for rule in flow_rules('A')[switch]) for switch in SWITCHES}}
                      for packets in (0, 5)]
        for i, snapshot in enumerate(samples):
            snapshot['root']['ports']['spine1-eth1']['qdisc_drops'] = i * 3
        (directory / 'run-x/tv3-capture.json').write_text(json.dumps(
            {'before': conditions[0], 'after': conditions[1], 'samples': samples, 'error': None}))
        columns = ['run_id', 'flow_id', 'is_warmup', 'status', 'send_mono_ns', 'recv_mono_ns', 'req_bytes_sent',
                   'resp_bytes_received', 'app_response_ms', 'server_proc_ms', 'server_service_ms',
                   'network_residual_est_ms', 'residual_valid', 'send_lag_ms', 'seq', 'req_id', 'profile', 'config_id',
                   'client_host', 'server_host', 'scheduled_send_mono_ns']
        with (directory / 'requests.csv').open('w', newline='') as stream:
            writer = csv.DictWriter(stream, columns)
            writer.writeheader()
            # Two clients, 60 requests over the five seconds; two of three fail under overload.
            for seq in range(60):
                state = 'OK' if seq % 3 == 0 or status == 'OK' else 'TIMEOUT'
                sent = seq * second // 12
                row = dict.fromkeys(columns, '')
                row.update(run_id='r', flow_id=seq % 2, is_warmup=0, status=state, send_mono_ns=sent, scheduled_send_mono_ns=sent,
                           client_host=f'c{seq % 2 + 1}', server_host='a1', seq=seq // 2, req_id=seq)
                if state == 'OK':
                    row.update(recv_mono_ns=sent + second // 10, app_response_ms=100, server_proc_ms=5, server_service_ms=5,
                               network_residual_est_ms=95, residual_valid=1, req_bytes_sent=1024, resp_bytes_received=65536)
                writer.writerow(row)
        (directory / 'run-x/a1').mkdir()
        (directory / 'run-x/a1/server-events.jsonl').write_text(''.join(
            json.dumps({'event': 'request', 'req_id': seq, 'server_recv_mono_ns': seq * second // 12 + 1, 'server_send_mono_ns': seq * second // 12 + 5_000_000}) + '\n'
            for seq in range(60)))
        (directory / 'summary.json').write_text('{}')
        (directory / 'workload-config.json').write_text(json.dumps({'workload': {
            'concurrency': 8, 'rate_rps_per_flow': 10.0, 'req_size_bytes': 1024, 'resp_size_bytes': 65536, 'service_delay_ms': 5.0}}))
        summary = dict(run_id='r', workload_config_hash='w', profile='A', network_session_id='s', network_config_hash='h',
                       status=status, load_sustained=sustained,
                       flows=[{'client_host': 'c1'}, {'client_host': 'c2'}],
                       windows={'measurement_window_complete': True, 'expected_window_s': 5,
                                'measurement_start_mono_ns': 0, 'measurement_end_mono_ns': 5 * second})
        covered = publish(provider, directory, summary, None)
        return covered, {name: json.loads((provider / 'r' / f'{name}.json').read_text())
                         for name in ('metrics', 'alerts', 'recommendations')}

    def test_failed_overload_still_publishes_alerts_and_advice(self):
        covered, data = self.publish('FAILED', False)
        self.assertTrue(covered)
        self.assertEqual({a['link_name'] for a in data['alerts']['data']}, {'leaf1-spine1', 'spine1-leaf2'})
        found = {a['link_name']: a for a in data['alerts']['data']}
        self.assertEqual({a['assessment'] for a in found.values()}, {'suspected_bottleneck'})
        self.assertEqual(found['leaf1-spine1']['dropped_pkts'], 15)  # queued by the far end, spine1-eth1
        self.assertEqual(found['spine1-leaf2']['dropped_pkts'], 0)
        signals = {s['name']: s['state'] for s in found['leaf1-spine1']['signals']}
        self.assertEqual(signals, {'transfer_time_p50': 'met', 'goodput': 'met'})
        totals = found['leaf1-spine1']['run_totals']
        self.assertEqual((totals['scope'], totals['failed_samples']), ('whole measurement window', 40))
        self.assertEqual(found['leaf1-spine1']['raw_reference']['counters'], 'r/kernel-counters.json')
        self.assertEqual(found['leaf1-spine1']['raw_reference']['server_logs'], ['r/server-events-a1.jsonl'])
        self.assertIn('r/server-events-a1.jsonl', [item['relative_path'] for item in data['alerts']['raw_source']])
        advice = data['recommendations']['data']
        self.assertEqual([item['suggested_profile'] for item in advice], ['B'])
        self.assertIs(advice[0]['load_sustained'], False)
        self.assertIn('không dùng làm cặp so sánh', advice[0]['reason'])
        self.assertIs(data['metrics']['validity']['all_requests_ok'], False)
        self.assertEqual(data['metrics']['data']['application']['failed_samples'], 40)

    def test_successful_run_advice_is_unchanged(self):
        _, data = self.publish('OK', True)
        advice = data['recommendations']['data']
        self.assertNotIn('load_sustained', advice[0])
        self.assertNotIn('chẩn đoán', advice[0]['reason'])


class CompareTests(unittest.TestCase):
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
        b['result']['flows'][0]['actual_rate_rps'] = 10
        right['method'] = 'nhom18-link-monitor-v1'
        with self.assertRaisesRegex(ValueError, 'matched'):
            compare_measured(a, b, left, right)
        left['method'] = right['method']  # two runs of the earlier rule still form a pair
        self.assertEqual(compare_measured(a, b, left, right)['method'], 'nhom18-link-monitor-v1')
        right['data']['shaping_hash'] = 'different'
        with self.assertRaisesRegex(ValueError, 'HTB'):
            compare_measured(a, b, left, right)
