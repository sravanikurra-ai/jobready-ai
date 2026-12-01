"""Test web search and link checking alone:
    python -m scripts.try_web
    python -m scripts.try_web Docker official documentation getting started
"""

import sys

from app.services.resource_finder import classify
from app.services.web_tools import check_url, normalize_url, search_web

query = " ".join(sys.argv[1:]) or "Docker official documentation getting started"
sys.stdout.reconfigure(encoding="utf-8")
results = search_web(query)
if results is None:
    print("Search failed. Check your internet connection, or run: pip install -r requirements-web.txt")
    raise SystemExit(1)
for result in results:
    url = normalize_url(result.url)
    kind, trusted, _ = classify(url)
    status, note = check_url(url)
    tag = "TRUSTED" if trusted else "other  "
    print(f"[{tag}] [{kind:<8}] [{status:<10}] {url}")
    if note:
        print(f"      {note}")