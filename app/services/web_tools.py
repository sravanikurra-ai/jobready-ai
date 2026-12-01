"""Web search and link checking.

Search provider is chosen by WEB_PROVIDER:
  ddgs : DuckDuckGo through the 'ddgs' library (default, no setup)
  mcp  : an MCP server (for example duckduckgo-mcp-server) called as an MCP CLIENT
Everything here returns None / 'unverified' on trouble instead of crashing.
"""

import asyncio
import ipaddress
import logging
import re
import sys
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from app.config import get_settings

logger = logging.getLogger("jobready.web")

USER_AGENT = "Mozilla/5.0 (compatible; JobReadyAI-LinkChecker/0.1)"
CHECK_TIMEOUT = 8.0
MAX_BYTES = 150_000
CACHE_SECONDS = 6 * 3600
URL_RE = re.compile(r"https?://[^\s<>\")\]]+")

_CACHE: dict[tuple[str, str], tuple[float, list["SearchResult"]]] = {}


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str


# ---------- URL helpers ----------
def normalize_url(url: str) -> str:
    """Drop #fragments and utm_* tracking parameters so duplicates collapse."""
    parts = urlsplit(url.strip())
    query = urlencode(
        [(k, v) for k, v in parse_qsl(parts.query) if not k.lower().startswith("utm_")]
    )
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def domain_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def is_safe_url(url: str) -> bool:
    """Only public http(s) addresses. Blocks localhost and private networks (SSRF)."""
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return False
    host = parts.hostname.lower()
    if host == "localhost" or host.endswith((".local", ".internal", ".localhost")):
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        return True  # a normal domain name


# ---------- search ----------
def _search_ddgs(query: str, max_results: int) -> list[SearchResult]:
    from ddgs import DDGS

    raw = DDGS().text(query, max_results=max_results)
    return [
        SearchResult(r.get("title", ""), r["href"], r.get("body", ""))
        for r in raw
        if r.get("href")
    ]


def _run_async(coro):
    """Run a coroutine from normal (threaded) code. Windows needs the Proactor loop
    because the default selector loop cannot start subprocesses."""
    if sys.platform == "win32":
        loop = asyncio.ProactorEventLoop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()
    return asyncio.run(coro)


async def _call_mcp_search(query: str, max_results: int) -> str:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    s = get_settings()
    params = StdioServerParameters(command=s.mcp_search_command, args=s.mcp_search_args.split())
    async with (
        stdio_client(params) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        result = await session.call_tool(
            s.mcp_search_tool, {"query": query, "max_results": max_results}
        )
        return "\n".join(c.text for c in result.content if getattr(c, "text", None))


def parse_mcp_text(text: str, limit: int) -> list[SearchResult]:
    """MCP search tools return plain text, so we pull out the URLs (and a title if visible)."""
    lines = text.splitlines()
    results: list[SearchResult] = []
    seen: set[str] = set()
    for i, line in enumerate(lines):
        match = URL_RE.search(line)
        if not match:
            continue
        url = match.group(0).rstrip(".,;")
        if url in seen or "duckduckgo.com" in domain_of(url):
            continue
        seen.add(url)
        title = ""
        if i > 0 and not URL_RE.search(lines[i - 1]):
            title = re.sub(r"^\s*\d+\.\s*", "", lines[i - 1]).strip()
        results.append(SearchResult(title or domain_of(url), url, ""))
    return results[:limit]


def _search_mcp(query: str, max_results: int) -> list[SearchResult]:
    return parse_mcp_text(_run_async(_call_mcp_search(query, max_results)), max_results)


def search_web(query: str, max_results: int = 6) -> list[SearchResult] | None:
    """Return results, or None when search is unavailable (the caller adds a warning)."""
    provider = get_settings().web_provider.lower()
    key = (provider, query)
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]

    results: list[SearchResult] = []
    for attempt in range(2):
        try:
            if provider == "mcp":
                results = _search_mcp(query, max_results)
            else:
                results = _search_ddgs(query, max_results)
        except Exception as exc:  # noqa: BLE001 - any search failure must degrade gracefully
            logger.warning("Web search attempt %d failed (%s): %s", attempt + 1, provider, exc)
            results = []
        if results:
            break
        time.sleep(2.5)  # be polite: free search engines throttle quick bursts

    if not results:
        return None  # empty usually means blocked, so report 'unavailable'
    _CACHE[key] = (time.time(), results)
    return results


# ---------- link checking ----------
def check_url(url: str, must_mention: str | None = None) -> tuple[str, str | None]:
    """Return (status, note): 'ok', 'closed' (404/410) or 'unverified'.

    Many sites block bots, so 403/429/timeouts are 'unverified', not 'closed'.
    If must_mention is given, the page text should contain one of its words.
    """
    if not is_safe_url(url):
        return "unverified", "Link skipped for safety (not a public web address)."
    body = b""
    try:
        with httpx.stream(
            "GET",
            url,
            headers={"User-Agent": USER_AGENT},
            follow_redirects=True,
            timeout=CHECK_TIMEOUT,
        ) as response:
            code = response.status_code
            if code in (404, 410):
                return "closed", f"Page not found (HTTP {code})."
            if code >= 400:
                return "unverified", f"The site answered HTTP {code}; it may block automated checks."
            content_type = response.headers.get("content-type", "").lower()
            if "html" in content_type or "text" in content_type:
                for chunk in response.iter_bytes():
                    body += chunk
                    if len(body) >= MAX_BYTES:
                        break
    except httpx.HTTPError:
        return "unverified", "Could not be reached right now."

    if must_mention and body:
        text = body.decode("utf-8", errors="ignore").lower()
        tokens = [t for t in re.findall(r"[a-z0-9+#.]+", must_mention.lower()) if len(t) >= 3]
        if tokens and not any(t in text for t in tokens):
            return "unverified", f"The page does not mention '{must_mention}'. Check it is relevant."
    return "ok", None