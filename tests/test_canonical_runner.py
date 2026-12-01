"""Canonical JSON must execute exactly the semantics validated at admission."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from workload.config import validate, effective_hash, flow_plan
from workload import runner
from workload.client import Flow

ROOT = Path(__file__).resolve().parents[1]


class CanonicalRunnerTests(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((ROOT / 'workload/configs/smoke-c1-a1.json').read_text())
        self.cfg['execution'].update(duration_sec=2, max_requests_per_flow=3)

    def args(self, cfg=None):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / 'config.json'
        path.write_text(json.dumps(cfg or self.cfg))
        return runner.parse_args(['--config', str(path)])

    def test_cap_is_retained_with_duration_and_warmup(self):
        self.cfg['execution']['warmup_sec'] = 1
        args = self.args()
        # Inspect the actual Flow constructed by the runner, without a network side effect.
        with mock.patch.object(runner, 'Flow', wraps=Flow) as factory:
            with mock.patch.object(Flow, 'connect', return_value=False), \
                 mock.patch.object(Flow, 'run'), mock.patch.object(runner.time, 'monotonic_ns', return_value=10**20):
                runner.run_single_flow_30col(runner.build_flow_plan(1)[0], args)
        executed_cfg = factory.call_args.args[0]
        self.assertEqual(executed_cfg['execution']['max_requests_per_flow'], 3)
        flow = Flow(executed_cfg, flow_plan(executed_cfg)[0],
                    type('Args', (), {'run_id': 'test', 'profile': 'A', 'client_name': 'c1'})(), [1])
        self.assertEqual(flow.n_requests(), 3)
        self.assertEqual(executed_cfg['execution']['warmup_sec'], 1)

    def test_smoke_three_flows_and_ordered_subset(self):
        self.cfg['workload']['concurrency'] = 3
        self.cfg['network']['clients'] = [{'name': 'c2', 'ip': '10.18.2.10'}, {'name': 'c1', 'ip': '10.18.1.10'}]
        args = self.args()
        self.assertEqual(args.concurrency, 3)
        self.assertEqual([x['client']['name'] for x in flow_plan(args.canonical_config)], ['c2', 'c1', 'c2'])
        self.assertTrue(all(x['server']['name'] == 'a1' for x in flow_plan(args.canonical_config)))
        with mock.patch('sys.stderr'), self.assertRaises(SystemExit):
            runner.parse_args(['--concurrency', '3'])

    def test_hash_tracks_effective_config_and_seed_not_labels(self):
        baseline = effective_hash(self.cfg)
        changed = copy.deepcopy(self.cfg)
        changed.update(description='new prose', config_id='renamed')
        changed['execution']['warmup_sec'] = 0.0
        self.assertEqual(baseline, effective_hash(changed))
        for section, key, value in [('execution', 'seed', 1), ('execution', 'max_requests_per_flow', 4),
                                    ('workload', 'resp_size_bytes', 8192)]:
            changed = copy.deepcopy(self.cfg)
            changed[section][key] = value
            self.assertNotEqual(baseline, effective_hash(changed))

    def test_budget_agrees_at_boundary(self):
        self.cfg['execution'].update(duration_sec=568, timeout_ms=1000)
        self.assertEqual(validate(self.cfg), [])
        self.args()
        self.cfg['execution']['duration_sec'] = 569
        self.assertTrue(any('exec limit' in p for p in validate(self.cfg)))
        with mock.patch('sys.stderr'), self.assertRaises(SystemExit):
            self.args()

    def test_nonfinite_bool_and_malformed_names_rejected(self):
        for value in (float('nan'), float('inf'), True):
            bad = copy.deepcopy(self.cfg)
            bad['workload']['rate_rps_per_flow'] = value
            self.assertTrue(validate(bad))
        self.cfg['network']['clients'][0]['name'] = []
        self.assertTrue(validate(self.cfg))
