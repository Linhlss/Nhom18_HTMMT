"""Response contracts exported in OpenAPI for the frontend integration."""
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str | None
    details: Any = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class Artifact(BaseModel):
    artifact_id: str
    run_id: str
    name: str
    relative_path: str
    size_bytes: int
    sha256: str
    media_type: str
    status: Literal['partial', 'complete']
    data_source: Literal['real']


class Job(BaseModel):
    model_config = ConfigDict(extra='allow')
    job_id: str
    run_id: str | None
    operation_id: str | None
    kind: Literal['run', 'start', 'stop', 'verify', 'decision']
    state: Literal['queued', 'preparing', 'running', 'cancelling', 'finalizing', 'succeeded', 'failed', 'cancelled', 'recovery_required']
    payload: dict[str, Any]
    digest: str
    created_utc: str
    updated_utc: str
    result: dict[str, Any] | None
    error: dict[str, Any] | None
    artifacts: list[Artifact]
    cleanup: dict[str, Any] | None
    event_cursor: int | None = None


class RunList(BaseModel):
    runs: list[Job]
    event_cursor: int


class ArtifactList(BaseModel):
    run_id: str
    artifacts: list[Artifact]


class ConfigRecord(BaseModel):
    config_record_id: str
    config_id: str
    version: int
    workload_config_hash: str
    hash_schema_version: Literal[2]
    canonical_sha256: str
    config: dict[str, Any]
    created_utc: str
