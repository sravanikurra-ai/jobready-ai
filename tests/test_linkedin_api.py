from app.llm.gateway import LLMError
from tests.helpers import SAMPLE_RESUME_TEXT, make_docx_bytes
from tests.jd_samples import SAMPLE_JD
from tests.linkedin_samples import GOOD

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _resume_id(client):
    files = {"file": ("cv.docx", make_docx_bytes(SAMPLE_RESUME_TEXT), DOCX_MIME)}
    return client.post("/resumes/parse", files=files).json()["resume_id"]


def _use_fake_llm(monkeypatch, fake):
    monkeypatch.setattr("app.api.routes_linkedin.llm_available", lambda: True)
    monkeypatch.setattr("app.services.linkedin_improver.generate_json", fake)


def test_review_without_ai(client):
    response = client.post("/linkedin/review", json={**GOOD, "use_llm": False})
    assert response.status_code == 201
    body = response.json()
    assert body["total_score"] >= 80
    assert len(body["sections"]) == 5
    assert body["improved"]["generated_by"] == "none"
    assert "estimate" in body["disclaimer"].lower()


def test_empty_request_is_rejected(client):
    assert client.post("/linkedin/review", json={}).status_code == 422


def test_unknown_ids_are_404(client):
    assert client.post("/linkedin/review", json={**GOOD, "jd_id": "0" * 32}).status_code == 404
    assert client.post("/linkedin/review", json={**GOOD, "resume_id": "0" * 32}).status_code == 404


def test_get_then_delete(client, tmp_path):
    body = client.post("/linkedin/review", json={**GOOD, "use_llm": False}).json()
    review_id = body["review_id"]
    assert client.get(f"/linkedin/{review_id}").status_code == 200
    assert client.delete(f"/linkedin/{review_id}").json() == {"deleted": True}
    assert client.get(f"/linkedin/{review_id}").status_code == 404
    assert list(tmp_path.glob("li_*.json")) == []


def test_deleting_resume_deletes_linked_reviews(client, tmp_path):
    resume_id = _resume_id(client)
    jd_id = client.post("/jds/parse", json={"text": SAMPLE_JD}).json()["jd_id"]
    payload = {**GOOD, "use_llm": False, "resume_id": resume_id, "jd_id": jd_id}
    review = client.post("/linkedin/review", json=payload).json()
    assert review["keywords"] is not None
    assert client.delete(f"/resumes/{resume_id}").status_code == 200
    assert client.get(f"/linkedin/{review['review_id']}").status_code == 404
    assert list(tmp_path.glob("li_*.json")) == []


def test_review_with_ai_drafts(client, monkeypatch):
    _use_fake_llm(
        monkeypatch,
        lambda s, p: {
            "headline_options": [GOOD["headline"]],
            "about": GOOD["about"],
            "questions": [],
        },
    )
    body = client.post("/linkedin/review", json=GOOD).json()
    assert body["improved"]["generated_by"] == "ai"
    assert body["improved"]["about"] == GOOD["about"]
    assert any("LLM provider" in w for w in body["warnings"])


def test_review_survives_an_llm_failure(client, monkeypatch):
    def broken(system, prompt):
        raise LLMError("quota used up")

    _use_fake_llm(monkeypatch, broken)
    response = client.post("/linkedin/review", json=GOOD)
    assert response.status_code == 201
    body = response.json()
    assert body["improved"]["generated_by"] == "none"
    assert "quota used up" in body["improved"]["note"]
    assert body["total_score"] >= 80