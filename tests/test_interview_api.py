from tests.helpers import SAMPLE_RESUME_TEXT, make_docx_bytes
from tests.jd_samples import SAMPLE_JD

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _setup(client):
    files = {"file": ("cv.docx", make_docx_bytes(SAMPLE_RESUME_TEXT), DOCX_MIME)}
    resume_id = client.post("/resumes/parse", files=files).json()["resume_id"]
    jd_id = client.post("/jds/parse", json={"text": SAMPLE_JD}).json()["jd_id"]
    return resume_id, jd_id


def test_create_read_delete(client, tmp_path):
    resume_id, jd_id = _setup(client)
    payload = {"jd_id": jd_id, "resume_id": resume_id, "per_group": 2, "use_llm": False}
    response = client.post("/interview/questions", json=payload)
    assert response.status_code == 201
    body = response.json()
    assert len(body["questions"]) == 10
    assert "practice" in body["disclaimer"].lower()

    set_id = body["set_id"]
    assert client.get(f"/interview/questions/{set_id}").status_code == 200
    assert client.delete(f"/interview/questions/{set_id}").json() == {"deleted": True}
    assert client.get(f"/interview/questions/{set_id}").status_code == 404
    assert list(tmp_path.glob("qs_*.json")) == []


def test_without_resume_has_no_project_questions(client):
    _, jd_id = _setup(client)
    body = client.post(
        "/interview/questions", json={"jd_id": jd_id, "per_group": 2, "use_llm": False}
    ).json()
    assert all(q["category"] != "project" for q in body["questions"])


def test_unknown_ids_are_404_and_bad_input_is_422(client):
    resume_id, jd_id = _setup(client)
    assert client.post("/interview/questions", json={"jd_id": "0" * 32}).status_code == 404
    payload = {"jd_id": jd_id, "resume_id": "0" * 32}
    assert client.post("/interview/questions", json=payload).status_code == 404
    assert client.post("/interview/questions", json={"jd_id": jd_id, "per_group": 9}).status_code == 422
    assert client.get("/interview/questions/not-an-id").status_code == 422


def test_deleting_resume_deletes_its_question_sets(client, tmp_path):
    resume_id, jd_id = _setup(client)
    payload = {"jd_id": jd_id, "resume_id": resume_id, "use_llm": False}
    set_id = client.post("/interview/questions", json=payload).json()["set_id"]
    assert client.delete(f"/resumes/{resume_id}").status_code == 200
    assert client.get(f"/interview/questions/{set_id}").status_code == 404
    assert list(tmp_path.glob("qs_*.json")) == []