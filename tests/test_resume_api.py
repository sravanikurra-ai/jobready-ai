from app.config import get_settings
from tests.helpers import SAMPLE_RESUME_TEXT, make_docx_bytes, make_pdf_bytes

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _upload(client, name, content, mime):
    return client.post("/resumes/parse", files={"file": (name, content, mime)})


def test_parse_docx(client):
    response = _upload(client, "cv.docx", make_docx_bytes(SAMPLE_RESUME_TEXT), DOCX_MIME)
    assert response.status_code == 201
    body = response.json()
    assert len(body["resume_id"]) == 32
    assert body["contact"]["email"] == "john.doe@example.com"
    assert len(body["experience"]) == 1
    assert len(body["experience"][0]["details"]) == 2  # Word bullets were detected


def test_parse_pdf(client):
    response = _upload(client, "cv.pdf", make_pdf_bytes(SAMPLE_RESUME_TEXT), "application/pdf")
    assert response.status_code == 201
    body = response.json()
    assert body["contact"]["email"] == "john.doe@example.com"
    assert "Python" in body["skills"]
    assert len(body["experience"]) == 1


def test_get_then_delete_flow(client, tmp_path):
    created = _upload(client, "cv.docx", make_docx_bytes(SAMPLE_RESUME_TEXT), DOCX_MIME).json()
    resume_id = created["resume_id"]

    assert client.get(f"/resumes/{resume_id}").status_code == 200
    assert client.delete(f"/resumes/{resume_id}").json() == {"deleted": True}
    assert client.get(f"/resumes/{resume_id}").status_code == 404
    assert client.delete(f"/resumes/{resume_id}").status_code == 404
    assert list(tmp_path.glob("*.json")) == []  # really gone from disk


def test_invalid_id_is_rejected(client):
    assert client.get("/resumes/not-a-valid-id").status_code == 422
    assert client.get("/resumes/..%2F..%2Fsecret").status_code in (404, 422)


def test_rejects_executable(client):
    response = _upload(client, "virus.exe", b"MZ....", "application/octet-stream")
    assert response.status_code == 415


def test_rejects_oversize_upload(client, monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    get_settings.cache_clear()
    big = b"%PDF-" + b"0" * (1024 * 1024)
    assert _upload(client, "big.pdf", big, "application/pdf").status_code == 413