import pytest

from app.services.web_tools import is_safe_url, normalize_url, parse_mcp_text


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8000/admin",
        "http://127.0.0.1/",
        "http://192.168.1.5/router",
        "http://10.0.0.1/",
        "http://169.254.169.254/latest/meta-data",
        "file:///etc/passwd",
        "ftp://example.com/file",
    ],
)
def test_unsafe_urls_are_blocked(url):
    assert not is_safe_url(url)


def test_public_urls_are_allowed():
    assert is_safe_url("https://docs.python.org/3/tutorial/")


def test_normalize_strips_tracking_and_fragment():
    url = "https://example.com/a?utm_source=x&page=2#section"
    assert normalize_url(url) == "https://example.com/a?page=2"


def test_parse_mcp_text_extracts_urls_and_titles():
    text = (
        "Found 2 results:\n\n1. Docker docs\n   URL: https://docs.docker.com/get-started/\n"
        "   Summary: intro\n\n2. Free course\n   URL: https://www.freecodecamp.org/news/docker/\n"
    )
    results = parse_mcp_text(text, 5)
    assert [r.url for r in results] == [
        "https://docs.docker.com/get-started/",
        "https://www.freecodecamp.org/news/docker/",
    ]
    assert results[0].title == "Docker docs"