from tests.helpers import SAMPLE_RESUME_TEXT, make_docx_bytes
from tests.jd_samples import SAMPLE_JD

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _setup(client):
    files = {"file": ("cv.docx", make_docx_bytes(SAMPLE_RESUME_TEXT), DOCX_MIME)}
    resume_id = client.post("/resumes/parse", files=files).json()["resume_id"]
    jd_id = client.post("/jds/parse", json={"text": SAMPLE_JD}).json()["jd_id"]
    return resume_id, jd_id


def _score(client, resume_id, jd_id):
    payload = {"resume_id": resume_id, "jd_id": jd_id, "use_semantic": False}
    return client.post("/ats/score", json=payload)


def test_score_then_read_then_delete(client, tmp_path):
    resume_id, jd_id = _setup(client)
    response = _score(client, resume_id, jd_id)
    assert response.status_code == 201
    body = response.json()
    assert 0 <= body["total_score"] <= 100
    assert len(body["components"]) == 6
    assert "estimate" in body["disclaimer"].lower()

    report_id = body["report_id"]
    assert client.get(f"/ats/{report_id}").status_code == 200
    assert client.delete(f"/ats/{report_id}").json() == {"deleted": True}
    assert client.get(f"/ats/{report_id}").status_code == 404
    assert list(tmp_path.glob("ats_*.json")) == []


def test_deleting_resume_also_deletes_its_reports(client, tmp_path):
    resume_id, jd_id = _setup(client)
    report_id = _score(client, resume_id, jd_id).json()["report_id"]
    assert client.delete(f"/resumes/{resume_id}").status_code == 200
    assert client.get(f"/ats/{report_id}").status_code == 404
    assert list(tmp_path.glob("ats_*.json")) == []


def test_unknown_resume_or_jd_is_404(client):
    _, jd_id = _setup(client)
    assert _score(client, "0" * 32, jd_id).status_code == 404
    resume_id, _ = _setup(client)
    assert _score(client, resume_id, "0" * 32).status_code == 404


def test_invalid_ids_are_rejected(client):
    assert _score(client, "bad", "worse").status_code == 422
    assert client.get("/ats/not-a-valid-id").status_code == 422