from app.schemas.gap import ResourceLink
from tests.helpers import SAMPLE_RESUME_TEXT, make_docx_bytes
from tests.jd_samples import SAMPLE_JD

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
LINK = ResourceLink(
    title="AWS docs", url="https://docs.aws.amazon.com/", domain="docs.aws.amazon.com",
    kind="docs", trusted=True, status="ok",
)


def _setup(client):
    files = {"file": ("cv.docx", make_docx_bytes(SAMPLE_RESUME_TEXT), DOCX_MIME)}
    resume_id = client.post("/resumes/parse", files=files).json()["resume_id"]
    jd_id = client.post("/jds/parse", json={"text": SAMPLE_JD}).json()["jd_id"]
    return resume_id, jd_id


def _fake_resources(monkeypatch):
    monkeypatch.setattr(
        "app.services.roadmap_builder.find_resources", lambda *a, **k: ([LINK], [])
    )


def test_gap_analysis_endpoint(client):
    resume_id, jd_id = _setup(client)
    response = client.post("/gaps/analyze", json={"resume_id": resume_id, "jd_id": jd_id})
    assert response.status_code == 200
    names = {g["skill"] for g in response.json()["gaps"]}
    assert {"AWS", "Kubernetes", "SQL"} <= names


def test_unknown_ids_are_404(client):
    resume_id, jd_id = _setup(client)
    assert client.post("/gaps/analyze", json={"resume_id": "0" * 32, "jd_id": jd_id}).status_code == 404
    assert client.post("/gaps/analyze", json={"resume_id": resume_id, "jd_id": "0" * 32}).status_code == 404


def test_roadmap_with_template_plan_then_privacy_chain(client, monkeypatch, tmp_path):
    _fake_resources(monkeypatch)
    resume_id, jd_id = _setup(client)
    payload = {"resume_id": resume_id, "jd_id": jd_id, "max_items": 2, "use_llm": False}
    response = client.post("/roadmaps", json=payload)
    assert response.status_code == 201
    body = response.json()
    assert len(body["items"]) == 2
    assert all(item["generated_by"] == "template" for item in body["items"])
    assert all(item["resources"][0]["url"] == LINK.url for item in body["items"])
    assert any("generic" in w for w in body["warnings"])
    assert "confirm it is free" in body["disclaimer"]

    roadmap_id = body["roadmap_id"]
    assert client.get(f"/roadmaps/{roadmap_id}").status_code == 200
    assert client.delete(f"/resumes/{resume_id}").status_code == 200
    assert client.get(f"/roadmaps/{roadmap_id}").status_code == 404
    assert list(tmp_path.glob("road_*.json")) == []


def test_roadmap_uses_ai_plan_and_strips_urls(client, monkeypatch):
    _fake_resources(monkeypatch)
    monkeypatch.setattr("app.api.routes_gap.llm_available", lambda: True)

    def fake_json(system, prompt):
        return {
            "items": [
                {
                    "skill": "AWS",
                    "estimated_hours": 12,
                    "steps": ["Read the intro at https://evil.example/x", "Do a hands-on lab"],
                    "mini_project": {
                        "title": "Static site on S3",
                        "description": "Host a simple page",
                        "done_when": ["The page loads"],
                    },
                }
            ]
        }

    monkeypatch.setattr("app.services.roadmap_builder.generate_json", fake_json)
    resume_id, jd_id = _setup(client)
    payload = {"resume_id": resume_id, "jd_id": jd_id, "only_skills": ["AWS"]}
    item = client.post("/roadmaps", json=payload).json()["items"][0]
    assert item["generated_by"] == "ai"
    assert item["estimated_hours"] == 12
    assert "evil.example" not in " ".join(item["steps"])


def test_roadmap_survives_an_llm_failure(client, monkeypatch):
    from app.llm.gateway import LLMError

    _fake_resources(monkeypatch)
    monkeypatch.setattr("app.api.routes_gap.llm_available", lambda: True)

    def broken(system, prompt):
        raise LLMError("quota used up")

    monkeypatch.setattr("app.services.roadmap_builder.generate_json", broken)
    resume_id, jd_id = _setup(client)
    body = client.post(
        "/roadmaps", json={"resume_id": resume_id, "jd_id": jd_id, "max_items": 1}
    ).json()
    assert body["items"][0]["generated_by"] == "template"
    assert any("quota used up" in w for w in body["warnings"])


def test_rewrite_accepted(client, monkeypatch):
    monkeypatch.setattr("app.api.routes_rewrite.llm_available", lambda: True)
    monkeypatch.setattr(
        "app.services.bullet_rewriter.generate_json",
        lambda s, p: {
            "rewrite": "Built a web app that tracks attendance for [number of students] students",
            "questions": ["How many students used it?"],
        },
    )
    response = client.post("/rewrite", json={"bullet": "Built a web app that tracks attendance"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "accepted"
    assert body["questions"] == ["How many students used it?"]


def test_rewrite_that_invents_facts_is_rejected_after_one_retry(client, monkeypatch):
    calls = []

    def inventive(system, prompt):
        calls.append(prompt)
        return {"rewrite": "Built a web app used by 500 students", "questions": []}

    monkeypatch.setattr("app.api.routes_rewrite.llm_available", lambda: True)
    monkeypatch.setattr("app.services.bullet_rewriter.generate_json", inventive)
    body = client.post("/rewrite", json={"bullet": "Built a web app that tracks attendance"}).json()
    assert body["status"] == "rejected"
    assert body["suggestion"] is None
    assert any("500" in p for p in body["problems"])
    assert len(calls) == 2
    assert "rejected" in calls[1]  # the retry told the model what was wrong


def test_rewrite_without_llm_is_503(client, monkeypatch):
    monkeypatch.setattr("app.api.routes_rewrite.llm_available", lambda: False)
    assert client.post("/rewrite", json={"bullet": "Built a web app"}).status_code == 503