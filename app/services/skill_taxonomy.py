"""Load the curated skills dictionary and find skills inside text.

Matching is regex-based with explicit boundary rules so that, for example,
'Java' never matches inside 'JavaScript' and 'C' never matches inside 'C++'.
"""

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

SKILLS_FILE = Path(__file__).resolve().parents[1] / "resources" / "skills.json"

# (must-not-precede, must-not-follow). Single-letter skills (C, R) get stricter
# rules so 'R&D' and 'C-level' do not count as skills.
_NORMAL = (r"(?<![\w+#.])", r"(?![\w+#])")
_STRICT = (r"(?<![\w+#.&/\-])", r"(?![\w+#&/\-])")


@dataclass(frozen=True)
class SkillMatcher:
    insensitive_re: re.Pattern | None
    sensitive_re: re.Pattern | None
    insensitive: dict[str, tuple[str, str]]  # lowercase alias -> (name, category)
    sensitive: dict[str, tuple[str, str]]  # exact alias -> (name, category)


def _alias_pattern(alias: str) -> str:
    left, right = _STRICT if len(alias) == 1 else _NORMAL
    return f"{left}{re.escape(alias)}{right}"


def _compile(aliases: list[str], flags: int = 0) -> re.Pattern | None:
    if not aliases:
        return None
    # Longest first, so 'REST APIs' wins over 'REST' at the same position
    ordered = sorted(aliases, key=len, reverse=True)
    return re.compile("|".join(_alias_pattern(a) for a in ordered), flags)


@lru_cache
def get_matcher() -> SkillMatcher:
    data = json.loads(SKILLS_FILE.read_text(encoding="utf-8"))
    insensitive: dict[str, tuple[str, str]] = {}
    sensitive: dict[str, tuple[str, str]] = {}
    for category, entries in data.items():
        for entry in entries:
            tokens = [t.strip() for t in entry.split("|") if t.strip()]
            if not tokens:
                continue
            name = tokens[0].lstrip("!")
            for token in tokens:
                if token.startswith("!"):
                    sensitive[token[1:]] = (name, category)
                else:
                    insensitive[token.lower()] = (name, category)
    return SkillMatcher(
        _compile(list(insensitive), re.IGNORECASE),
        _compile(list(sensitive)),
        insensitive,
        sensitive,
    )


def all_skill_names() -> set[str]:
    matcher = get_matcher()
    names = {name for name, _ in matcher.insensitive.values()}
    names |= {name for name, _ in matcher.sensitive.values()}
    return names


def find_skills(text: str) -> list[tuple[str, str]]:
    """Return unique (skill name, category) pairs in order of appearance."""
    matcher = get_matcher()
    hits: list[tuple[int, str, str]] = []
    if matcher.insensitive_re:
        for m in matcher.insensitive_re.finditer(text):
            name, category = matcher.insensitive[m.group(0).lower()]
            hits.append((m.start(), name, category))
    if matcher.sensitive_re:
        for m in matcher.sensitive_re.finditer(text):
            name, category = matcher.sensitive[m.group(0)]
            hits.append((m.start(), name, category))

    seen: set[str] = set()
    result: list[tuple[str, str]] = []
    for _, name, category in sorted(hits):
        if name not in seen:
            seen.add(name)
            result.append((name, category))
    return result