"""TV2 localhost HTTP API. Run with the unprivileged service account in Ubuntu VM."""
import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
import hmac
import json
import os
from pathlib import Path
import sqlite3
import threading
from typing import Any, Literal
from urllib.parse import urlsplit
import uuid

from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException

from backend.web.common import ServiceError, dumps, validate_job, workload_config
from backend.web.results import artifact_file, workload_metrics, tv3_data
from backend.web.rpc import WorkerClient
from backend.web.service import Coordinator
from backend.web.schemas import Job, RunList, ConfigRecord, ArtifactList, ErrorResponse
from backend.web.store import Catalog
from workload.config import effective_hash, flow_plan, offered_load_mbps


@dataclass(frozen=True)
class Settings:
    database: Path
    worker_socket: Path
    runs: Path
    token: str
    origins: tuple = ('http://127.0.0.1:8080', 'http://localhost:8080')
    hosts: tuple = ('127.0.0.1', 'localhost', '::1')
    provider_root: Path | None = None

    @classmethod
    def environment(cls):
        token_file = Path(os.environ['NHOM18_TOKEN_FILE'])
        if token_file.stat().st_mode & 0o077:
            raise RuntimeError('Token file must be private (0600)')
        token = token_file.read_text().strip()
        if len(token) < 32:
            raise RuntimeError('Generate a local token with at least 32 characters')
        return cls(Path(os.environ.get('NHOM18_DATABASE', '/var/lib/nhom18-api/catalog.sqlite3')),
                   Path(os.environ.get('NHOM18_WORKER_SOCKET', '/run/nhom18-web/worker.sock')),
                   Path(os.environ.get('NHOM18_RUNS', '/var/lib/nhom18-worker/runs')), token,
                   tuple(os.environ.get('NHOM18_ORIGINS', 'http://127.0.0.1:8080,http://localhost:8080').split(',')),
                   provider_root=Path(os.environ['NHOM18_TV3_PROVIDER']) if os.environ.get('NHOM18_TV3_PROVIDER') else None)


