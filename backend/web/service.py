"""Durable outbox delivery and worker event projection; no execution in the HTTP process."""
import threading
from backend.web.common import ACTIVE, ServiceError


class Coordinator:
    def __init__(self, catalog, worker):
        self.catalog, self.worker = catalog, worker
        self.lock = threading.Lock()
        self.last_error = None
        self.stop = threading.Event()

    def reconcile(self):
        with self.lock:
            info = self.worker.call('ping')
            source = info['worker_id']
            for _ in range(20):
                batch = self.worker.call('events', after=self.catalog.cursor(source))
                if batch['worker_id'] != source:
                    raise ServiceError('worker_changed', 'Worker identity changed during reconciliation', 503)
                if not batch['events']:
                    break
                self.catalog.import_events(source, batch['events'])
            for job in self.catalog.jobs():
                if job['state'] not in ACTIVE:
                    continue
                self.worker.call('submit', job_id=job['job_id'], kind=job['kind'],
                                 payload=job['payload'], digest=job['digest'])
                if job.get('cancel_requested'):
                    self.worker.call('cancel', job_id=job['job_id'])
            self.last_error = None

    def loop(self):
        while not self.stop.is_set():
            try:
                self.reconcile()
            except Exception as error:
                self.last_error = {'code': getattr(error, 'code', 'catalog_unavailable'), 'message': str(error)}
            self.stop.wait(.25)
