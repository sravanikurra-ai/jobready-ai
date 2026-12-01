"""Small, deterministic text helpers used by the ATS score components."""

import re

from app.schemas.resume import ParsedResume

ACTION_VERBS = {
    "accelerate", "achieve", "administer", "analyze", "analyse", "architect", "automate",
    "benchmark", "build", "built", "collaborate", "compile", "conduct", "configure",
    "contribute", "coordinate", "craft", "create", "debug", "define", "deliver", "deploy",
    "design", "develop", "devise", "direct", "document", "drive", "drove", "enhance",
    "establish", "evaluate", "execute", "extract", "fine-tune", "generate", "implement",
    "improve", "increase", "initiate", "innovate", "integrate", "investigate", "launch",
    "lead", "led", "maintain", "manage", "mentor", "migrate", "modernize", "modernise",
    "monitor", "negotiate", "optimize", "optimise", "orchestrate", "organize", "organise",
    "oversee", "perform", "pioneer", "plan", "present", "process", "produce", "program",
    "propose", "prototype", "publish", "rebuild", "redesign", "reduce", "refactor",
    "research", "resolve", "review", "revamp", "run", "ran", "scale", "secure", "simplify",
    "simulate", "solve", "spearhead", "standardize", "standardise", "streamline",
    "supervise", "test", "train", "transform", "update", "upgrade", "validate", "verify",
    "visualize", "visualise", "win", "won", "write", "wrote",
}

WEAK_START_RE = re.compile(
    r"^(?:was |were )?(?:responsible for|worked on|worked with|helped|helping|assisted|"
    r"assisting|duties included|tasked with|involved in|participated in|part of)\b",
    re.IGNORECASE,
)

# A standalone number that is not a year and not part of a name like 'Python3' or '2021-22'
NUMBER_RE = re.compile(r"(?<![\w.\-–/])(?!(?:19|20)\d{2}(?!\d))\d")

STOPWORDS = {
    "a", "about", "above", "across", "after", "all", "also", "an", "and", "any", "are",
    "as", "at", "be", "been", "being", "but", "by", "can", "could", "do", "does", "each",
    "etc", "for", "from", "had", "has", "have", "having", "he", "her", "his", "how", "i",
    "if", "in", "into", "is", "it", "its", "may", "more", "most", "must", "new", "no",
    "not", "of", "on", "one", "only", "or", "other", "our", "out", "over", "per",
    "should", "so", "some", "such", "than", "that", "the", "their", "them", "then",
    "there", "these", "they", "this", "those", "through", "to", "under", "up", "us",
    "use", "used", "using", "was", "we", "were", "what", "when", "where", "which",
    "while", "who", "will", "with", "within", "without", "would", "you", "your",
}
GENERIC_TERMS = {
    "ability", "applicant", "benefit", "business", "candidate", "candidates", "company",
    "culture", "day", "days", "degree", "employee", "environment", "experience", "field",
    "good", "job", "knowledge", "looking", "member", "opportunity", "people", "plus",
    "position", "qualification", "qualifications", "related", "requirement",
    "requirements", "responsibility", "responsibilities", "role", "salary", "skill",
    "skills", "strong", "team", "time", "understanding", "work", "working", "year",
    "years", "bachelor", "master", "bachelors", "masters", "minimum", "hands",
}


def stem(word: str) -> str:
    """A crude stemmer so 'models', 'modeling' and 'model' compare equal."""
    for suffix in ("ing", "ed", "es", "s", "ly"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


IGNORED_TERMS = STOPWORDS | GENERIC_TERMS
IGNORED_STEMS = {stem(w) for w in IGNORED_TERMS}


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z]{3,}", text.lower())


def _verb_candidates(word: str) -> set[str]:
    """Possible base forms: 'created' -> create, 'planned' -> plan, 'building' -> build."""
    w = word.lower().strip(".,:;()'\"")
    out = {w}
    for suffix, replacement in (
        ("ied", "y"), ("ed", ""), ("d", ""), ("ing", ""), ("ing", "e"), ("es", ""), ("s", ""),
    ):
        if w.endswith(suffix) and len(w) - len(suffix) >= 2:
            base = w[: -len(suffix)] + replacement
            out.add(base)
            if len(base) > 2 and base[-1] == base[-2]:  # doubled consonant
                out.add(base[:-1])
    return out


def first_word(text: str) -> str:
    m = re.match(r"[A-Za-z][A-Za-z\-]*", text.strip())
    return m.group(0) if m else ""


def weak_start(bullet: str) -> str | None:
    m = WEAK_START_RE.match(bullet.strip())
    return m.group(0).strip() if m else None


def starts_with_action_verb(bullet: str) -> bool:
    if weak_start(bullet):
        return False
    word = first_word(bullet)
    return bool(word) and bool(_verb_candidates(word) & ACTION_VERBS)


def has_measurable_impact(bullet: str) -> bool:
    return bool(NUMBER_RE.search(bullet))


def collect_bullets(resume: ParsedResume) -> list[str]:
    """Achievement lines from experience and projects (what recruiters read most)."""
    lines: list[str] = []
    for entry in [*resume.experience, *resume.projects]:
        lines.extend(d.strip() for d in entry.details if len(d.split()) >= 3)
    return lines