class StrictBody(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class RunRequest(StrictBody):
    config_record_id: str
    profile: Literal['A', 'B']
    expected_session_id: str
    expected_network_config_hash: str


class StartRequest(StrictBody):
    profile: Literal['A', 'B']
    actor: str


class NetworkRequest(StrictBody):
    expected_session_id: str
    expected_network_config_hash: str
    actor: str


class StopRequest(NetworkRequest):
    expected_network_config_hash: str | None


class DecisionRequest(NetworkRequest):
    profile: Literal['A', 'B']
    decision: Literal['apply', 'ignore']
    confirmed: bool


class RecoveryRequest(StrictBody):
    actor: str
    confirmed: bool


class CompareRequest(StrictBody):
    run_a_id: str
    run_b_id: str


def create_app(settings=None, worker=None):
    settings = settings or Settings.environment()
    catalog = Catalog(settings.database)
    worker = worker or WorkerClient(settings.worker_socket)
    coordinator = Coordinator(catalog, worker)

    @asynccontextmanager
    async def lifespan(app):
        thread = threading.Thread(target=coordinator.loop, daemon=True)
        thread.start()
        yield
        coordinator.stop.set()
        await asyncio.to_thread(thread.join, 6)

    app = FastAPI(title='Nhom18 TV2 Web Backend', version='1.0.0', lifespan=lifespan,
                  docs_url=None, redoc_url=None,
                  responses={code: {'model': ErrorResponse, 'description': description} for code, description in {401: 'Bearer token required', 403: 'Host or origin forbidden', 404: 'Resource not found', 409: 'State or idempotency conflict', 422: 'Request validation failed', 503: 'Local service or dependency unavailable'}.items()})
    app.state.catalog, app.state.coordinator = catalog, coordinator

    def failure(request, code, message, status, details=None):
        return JSONResponse({'error': {'code': code, 'message': message,
                             'request_id': getattr(request.state, 'request_id', None), 'details': details}}, status_code=status)

    async def guarded(request, call_next, origin):
        try:
            host = urlsplit('//' + request.headers.get('host', '')).hostname
        except ValueError:  # malformed, e.g. an unclosed IPv6 bracket
            host = None
        if host not in settings.hosts:
            return failure(request, 'forbidden_host', 'Use the configured localhost SSH tunnel', 403)
        if origin and origin not in settings.origins:
            return failure(request, 'forbidden_origin', 'Origin is not allowed', 403)
        if request.method == 'OPTIONS':
            return Response(status_code=204)
        if request.url.path != '/api/v1/health/live':
            auth = request.headers.get('authorization', '')
            # Bytes: compare_digest raises on a non-ASCII str supplied by the client.
            if not hmac.compare_digest(auth.encode('utf-8', 'surrogateescape'), ('Bearer ' + settings.token).encode()):
                return failure(request, 'unauthorized', 'Bearer token required', 401)
        length = request.headers.get('content-length')
        if request.method == 'POST' and (length is None or request.headers.get('transfer-encoding')):
            return failure(request, 'length_required', 'POST requests require Content-Length and no Transfer-Encoding', 411)
        if length and (not (length.isascii() and length.isdigit()) or len(length) > 9 or int(length) > 262144):
            return failure(request, 'request_too_large', 'Request exceeds 256 KiB', 413)
        try:
            return await call_next(request)
        except ServiceError as error:
            return failure(request, error.code, str(error), error.status, error.details)
        except UnicodeEncodeError:
            return failure(request, 'invalid_request', 'Text must be valid Unicode', 422)
        except (sqlite3.Error, OSError):
            return failure(request, 'storage_unavailable', 'Local storage is unavailable; retry using the same idempotency key', 503)

    @app.middleware('http')
    async def access(request, call_next):
        request.state.request_id = uuid.uuid4().hex
        origin = request.headers.get('origin')
        # Rejections (401/411/413...) carry the same headers as successes, so a browser on an
        # allowed origin can read the error body and request_id instead of seeing a CORS failure.
        response = await guarded(request, call_next, origin)
        response.headers['X-Request-ID'] = request.state.request_id
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        if origin and origin in settings.origins:
            response.headers.update({'Access-Control-Allow-Origin': origin, 'Vary': 'Origin',
                                     'Access-Control-Allow-Methods': 'GET,POST,OPTIONS',
                                     'Access-Control-Allow-Headers': 'Authorization,Content-Type,Idempotency-Key,Last-Event-ID',
                                     'Access-Control-Expose-Headers': 'X-Request-ID'})
        return response

    @app.exception_handler(ServiceError)
    async def service_error(request, error):
        return failure(request, error.code, str(error), error.status, error.details)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        return failure(request, 'invalid_request', 'Request validation failed', 422,
                       [{'loc': list(e['loc']), 'message': e['msg']} for e in error.errors()])

    @app.exception_handler(HTTPException)
    async def http_error(request, error):
        return failure(request, 'not_found' if error.status_code == 404 else 'http_error', str(error.detail), error.status_code)

    def run(ident):
        job = catalog.job(ident)
        if job['kind'] != 'run':
            raise ServiceError('not_found', 'Run not found', 404)
        return job

    def enqueue(kind, payload, key):
        if not key or not 1 <= len(key) <= 128 or not key.isascii() or not key.isprintable():
            raise ServiceError('idempotency_required', 'Idempotency-Key header (1..128 printable ASCII characters) is required', 422)
        payload = validate_job(kind, payload)
        prior = catalog.replay(kind, payload, key)
        if prior:
            return JSONResponse(dict(prior, replayed=True, events_url='/api/v1/events?run_id=' + prior['job_id']), status_code=200)
        # Retry delivery is the background outbox's responsibility after this health preflight.
        worker.call('ping')
        job, created = catalog.enqueue(kind, payload, key)
        return JSONResponse(dict(job, replayed=not created,
                                events_url='/api/v1/events?run_id=' + job['job_id']), status_code=202 if created else 200)

    @app.get('/api/v1/health/live')
    def live():
        return {'status': 'alive', 'schema_version': 1}

    @app.get('/api/v1/health/ready')
    def ready():
        info = worker.call('ping')
        if coordinator.last_error:
            raise ServiceError('reconciliation_unavailable', 'Worker/catalog reconciliation needs attention', 503, coordinator.last_error)
        return {'status': 'ready', 'worker': info, 'event_cursor': catalog.snapshot_cursor()}

    @app.get('/api/v1/network/status')
    def network_status():
        return worker.call('status')

    @app.get('/api/v1/topology')
    def topology():
        status = worker.call('status')
        return {'schema_version': 1, 'data_source': 'networkctl_status', 'data_status': 'ready' if status.get('available') else 'unavailable',
                'network': status, 'capacity_source': 'configured_tc_htb_model', 'capacity_runtime_verified': False}

    @app.post('/api/v1/configs/validate')
    def validate_config(cfg: dict[str, Any]):
        cfg = workload_config(cfg)
        return {'valid': True, 'workload_config_hash': effective_hash(cfg), 'hash_schema_version': 2,
                'flows': flow_plan(cfg), 'offered_load_app_mbps': offered_load_mbps(cfg),
                'seed_behavior': 'recorded_provenance_constant_deterministic_workload_no_rng'}

    @app.post('/api/v1/configs', status_code=201, response_model=ConfigRecord)
    def save_config(cfg: dict[str, Any]):
        return catalog.add_config(workload_config(cfg))

    @app.get('/api/v1/configs')
    def list_configs():
        return {'configs': catalog.configs()}

    @app.get('/api/v1/configs/{config_record_id}', response_model=ConfigRecord)
    def get_config(config_record_id: str):
        return catalog.config(config_record_id)

    @app.post('/api/v1/runs', responses={202: {'model': Job}, 200: {'model': Job}})
    def start_run(body: RunRequest, idempotency_key: str | None = Header(default=None)):
        payload = body.model_dump()
        payload['config'] = catalog.config(body.config_record_id)['config']
        return enqueue('run', payload, idempotency_key)

    @app.get('/api/v1/runs', response_model=RunList)
    def list_runs():
        jobs, cursor = catalog.snapshot(kind='run')
        return {'runs': jobs, 'event_cursor': cursor}

    @app.get('/api/v1/runs/{run_id}', response_model=Job)
    def get_run(run_id: str):
        jobs, cursor = catalog.snapshot(kind='run', job_id=run_id)
        if not jobs:
            raise ServiceError('not_found', 'Run not found', 404)
        return dict(jobs[0], event_cursor=cursor)

    @app.post('/api/v1/runs/{run_id}/cancel', status_code=202, response_model=Job)
    def cancel_run(run_id: str):
        run(run_id)
        return catalog.request_cancel(run_id)

    @app.get('/api/v1/runs/{run_id}/artifacts', response_model=ArtifactList)
    def list_artifacts(run_id: str):
        return {'run_id': run_id, 'artifacts': run(run_id)['artifacts']}

    @app.get('/api/v1/artifacts/{artifact_id}')
    def download_artifact(artifact_id: str):
        for job in catalog.jobs('run'):
            artifact = next((a for a in job['artifacts'] if a['artifact_id'] == artifact_id), None)
            if artifact:
                _, raw = artifact_file(settings.runs, artifact)
                # Return the verified bytes, preventing a check/open race on the filesystem.
                return Response(raw, media_type=artifact['media_type'], headers={
                    'Content-Disposition': 'attachment; filename="' + Path(artifact['name']).name + '"',
                    'X-Artifact-SHA256': artifact['sha256']})
        raise ServiceError('not_found', 'Artifact not found', 404)

    @app.get('/api/v1/runs/{run_id}/metrics')
    def metrics(run_id: str):
        return workload_metrics(settings.runs, run(run_id))

    @app.get('/api/v1/runs/{run_id}/telemetry')
    def telemetry(run_id: str):
        return tv3_data(settings.provider_root, run(run_id), 'metrics')

    @app.get('/api/v1/runs/{run_id}/alerts')
    def alerts(run_id: str):
        return tv3_data(settings.provider_root, run(run_id), 'alerts')

    @app.get('/api/v1/runs/{run_id}/recommendations')
    def recommendations(run_id: str):
        return tv3_data(settings.provider_root, run(run_id), 'recommendations')

    @app.post('/api/v1/compare')
    def compare(body: CompareRequest):
        a, b = run(body.run_a_id), run(body.run_b_id)
        # This endpoint consumes TV3 output. It never invents an analysis when TV3 is absent.
        from backend.web.results import comparison
        return comparison(settings.provider_root, a, b)

    @app.post('/api/v1/network/start', responses={202: {'model': Job}, 200: {'model': Job}})
    def start_network(body: StartRequest, idempotency_key: str | None = Header(default=None)):
        return enqueue('start', body.model_dump(), idempotency_key)

    @app.post('/api/v1/network/stop', responses={202: {'model': Job}, 200: {'model': Job}})
    def stop_network(body: StopRequest, idempotency_key: str | None = Header(default=None)):
        return enqueue('stop', body.model_dump(), idempotency_key)

    @app.post('/api/v1/network/verify', responses={202: {'model': Job}, 200: {'model': Job}})
    def verify_network(body: NetworkRequest, idempotency_key: str | None = Header(default=None)):
        return enqueue('verify', body.model_dump(), idempotency_key)

    @app.post('/api/v1/network/decisions', responses={202: {'model': Job}, 200: {'model': Job}})
    def decision(body: DecisionRequest, idempotency_key: str | None = Header(default=None)):
        return enqueue('decision', body.model_dump(), idempotency_key)

    @app.get('/api/v1/operations')
    def list_operations():
        return {'operations': [j for j in catalog.jobs() if j['kind'] != 'run']}

    @app.get('/api/v1/operations/{operation_id}', response_model=Job)
    def operation(operation_id: str):
        job = catalog.job(operation_id)
        if job['kind'] == 'run':
            raise ServiceError('not_found', 'Operation not found', 404)
        return job

    @app.post('/api/v1/jobs/{job_id}/recovery-acknowledgement')
    def acknowledge(job_id: str, body: RecoveryRequest):
        catalog.job(job_id)
        return worker.call('resolve', job_id=job_id, **body.model_dump())

    @app.get('/api/v1/events')
    async def events(request: Request, cursor: int = 0, run_id: str | None = None,
                     last_event_id: str | None = Header(default=None)):
        if last_event_id is not None:
            try:
                cursor = int(last_event_id)
            except ValueError as error:
                raise ServiceError('invalid_cursor', 'Last-Event-ID must be an integer', 422) from error
        if cursor < 0 or cursor > catalog.snapshot_cursor():
            raise ServiceError('invalid_cursor', 'Cursor is outside the event log', 422)
        if run_id:
            catalog.job(run_id)

        async def stream():
            after = cursor
            while not await request.is_disconnected():
                batch = await asyncio.to_thread(catalog.events, after, run_id)
                for event in batch:
                    after = event['sequence']
                    yield f'id: {after}\nevent: {event["type"]}\ndata: {dumps(event)}\n\n'
                if not batch:
                    yield ': heartbeat\n\n'
                    await asyncio.sleep(.5)
        return StreamingResponse(stream(), media_type='text/event-stream',
                                 headers={'X-Accel-Buffering': 'no', 'Cache-Control': 'no-cache, no-transform'})

    from fastapi.openapi.utils import get_openapi

    def openapi():
        if not app.openapi_schema:
            schema = get_openapi(title=app.title, version=app.version, routes=app.routes,
                                 description='Local Ubuntu VM service. Use Bearer token and Idempotency-Key for side effects. SSE uses authenticated fetch streaming.')
            schema.setdefault('components', {}).setdefault('securitySchemes', {})['LocalBearer'] = {'type': 'http', 'scheme': 'bearer'}
            schema['security'] = [{'LocalBearer': []}]
            for path, methods in schema['paths'].items():
                if path == '/api/v1/health/live':
                    methods['get']['security'] = []
            app.openapi_schema = schema
        return app.openapi_schema
    app.openapi = openapi
    return app
