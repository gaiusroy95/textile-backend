"""Background job tracking (file-backed; optional MongoDB later)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from app.config import get_settings


class JobStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


def _jobs_dir() -> Path:
    path = get_settings().storage_path / "jobs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _job_path(job_id: str) -> Path:
    return _jobs_dir() / f"{job_id}.json"


def create_job(job_type: str, session_id: str | None = None, meta: dict | None = None) -> dict:
    job_id = uuid.uuid4().hex[:16]
    record = {
        "job_id": job_id,
        "type": job_type,
        "status": JobStatus.pending.value,
        "session_id": session_id,
        "progress": 0,
        "message": "Queued",
        "result": None,
        "error": None,
        "meta": meta or {},
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    _write(record)
    return record


def get_job(job_id: str) -> dict | None:
    path = _job_path(job_id)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def update_job(job_id: str, **fields: Any) -> dict:
    record = get_job(job_id)
    if record is None:
        raise KeyError(job_id)
    record.update(fields)
    record["updated_at"] = datetime.now(timezone.utc).isoformat()
    _write(record)
    return record


def _write(record: dict) -> None:
    _job_path(record["job_id"]).write_text(
        json.dumps(record, indent=2), encoding="utf-8"
    )
