"""Save, load and delete parsed resumes and job descriptions.
File-based for now; a database comes in Phase 9."""
import json
import re
import uuid
from pathlib import Path

from app.config import get_settings
from app.schemas.ats import ATSReport
from app.schemas.gap import Roadmap
from app.schemas.interview import QuestionSet
from app.schemas.jd import ParsedJD
from app.schemas.mock import MockSession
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
# ---------- ATS reports ----------
ATS_PREFIX = "ats_"


def save_report(report: ATSReport) -> None:
    path = _path(report.report_id, ATS_PREFIX)
    path.write_text(report.model_dump_json(indent=2), encoding="utf-8")


def load_report(report_id: str) -> ATSReport | None:
    path = _path(report_id, ATS_PREFIX)
    if not path.exists():
        return None
    return ATSReport.model_validate_json(path.read_text(encoding="utf-8"))


def delete_report(report_id: str) -> bool:
    path = _path(report_id, ATS_PREFIX)
    if path.exists():
        path.unlink()
        return True
    return False


def _delete_for_resume(prefix: str, resume_id: str) -> int:
    """Delete every derived file (prefix_*.json) that belongs to this resume."""
    removed = 0
    for path in Path(get_settings().upload_dir).glob(f"{prefix}*.json"):
        try:
            if json.loads(path.read_text(encoding="utf-8")).get("resume_id") == resume_id:
                path.unlink()
                removed += 1
        except (OSError, ValueError):
            continue
    return removed


def delete_reports_for_resume(resume_id: str) -> int:
    """Privacy: a report quotes resume lines, so it must go when the resume goes."""
    return _delete_for_resume(ATS_PREFIX, resume_id)


# ---------- roadmaps ----------
ROAD_PREFIX = "road_"


def save_roadmap(roadmap: Roadmap) -> None:
    path = _path(roadmap.roadmap_id, ROAD_PREFIX)
    path.write_text(roadmap.model_dump_json(indent=2), encoding="utf-8")


def load_roadmap(roadmap_id: str) -> Roadmap | None:
    path = _path(roadmap_id, ROAD_PREFIX)
    if not path.exists():
        return None
    return Roadmap.model_validate_json(path.read_text(encoding="utf-8"))


def delete_roadmap(roadmap_id: str) -> bool:
    path = _path(roadmap_id, ROAD_PREFIX)
    if path.exists():
        path.unlink()
        return True
    return False


def delete_roadmaps_for_resume(resume_id: str) -> int:
    return _delete_for_resume(ROAD_PREFIX, resume_id)

# ---------- interview question sets ----------
QS_PREFIX = "qs_"


def save_questions(question_set: QuestionSet) -> None:
    path = _path(question_set.set_id, QS_PREFIX)
    path.write_text(question_set.model_dump_json(indent=2), encoding="utf-8")


def load_questions(set_id: str) -> QuestionSet | None:
    path = _path(set_id, QS_PREFIX)
    if not path.exists():
        return None
    return QuestionSet.model_validate_json(path.read_text(encoding="utf-8"))


def delete_questions(set_id: str) -> bool:
    path = _path(set_id, QS_PREFIX)
    if path.exists():
        path.unlink()
        return True
    return False


def delete_questions_for_resume(resume_id: str) -> int:
    return _delete_for_resume(QS_PREFIX, resume_id)

# ---------- mock interview sessions ----------
MOCK_PREFIX = "mi_"


def save_mock(session: MockSession) -> None:
    path = _path(session.session_id, MOCK_PREFIX)
    path.write_text(session.model_dump_json(indent=2), encoding="utf-8")


def load_mock(session_id: str) -> MockSession | None:
    path = _path(session_id, MOCK_PREFIX)
    if not path.exists():
        return None
    return MockSession.model_validate_json(path.read_text(encoding="utf-8"))


def delete_mock(session_id: str) -> bool:
    path = _path(session_id, MOCK_PREFIX)
    if path.exists():
        path.unlink()
        return True
    return False


def delete_mock_for_resume(resume_id: str) -> int:
    return _delete_for_resume(MOCK_PREFIX, resume_id)
