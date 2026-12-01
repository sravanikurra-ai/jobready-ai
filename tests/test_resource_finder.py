from app.services import resource_finder
from app.services.resource_finder import classify, find_resources
from app.services.web_tools import SearchResult

DOCS = "https://docs.docker.com/get-started/"
COURSE = "https://www.freecodecamp.org/news/docker-course/"


def _results():
    return [
        SearchResult("Random blog", "https://random-blog.example.com/docker", ""),
        SearchResult("Docker docs", DOCS + "?utm_source=x", ""),
        SearchResult("Free course", COURSE, ""),
        SearchResult("Docker docs again", DOCS, ""),
    ]


def _ok(url, must_mention=None):
    return "ok", None


def test_trusted_docs_rank_first_and_duplicates_collapse(monkeypatch):
    monkeypatch.setattr(resource_finder, "search_web", lambda q: _results())
    monkeypatch.setattr(resource_finder, "check_url", _ok)
    links, warnings = find_resources("Docker", "cloud_devops")
    assert [link.url for link in links] == [DOCS, COURSE]
    assert [link.kind for link in links] == ["docs", "course"]
    assert all(link.trusted and link.status == "ok" for link in links)
    assert warnings == []


def test_dead_links_are_removed_with_a_warning(monkeypatch):
    def fake_check(url, must_mention=None):
        return ("closed", "Page not found (HTTP 404).") if "docs.docker" in url else ("ok", None)

    monkeypatch.setattr(resource_finder, "search_web", lambda q: _results())
    monkeypatch.setattr(resource_finder, "check_url", fake_check)
    links, warnings = find_resources("Docker", "cloud_devops")
    assert [link.url for link in links] == [COURSE]
    assert any("dead link" in w for w in warnings)


def test_search_unavailable_gives_warning_and_no_links(monkeypatch):
    monkeypatch.setattr(resource_finder, "search_web", lambda q: None)
    links, warnings = find_resources("Docker", "cloud_devops")
    assert links == []
    assert any("unavailable" in w for w in warnings)


def test_untrusted_links_are_labelled_when_nothing_better_exists(monkeypatch):
    only_blog = [SearchResult("Blog", "https://random-blog.example.com/docker", "")]
    monkeypatch.setattr(resource_finder, "search_web", lambda q: only_blog)
    monkeypatch.setattr(resource_finder, "check_url", _ok)
    links, _ = find_resources("Docker", "cloud_devops")
    assert len(links) == 1
    assert links[0].trusted is False
    assert "trusted list" in links[0].note


def test_verify_false_never_touches_the_network(monkeypatch):
    def boom(url, must_mention=None):
        raise AssertionError("check_url must not be called")

    monkeypatch.setattr(resource_finder, "search_web", lambda q: _results())
    monkeypatch.setattr(resource_finder, "check_url", boom)
    links, _ = find_resources("Docker", "cloud_devops", verify=False)
    assert links
    assert all(link.status == "unverified" for link in links)


def test_domain_matching_cannot_be_spoofed():
    assert classify("https://docs.aws.amazon.com/x")[:2] == ("docs", True)
    assert classify("https://notdocker.com/")[1] is False
    assert classify("https://docker.com.evil.example/")[1] is False


def test_notes_are_attached_to_mixed_free_sites():
    _, trusted, note = classify("https://www.coursera.org/learn/python")
    assert trusted and "certificate" in note