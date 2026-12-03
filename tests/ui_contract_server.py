"""Manual browser fixture: real HTTP/catalog/SSE, in-memory worker, NO VM execution.

Run from the repository root with the web-backend venv:
  python tests/ui_contract_server.py
Serve the repository on 127.0.0.1:8081; use API port 18082 and TOKEN below.
The catalog is temporary. Config ID ``ui_recovery`` triggers the recovery screen.
Never use this server as network evidence or install it as a VM service.
"""
import copy
import json
from pathlib import Path
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.web.api import Settings, create_app
from backend.web.common import utc
from topology.model import LINKS, config_hash

TOKEN = 'ui-contract-fixture-only-not-a-vm-credential'


class BrowserWorker:
    """Deterministic contract fixture, without subprocesses or network control."""
    def __init__(self):
        self.catalog = None
        self.jobs, self.events, self.started = {}, [], {}
        self.lock = threading.RLock()
        self.network = dict(available=True, session_id='0' * 16, profile='A',
                            config_hash=config_hash('A'), links=LINKS, active_commands=0)

    def publish(self, job, state):
        job.update(state=state, updated_utc=utc())
        self.events.append(dict(seq=len(self.events) + 1, type=state, job=copy.deepcopy(job)))

    def call(self, action, **kw):
        with self.lock:
            if action == 'ping':
                return {'worker_id': 'ui-contract-fixture'}
            if action == 'status':
                return copy.deepcopy(self.network)
            if action == 'events':
                for ident, job in self.jobs.items():
                    if (job['kind'] == 'run' and job['state'] == 'running'
                            and job['payload']['config']['config_id'] == 'ui_recovery'
                            and time.monotonic() - self.started[ident] > 1):
                        job['error'] = dict(code='fixture_recovery', message='UI contract fixture only')
                        self.publish(job, 'recovery_required')
                return dict(worker_id='ui-contract-fixture', events=copy.deepcopy(
                    [e for e in self.events if e['seq'] > kw['after']]))
            if action == 'submit':
                ident = kw['job_id']
                if ident in self.jobs:
                    return copy.deepcopy(self.jobs[ident])
                job = self.catalog.job(ident)
                self.jobs[ident] = job
                self.started[ident] = time.monotonic()
                if job['kind'] == 'run':
                    self.publish(job, 'running')
                else:
                    before = copy.deepcopy(self.network)
                    if job['kind'] == 'start' or (job['kind'] == 'decision'
                            and job['payload']['decision'] == 'apply'):
                        profile = job['payload']['profile']
                        self.network.update(available=True, profile=profile, config_hash=config_hash(profile))
                    if job['kind'] == 'stop':
                        self.network['available'] = False
                    job['result'] = dict(before=before, after=copy.deepcopy(self.network),
                                         data_source='simulated')
                    self.publish(job, 'succeeded')
                return copy.deepcopy(job)
            if action == 'cancel':
                job = self.jobs[kw['job_id']]
                job['cleanup'] = {'verified': True, 'data_source': 'simulated'}
                self.publish(job, 'cancelled')
                return copy.deepcopy(job)
            if action == 'resolve':
                job = self.jobs[kw['job_id']]
                job['error'] = dict(code='recovery_acknowledged', message='UI fixture acknowledgement')
                self.publish(job, 'failed')
                return copy.deepcopy(job)
            raise ValueError('Unsupported fixture action: ' + action)


if __name__ == '__main__':
    import uvicorn
    with tempfile.TemporaryDirectory(prefix='n18-ui-contract-') as folder:
        path = Path(folder)
        worker = BrowserWorker()
        app = create_app(Settings(path / 'catalog.sqlite', path / 'unused.sock', path, TOKEN,
                                  origins=('http://127.0.0.1:8081',)), worker)
        worker.catalog = app.state.catalog
        cfg = json.loads((ROOT / 'workload/configs/smoke-c1-a1.json').read_text())
        cfg['config_id'] = 'ui_contract'
        worker.catalog.add_config(cfg)
        print('UI CONTRACT FIXTURE ONLY — API 18082; frontend origin 8081', flush=True)
        uvicorn.run(app, host='127.0.0.1', port=18082, log_level='warning', access_log=False)
