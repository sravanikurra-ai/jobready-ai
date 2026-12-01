"""Save, load and delete parsed resumes. File-based for now; a database comes in Phase 9."""

import re
import uuid
from pathlib import Path

from app.config import get_settings
from app.schemas.resume import ParsedResume

_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def new_resume_id() -> str:
    return uuid.uuid4().hex


def _path(resume_id: str) -> Path:
    # Strict ID check prevents path traversal like "../../secret"
    if not _ID_RE.fullmatch(resume_id):
        raise ValueError("Invalid resume id")
    folder = Path(get_settings().upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{resume_id}.json"


def save_parsed(parsed: ParsedResume) -> None:
    _path(parsed.resume_id).write_text(parsed.model_dump_json(indent=2), encoding="utf-8")


def load_parsed(resume_id: str) -> ParsedResume | None:
    path = _path(resume_id)
    if not path.exists():
        return None
    return ParsedResume.model_validate_json(path.read_text(encoding="utf-8"))


def delete_parsed(resume_id: str) -> bool:
    path = _path(resume_id)
    if path.exists():
        path.unlink()
        return True
    return False