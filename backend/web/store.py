"""API-owned SQLite catalog. Connections are local to each transaction/thread."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import uuid

from backend.web.common import ACTIVE, ServiceError, digest, dumps, utc
from workload.config import effective_hash


class Catalog:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version not in (0, 1):
                raise RuntimeError(f'Unsupported catalog schema {version}; backup and migrate explicitly')
            db.execute('CREATE TABLE IF NOT EXISTS configs (id TEXT PRIMARY KEY, config_id TEXT, version INTEGER, hash TEXT, body TEXT, created TEXT, UNIQUE(config_id,version))')
            db.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, kind TEXT, idem TEXT UNIQUE, digest TEXT, payload TEXT, state TEXT, body TEXT, created TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, source_seq INTEGER, job_id TEXT, body TEXT, UNIQUE(source,source_seq))')
            db.execute('CREATE TABLE IF NOT EXISTS cursors (source TEXT PRIMARY KEY, seq INTEGER)')
            db.execute('PRAGMA user_version=1')

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=2, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE')
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def event(db, job_id, typ, data, source=None, source_seq=None):
        body = dict(schema_version=1, timestamp_utc=utc(), job_id=job_id, type=typ,
                    data_source='worker' if source else 'api', data=data)
        db.execute('INSERT INTO events(source,source_seq,job_id,body) VALUES (?,?,?,?)',
                   (source, source_seq, job_id, dumps(body)))

    def add_config(self, cfg):
        with self.transaction() as db:
            version = db.execute('SELECT COALESCE(MAX(version),0)+1 FROM configs WHERE config_id=?', (cfg['config_id'],)).fetchone()[0]
            ident = uuid.uuid4().hex
            result = dict(config_record_id=ident, config_id=cfg['config_id'], version=version,
                          workload_config_hash=effective_hash(cfg), hash_schema_version=2,
                          canonical_sha256=digest(cfg), config=cfg, created_utc=utc())
            db.execute('INSERT INTO configs VALUES (?,?,?,?,?,?)', (ident, cfg['config_id'], version,
                       result['workload_config_hash'], dumps(result), result['created_utc']))
        return result

    def configs(self):
        with self.transaction() as db:
            return [json.loads(r[0]) for r in db.execute('SELECT body FROM configs ORDER BY created DESC')]

    def config(self, ident):
        with self.transaction() as db:
            row = db.execute('SELECT body FROM configs WHERE id=?', (ident,)).fetchone()
        if not row:
            raise ServiceError('not_found', 'Config record not found', 404)
        return json.loads(row[0])

    def replay(self, kind, payload, key):
        with self.transaction() as db:
            old = db.execute('SELECT digest,body FROM jobs WHERE idem=?', (key,)).fetchone()
        if old:
            if old['digest'] != digest({'kind': kind, 'payload': payload}):
                raise ServiceError('idempotency_conflict', 'Key already used for a different payload')
            return json.loads(old['body'])
        return None

    def enqueue(self, kind, payload, key):
        fingerprint = digest({'kind': kind, 'payload': payload})
        with self.transaction() as db:
            old = db.execute('SELECT digest,body FROM jobs WHERE idem=?', (key,)).fetchone()
            if old:
                if old['digest'] != fingerprint:
                    raise ServiceError('idempotency_conflict', 'Key already used for a different payload')
                return json.loads(old['body']), False
            busy = db.execute('SELECT id FROM jobs WHERE state IN (%s)' % ','.join('?' * len(ACTIVE)), tuple(ACTIVE)).fetchone()
            if busy:
                raise ServiceError('busy', 'An operation is active or needs recovery', details={'job_id': busy[0]})
            ident = uuid.uuid4().hex
            job = dict(job_id=ident, run_id=ident if kind == 'run' else None,
                       operation_id=ident if kind != 'run' else None, kind=kind, state='queued',
                       payload=payload, digest=fingerprint, created_utc=utc(), updated_utc=utc(),
                       result=None, error=None, artifacts=[], cleanup=None)
            db.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?)',
                       (ident, kind, key, fingerprint, dumps(payload), 'queued', dumps(job), job['created_utc']))
            self.event(db, ident, 'queued', {'state': 'queued', 'kind': kind})
        return job, True

    def job(self, ident):
        with self.transaction() as db:
            row = db.execute('SELECT body FROM jobs WHERE id=?', (ident,)).fetchone()
        if not row:
            raise ServiceError('not_found', 'Job not found', 404)
        return json.loads(row[0])

    def jobs(self, kind=None):
        with self.transaction() as db:
            rows = db.execute('SELECT body FROM jobs ORDER BY created DESC').fetchall()
        jobs = [json.loads(r[0]) for r in rows]
        return [j for j in jobs if kind is None or j['kind'] == kind]

    def request_cancel(self, ident):
        with self.transaction() as db:
            row = db.execute('SELECT body FROM jobs WHERE id=?', (ident,)).fetchone()
            if not row:
                raise ServiceError('not_found', 'Run not found', 404)
            job = json.loads(row[0])
            if job['kind'] != 'run':
                raise ServiceError('invalid_state', 'Only workload runs can be cancelled')
            if job['state'] not in ACTIVE:
                return job
            if not job.get('cancel_requested'):
                job['cancel_requested'] = True
                job['updated_utc'] = utc()
                db.execute('UPDATE jobs SET body=? WHERE id=?', (dumps(job), ident))
                self.event(db, ident, 'cancel_requested', {'persisted': True})
        return job

    def import_events(self, source, events):
        with self.transaction() as db:
            for event in events:
                if db.execute('SELECT 1 FROM events WHERE source=? AND source_seq=?', (source, event['seq'])).fetchone():
                    continue
                job = event['job']
                row = db.execute('SELECT body,digest FROM jobs WHERE id=?', (job['job_id'],)).fetchone()
                if not row or row['digest'] != job['digest']:
                    raise ServiceError('worker_conflict', 'Worker event does not match catalog identity', 503)
                prior = json.loads(row['body'])
                if prior.get('cancel_requested'):
                    job = dict(job, cancel_requested=True)
                db.execute('UPDATE jobs SET state=?,body=? WHERE id=?', (job['state'], dumps(job), job['job_id']))
                self.event(db, job['job_id'], event['type'], job, source, event['seq'])
                db.execute('INSERT INTO cursors VALUES (?,?) ON CONFLICT(source) DO UPDATE SET seq=excluded.seq', (source, event['seq']))

    def cursor(self, source):
        with self.transaction() as db:
            row = db.execute('SELECT seq FROM cursors WHERE source=?', (source,)).fetchone()
        return row[0] if row else 0

    def events(self, after=0, job_id=None, limit=100):
        with self.transaction() as db:
            rows = db.execute('SELECT seq,body FROM events WHERE seq>? AND (? IS NULL OR job_id=?) ORDER BY seq LIMIT ?',
                              (after, job_id, job_id, limit)).fetchall()
        return [dict(json.loads(row['body']), sequence=row['seq']) for row in rows]

    def snapshot(self, kind=None, job_id=None):
        with self.transaction() as db:
            rows = db.execute('SELECT body FROM jobs WHERE (? IS NULL OR kind=?) AND (? IS NULL OR id=?) ORDER BY created DESC',
                              (kind, kind, job_id, job_id)).fetchall()
            cursor = db.execute('SELECT COALESCE(MAX(seq),0) FROM events').fetchone()[0]
        return [json.loads(row[0]) for row in rows], cursor

    def snapshot_cursor(self):
        with self.transaction() as db:
            return db.execute('SELECT COALESCE(MAX(seq),0) FROM events').fetchone()[0]
