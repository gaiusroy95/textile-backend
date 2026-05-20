"""Local temporary file storage for MVP."""

import uuid
from pathlib import Path

from app.config import get_settings


def new_session_id() -> str:
    return uuid.uuid4().hex[:12]


def session_dir(session_id: str) -> Path:
    path = get_settings().storage_path / session_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_bytes(data: bytes, session_id: str, filename: str) -> Path:
    dest = session_dir(session_id) / filename
    dest.write_bytes(data)
    return dest


def public_url(session_id: str, filename: str) -> str:
    return f"/files/{session_id}/{filename}"
