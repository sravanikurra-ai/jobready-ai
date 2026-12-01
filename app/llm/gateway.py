"""One door to every LLM provider (Gemini, Groq, Ollama).

Everything else in the app calls generate_json() and never knows which provider
answered. Prompts and answers are never logged, because they can contain resume text.
"""

import json
import logging
import re

import httpx

from app.config import get_settings

logger = logging.getLogger("jobready.llm")


class LLMError(Exception):
    """Any LLM problem. The message is safe to show to the user."""


def llm_available() -> bool:
    s = get_settings()
    provider = s.llm_provider.lower()
    if provider == "gemini":
        return bool(s.gemini_api_key)
    if provider == "groq":
        return bool(s.groq_api_key)
    return provider == "ollama"  # local, needs no key (it must be running)


def _parse_json(text: str) -> dict:
    """Models sometimes wrap JSON in ```json fences or add chatter around it."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(cleaned)
    except ValueError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise LLMError("The model did not return JSON.") from None
        try:
            data = json.loads(cleaned[start : end + 1])
        except ValueError as exc:
            raise LLMError("The model returned broken JSON.") from exc
    if not isinstance(data, dict):
        raise LLMError("The model returned JSON that is not an object.")
    return data


def _post(url: str, headers: dict, payload: dict, timeout: int) -> dict:
    try:
        response = httpx.post(url, headers=headers, json=payload, timeout=timeout)
    except httpx.HTTPError as exc:
        raise LLMError("Could not reach the LLM service.") from exc
    if response.status_code == 429:
        raise LLMError("The free LLM quota is used up for now. Try again later.")
    if response.status_code in (400, 401, 403, 404):
        raise LLMError(
            f"The LLM service rejected the request (HTTP {response.status_code}). "
            "Check your API key and model name in .env."
        )
    if response.status_code >= 400:
        raise LLMError(f"The LLM service returned an error (HTTP {response.status_code}).")
    try:
        return response.json()
    except ValueError as exc:
        raise LLMError("Unreadable response from the LLM service.") from exc


def _gemini(system: str, prompt: str) -> str:
    s = get_settings()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{s.gemini_model}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    data = _post(url, {"x-goog-api-key": s.gemini_api_key}, payload, s.llm_timeout_seconds)
    try:
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError("Gemini returned no answer (possibly blocked by a safety filter).") from exc


def _groq(system: str, prompt: str) -> str:
    s = get_settings()
    payload = {
        "model": s.groq_model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {s.groq_api_key}"}
    data = _post(
        "https://api.groq.com/openai/v1/chat/completions", headers, payload, s.llm_timeout_seconds
    )
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError("Groq returned no answer.") from exc


def _ollama(system: str, prompt: str) -> str:
    s = get_settings()
    payload = {
        "model": s.ollama_model,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.2},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    }
    data = _post(f"{s.ollama_url.rstrip('/')}/api/chat", {}, payload, s.llm_timeout_seconds)
    try:
        return data["message"]["content"]
    except (KeyError, TypeError) as exc:
        raise LLMError("Ollama returned no answer.") from exc


def generate_json(system: str, prompt: str) -> dict:
    """Ask the configured LLM for a JSON object. Raises LLMError on any problem."""
    provider = get_settings().llm_provider.lower()
    if not llm_available():
        raise LLMError(f"The '{provider}' LLM is not configured. Add its API key to .env.")
    if provider == "gemini":
        text = _gemini(system, prompt)
    elif provider == "groq":
        text = _groq(system, prompt)
    elif provider == "ollama":
        text = _ollama(system, prompt)
    else:
        raise LLMError(f"Unknown LLM provider '{provider}'.")
    logger.info("LLM call ok provider=%s answer_chars=%d", provider, len(text))
    return _parse_json(text)