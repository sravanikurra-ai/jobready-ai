from tests.helpers import SAMPLE_RESUME_TEXT, make_docx_bytes
from tests.jd_samples import SAMPLE_JD
from tests.mock_samples import STRONG_ANSWER

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _setup(client):
    files = {"file": ("cv.docx", make_docx_bytes(SAMPLE_RESUME_TEXT), DOCX_MIME)}
    resume_id = client.post("/resumes/parse", files=files).json()["resume_id"]
    jd_id = client.post("/jds/parse", json={"text": SAMPLE_JD}).json()["jd_id"]
    return resume_id, jd_id


def _start(client, resume_id, jd_id, **extra):
    payload = {"jd_id": jd_id, "resume_id": resume_id, "num_questions": 3, "use_llm": False, **extra}
    return client.post("/mock/sessions", json=payload)


def test_full_session_over_the_api(client):
    resume_id, jd_id = _setup(client)
    started = _start(client, resume_id, jd_id)
    assert started.status_code == 201
    body = started.json()
    session_id = body["session_id"]
    assert body["current"]["number"] == 1 and body["status"] == "in_progress"

    last = None
    for _ in range(20):
        response = client.post(f"/mock/sessions/{session_id}/answer", json={"answer": STRONG_ANSWER})
        assert response.status_code == 200
        last = response.json()
        assert 0 <= last["feedback"]["score"] <= 10
        if last["status"] == "finished":
            break
    assert last["status"] == "finished" and last["next_question"] is None
    assert 0 <= last["report"]["readiness_score"] <= 100

    assert client.post(f"/mock/sessions/{session_id}/answer", json={"answer": "More"}).status_code == 409
    view = client.get(f"/mock/sessions/{session_id}").json()
    assert len(view["turns"]) == 6  # 3 questions + 3 follow-ups


def test_empty_answer_is_rejected_but_skip_works(client):
    resume_id, jd_id = _setup(client)
    session_id = _start(client, resume_id, jd_id).json()["session_id"]
    assert client.post(f"/mock/sessions/{session_id}/answer", json={"answer": ""}).status_code == 422
    skipped = client.post(f"/mock/sessions/{session_id}/answer", json={"skip": True}).json()
    assert skipped["feedback"]["score"] == 0.0


def test_finish_early_returns_the_same_report_twice(client):
    resume_id, jd_id = _setup(client)
    session_id = _start(client, resume_id, jd_id, follow_ups=False).json()["session_id"]
    client.post(f"/mock/sessions/{session_id}/answer", json={"answer": STRONG_ANSWER})
    first = client.post(f"/mock/sessions/{session_id}/finish")
    assert first.status_code == 200 and first.json()["not_asked"] == 2
    assert client.post(f"/mock/sessions/{session_id}/finish").json() == first.json()


def test_delete_session_removes_the_file(client, tmp_path):
    resume_id, jd_id = _setup(client)
    session_id = _start(client, resume_id, jd_id).json()["session_id"]
    assert list(tmp_path.glob("mi_*.json"))
    assert client.delete(f"/mock/sessions/{session_id}").json() == {"deleted": True}
    assert client.get(f"/mock/sessions/{session_id}").status_code == 404
    assert list(tmp_path.glob("mi_*.json")) == []


def test_deleting_the_resume_deletes_its_sessions(client, tmp_path):
    resume_id, jd_id = _setup(client)
    session_id = _start(client, resume_id, jd_id).json()["session_id"]
    client.post(f"/mock/sessions/{session_id}/answer", json={"answer": STRONG_ANSWER})
    assert client.delete(f"/resumes/{resume_id}").status_code == 200
    assert client.get(f"/mock/sessions/{session_id}").status_code == 404
    assert list(tmp_path.glob("mi_*.json")) == []


def test_question_set_must_match_the_job_description(client):
    resume_id, jd_id = _setup(client)
    qs = client.post(
        "/interview/questions", json={"jd_id": jd_id, "resume_id": resume_id, "use_llm": False}
    ).json()
    assert _start(client, resume_id, jd_id, question_set_id=qs["set_id"]).status_code == 201
    other_jd = client.post("/jds/parse", json={"text": SAMPLE_JD + "\nExtra: Redis."}).json()["jd_id"]
    assert _start(client, resume_id, other_jd, question_set_id=qs["set_id"]).status_code == 400


def test_unknown_ids_and_bad_input(client):
    resume_id, jd_id = _setup(client)
    assert _start(client, resume_id, "0" * 32).status_code == 404
    assert _start(client, "0" * 32, jd_id).status_code == 404
    assert client.post("/mock/sessions", json={"jd_id": jd_id, "num_questions": 99}).status_code == 422
    assert client.get("/mock/sessions/not-an-id").status_code == 422
    assert client.get(f"/mock/sessions/{'0' * 32}").status_code == 404