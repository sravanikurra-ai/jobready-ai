"""The honesty guardrail for bullet rewrites.

A prompt can be ignored by a model. This code cannot. A rewrite is rejected if it
adds anything the original bullet did not say: new numbers, new skills, new
leadership/scope words, or new outcome claims. Bracketed placeholders such as
[number of users] are allowed, because they ask the student for the real figure.
"""

import re

from app.services.ats_text import stem
from app.services.skill_taxonomy import find_skills

NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")
PLACEHOLDER_RE = re.compile(r"\[[^\]]{1,60}\]")

RISKY_WORDS = {
    # leadership / scope
    "led", "lead", "leading", "managed", "managing", "spearheaded", "directed", "supervised",
    "mentored", "owned", "headed", "founded", "architected",
    # outcome claims
    "improved", "increased", "reduced", "decreased", "boosted", "accelerated", "optimized",
    "optimised", "enhanced", "streamlined", "saved", "cut", "doubled", "tripled", "halved",
    "significantly", "dramatically", "drastically",
    # vague big numbers and spelled-out numbers
    "dozens", "hundreds", "thousands", "millions", "two", "three", "four", "five", "six",
    "seven", "eight", "nine", "ten", "twelve", "twenty", "fifty", "hundred", "thousand",
    "million",
}
RISKY_STEMS = {stem(w) for w in RISKY_WORDS}
MIN_WORDS, MAX_WORDS = 4, 40


def _numbers(text: str) -> set[str]:
    cleaned = PLACEHOLDER_RE.sub(" ", text)
    return {n.replace(",", "") for n in NUM_RE.findall(cleaned)}


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z]+", PLACEHOLDER_RE.sub(" ", text).lower())


def check_rewrite(original: str, rewrite: str) -> list[str]:
    """Return a list of problems. An empty list means the rewrite is safe to show."""
    rewrite = rewrite.strip()
    if not rewrite:
        return ["The rewrite is empty."]

    problems: list[str] = []
    count = len(rewrite.split())
    if not MIN_WORDS <= count <= MAX_WORDS:
        problems.append(f"The rewrite has {count} words (allowed {MIN_WORDS}-{MAX_WORDS}).")
    if " ".join(_words(rewrite)) == " ".join(_words(original)):
        problems.append("The rewrite is identical to the original.")

    new_numbers = _numbers(rewrite) - _numbers(original)
    if new_numbers:
        problems.append("Contains numbers not in the original: " + ", ".join(sorted(new_numbers)))

    new_skills = {n for n, _ in find_skills(rewrite)} - {n for n, _ in find_skills(original)}
    if new_skills:
        problems.append("Mentions skills not in the original: " + ", ".join(sorted(new_skills)))

    original_stems = {stem(w) for w in _words(original)}
    risky = {
        w for w in _words(rewrite) if stem(w) in RISKY_STEMS and stem(w) not in original_stems
    }
    if risky:
        problems.append(
            "Claims scope or results the original does not state: " + ", ".join(sorted(risky))
        )
    return problems
# ---------- guard for longer text (reusable for the mock interview) ----------
EXTRA_RISKY = {
    "certified", "award", "awarded", "winner", "published", "patent", "patented",
    "founder", "cofounder", "expert", "seasoned", "proven", "senior", "specialist",
}
ALL_RISKY_STEMS = RISKY_STEMS | {stem(w) for w in EXTRA_RISKY}


def unsupported_claims(facts: str, text: str) -> list[str]:
    """Problems in `text` compared with ALL the facts the student supplied.

    Unlike check_rewrite (one bullet vs one rewrite), a headline or About is written
    from the whole profile, so the reference is every fact we have.
    """
    problems: list[str] = []

    new_numbers = _numbers(text) - _numbers(facts)
    if new_numbers:
        problems.append("Contains numbers not in your text: " + ", ".join(sorted(new_numbers)))

    new_skills = {n for n, _ in find_skills(text)} - {n for n, _ in find_skills(facts)}
    if new_skills:
        problems.append("Mentions skills not in your text: " + ", ".join(sorted(new_skills)))

    fact_stems = {stem(w) for w in _words(facts)}
    risky = {w for w in _words(text) if stem(w) in ALL_RISKY_STEMS and stem(w) not in fact_stems}
    if risky:
        problems.append(
            "Claims scope, status or results your text does not state: " + ", ".join(sorted(risky))
        )
    return problems