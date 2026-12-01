"""Save, load and delete parsed resumes and job descriptions.
File-based for now; a database comes in Phase 9."""

import re
import uuid
from pathlib import Path

from app.config import get_settings
from app.schemas.jd import ParsedJD
from app.schemas.resume import ParsedResume

_ID_RE = re.compile(r"^[0-9a-f]{32}$")
JD_PREFIX = "jd_"


def new_resume_id() -> str:
    return uuid.uuid4().hex


def new_jd_id() -> str:
    return uuid.uuid4().hex


def _path(item_id: str, prefix: str = "") -> Path:
    # Strict ID check prevents path traversal like "../../secret"
    if not _ID_RE.fullmatch(item_id):
        raise ValueError("Invalid id")
    folder = Path(get_settings().upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{prefix}{item_id}.json"


# ---------- resumes ----------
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


# ---------- job descriptions ----------
def save_jd(parsed: ParsedJD) -> None:
    path = _path(parsed.jd_id, JD_PREFIX)
    path.write_text(parsed.model_dump_json(indent=2), encoding="utf-8")


def load_jd(jd_id: str) -> ParsedJD | None:
    path = _path(jd_id, JD_PREFIX)
    if not path.exists():
        return None
    return ParsedJD.model_validate_json(path.read_text(encoding="utf-8"))


def delete_jd(jd_id: str) -> bool:
    path = _path(jd_id, JD_PREFIX)
    if path.exists():
        path.unlink()
        return True
    return False