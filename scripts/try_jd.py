"""Try the JD parser on a text file:  python -m scripts.try_jd my_jd.txt"""

import sys
from pathlib import Path

from app.services.jd_parser import parse_jd_text


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.try_jd path/to/jd.txt")
        raise SystemExit(1)
    sys.stdout.reconfigure(encoding="utf-8")  # avoids Windows console encoding errors
    text = Path(sys.argv[1]).read_text(encoding="utf-8-sig")
    parsed = parse_jd_text(text, "0" * 32)
    print(parsed.model_dump_json(indent=2, exclude={"raw_text"}))


if __name__ == "__main__":
    main()