from tests.jd_samples import SAMPLE_JD


def test_parse_jd(client):
    response = client.post("/jds/parse", json={"text": SAMPLE_JD})
    assert response.status_code == 201
    body = response.json()
    assert len(body["jd_id"]) == 32
    assert body["title"] == "Backend Developer Intern"
    names = {s["name"] for s in body["skills"]}
    assert {"Python", "SQL", "Docker"} <= names


def test_title_override(client):
    payload = {"text": SAMPLE_JD, "title": "My Custom Title"}
    assert client.post("/jds/parse", json=payload).json()["title"] == "My Custom Title"


def test_get_then_delete_jd(client, tmp_path):
    jd_id = client.post("/jds/parse", json={"text": SAMPLE_JD}).json()["jd_id"]
    assert client.get(f"/jds/{jd_id}").status_code == 200
    assert client.delete(f"/jds/{jd_id}").json() == {"deleted": True}
    assert client.get(f"/jds/{jd_id}").status_code == 404
    assert list(tmp_path.glob("jd_*.json")) == []


def test_rejects_too_short_text(client):
    assert client.post("/jds/parse", json={"text": "Python dev"}).status_code == 422


def test_rejects_huge_text(client):
    assert client.post("/jds/parse", json={"text": "a" * 20001}).status_code == 422


def test_invalid_id_is_rejected(client):
    assert client.get("/jds/not-a-valid-id").status_code == 422