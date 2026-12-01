import pytest

from app.config import get_settings
from app.llm import gateway
from app.llm.gateway import LLMError, _parse_json, generate_json


def test_parse_plain_json():
    assert _parse_json('{"a": 1}') == {"a": 1}


def test_parse_json_inside_code_fence():
    assert _parse_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_parse_json_with_chatter_around_it():
    assert _parse_json('Sure! Here you go: {"a": 1} Hope that helps.') == {"a": 1}


@pytest.mark.parametrize("text", ["no json here", "[1, 2, 3]", "{broken"])
def test_parse_rejects_non_objects(text):
    with pytest.raises(LLMError):
        _parse_json(text)


def test_generate_json_without_key_raises(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    try:
        with pytest.raises(LLMError):
            generate_json("system", "prompt")
    finally:
        get_settings.cache_clear()


def test_generate_json_uses_the_configured_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    get_settings.cache_clear()
    monkeypatch.setattr(gateway, "_groq", lambda system, prompt: '{"ok": true}')
    try:
        assert generate_json("system", "prompt") == {"ok": True}
    finally:
        get_settings.cache_clear()