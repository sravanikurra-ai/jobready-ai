"""Fix the typical junk that PDF/DOCX extraction produces."""

import re
import unicodedata


def clean_text(raw: str) -> str:
    text = unicodedata.normalize("NFKC", raw)  # ligatures (ﬁ → fi), odd spaces, etc.
    # PDF fonts often export bullets as private-use characters
    for bad_bullet in ("\uf0b7", "\uf0a7", "\uf076", "\uf0d8"):
        text = text.replace(bad_bullet, "•")
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    # drop remaining control / invisible characters, keep newlines and tabs
    text = "".join(
        ch for ch in text if ch in "\n\t" or unicodedata.category(ch)[0] != "C"
    )
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip()