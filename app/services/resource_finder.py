"""Find FREE learning resources for one skill, from live web search only.

Pipeline: search -> dedupe -> rank trusted domains first -> check each link in
parallel (dead links removed) -> return links with an honest status and notes.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.schemas.gap import ResourceLink
from app.services.web_tools import (
    check_url,
    domain_of,
    is_safe_url,
    normalize_url,
    search_web,
)

TRUSTED_FILE = Path(__file__).resolve().parents[1] / "resources" / "trusted_domains.json"
GROUP_KIND = {"official_docs": "docs", "free_learning": "course", "tutorial_sites": "tutorial"}
KIND_ORDER = {"docs": 0, "course": 1, "tutorial": 2, "other": 3}
MAX_LINKS = 4
MIN_TRUSTED = 2


@dataclass
class _Candidate:
    url: str
    title: str
    kind: str
    trusted: bool
    note: str | None


@lru_cache
def _trusted_data() -> tuple[dict[str, str], dict[str, str]]:
    data = json.loads(TRUSTED_FILE.read_text(encoding="utf-8"))
    domains = {d.lower(): kind for group, kind in GROUP_KIND.items() for d in data.get(group, [])}
    notes = {d.lower(): text for d, text in data.get("notes", {}).items()}
    return domains, notes


def _matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)  # 'notdocker.com' != 'docker.com'


def classify(url: str) -> tuple[str, bool, str | None]:
    """Return (kind, trusted, note) for a URL."""
    host = domain_of(url)
    domains, notes = _trusted_data()
    for domain, kind in domains.items():
        if _matches(host, domain):
            note = next((n for d, n in notes.items() if _matches(host, d)), None)
            return kind, True, note
    return "other", False, None


def queries_for(name: str, category: str) -> list[str]:
    time.sleep(1.0)  # avoid triggering the search engine's rate limit
    if category == "certification":
        return [f"{name} official certification page", f"{name} free exam preparation"]
    return [f"{name} official documentation getting started", f"{name} free course for beginners"]


def find_resources(
    name: str, category: str, verify: bool = True
) -> tuple[list[ResourceLink], list[str]]:
    candidates: dict[str, _Candidate] = {}
    searched = False
    for query in queries_for(name, category):
        results = search_web(query)
        if results is None:
            continue
        searched = True
        for result in results:
            url = normalize_url(result.url)
            if url in candidates or not is_safe_url(url):
                continue
            kind, trusted, note = classify(url)
            candidates[url] = _Candidate(url, result.title, kind, trusted, note)

    if not searched:
        return [], [f"Web search is unavailable, so no links were found for {name}."]

    ordered = sorted((c for c in candidates.values() if c.trusted), key=lambda c: KIND_ORDER[c.kind])
    ordered = ordered[:MAX_LINKS]
    if len(ordered) < MIN_TRUSTED:  # top up with untrusted links, clearly labelled
        extras = [c for c in candidates.values() if not c.trusted]
        ordered += extras[: MIN_TRUSTED - len(ordered)]

    if verify and ordered:
        with ThreadPoolExecutor(max_workers=6) as pool:
            checks = list(pool.map(lambda c: check_url(c.url, name), ordered))
    else:
        checks = [("unverified", "Link was not checked.")] * len(ordered)

    links: list[ResourceLink] = []
    closed = 0
    for cand, (status, note) in zip(ordered, checks, strict=True):
        if status == "closed":
            closed += 1
            continue
        extra_note = "" if cand.trusted else "Not on our trusted list: check it yourself."
        merged = " ".join(n for n in (note, cand.note, extra_note) if n) or None
        domain = domain_of(cand.url)
        links.append(
            ResourceLink(
                title=(cand.title or domain)[:120],
                url=cand.url,
                domain=domain,
                kind=cand.kind,
                trusted=cand.trusted,
                status="ok" if status == "ok" else "unverified",
                note=merged,
            )
        )

    warnings: list[str] = []
    if closed:
        warnings.append(f"{closed} dead link(s) for {name} were removed.")
    if not links:
        warnings.append(f"No usable links found for {name}. Search its official docs yourself.")
    return links, warnings