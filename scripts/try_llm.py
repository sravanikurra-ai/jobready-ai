"""Test the LLM gateway alone:  python -m scripts.try_llm"""

from app.llm.gateway import LLMError, generate_json, llm_available

if not llm_available():
    print("No LLM is configured. Add GEMINI_API_KEY (or switch LLM_PROVIDER) in .env.")
    raise SystemExit(1)
try:
    print(generate_json("Reply with JSON only.", 'Return exactly {"ok": true, "note": "hello"}'))
except LLMError as exc:
    print(f"LLM error: {exc}")
    raise SystemExit(1) from exc