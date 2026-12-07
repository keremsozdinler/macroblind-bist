"""Offline tests for the Gemini adapter (no API key, no network)."""

import pytest

pytest.importorskip("google.genai")

from google.genai import errors  # noqa: E402

from macroblind.llm.base import ChatMessage, LLMRequest, QuotaExhausted  # noqa: E402
from macroblind.llm.gemini_client import GeminiClient, RateLimiter  # noqa: E402
from macroblind.parse import output_json_schema  # noqa: E402
from macroblind.runner import duration_note  # noqa: E402


def _req(effort="medium"):
    return LLMRequest(
        system="You are an analyst.",
        messages=[
            ChatMessage("user", ["card", "task"], cache_after_block=0),
            ChatMessage("assistant", ["{}"]),
            ChatMessage("user", ["update"]),
        ],
        output_schema=output_json_schema(),
        max_tokens=1234,
        effort=effort,
    )


def _offline_client(max_retries=3):
    c = GeminiClient.__new__(GeminiClient)  # skip __init__: no key, no network
    c.model_id = "gemini-test"
    c.max_retries = max_retries
    c.limiter = RateLimiter(None)
    return c


def _api_error(code, message, status="RESOURCE_EXHAUSTED"):
    return errors.APIError(code, {"error": {"code": code, "message": message, "status": status}})


def test_build_contents_maps_roles_and_joins_blocks():
    contents = GeminiClient.build_contents(_req())
    assert [c["role"] for c in contents] == ["user", "model", "user"]
    assert "card" in contents[0]["parts"][0]["text"] and "task" in contents[0]["parts"][0]["text"]


def test_build_config_json_schema_and_thinking():
    cfg = GeminiClient.build_config(_req())
    assert cfg.response_mime_type == "application/json"
    assert cfg.response_json_schema["additionalProperties"] is False
    assert cfg.max_output_tokens == 1234
    assert cfg.system_instruction == "You are an analyst."
    assert str(cfg.thinking_config.thinking_level).endswith("MEDIUM")
    assert GeminiClient.build_config(_req(effort=None)).thinking_config is None
    with pytest.raises(ValueError):
        GeminiClient.build_config(_req(effort="max"))


def test_daily_quota_raises_quota_exhausted(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    c = _offline_client()

    def fn():
        raise _api_error(429, "Quota exceeded for metric: generate_content_requests_per_day")

    with pytest.raises(QuotaExhausted):
        c._with_retries(fn)

    def fn2():
        raise errors.APIError(
            429,
            {
                "error": {
                    "code": 429,
                    "message": "You exceeded your current quota.",
                    "status": "RESOURCE_EXHAUSTED",
                    "details": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}],
                }
            },
        )

    with pytest.raises(QuotaExhausted):
        c._with_retries(fn2)


def test_per_minute_429_is_retried(monkeypatch):
    sleeps = []
    monkeypatch.setattr("time.sleep", lambda s: sleeps.append(s))
    c = _offline_client()
    calls = {"n": 0}

    def fn():
        calls["n"] += 1
        if calls["n"] < 3:
            raise _api_error(429, "Quota exceeded per minute. Please retry in 7.5s.")
        return "ok"

    assert c._with_retries(fn) == "ok"
    assert calls["n"] == 3 and sleeps == [7.5, 7.5]


def test_client_error_not_retried(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    c = _offline_client()
    calls = {"n": 0}

    def fn():
        calls["n"] += 1
        raise _api_error(400, "bad request", status="INVALID_ARGUMENT")

    with pytest.raises(errors.APIError):
        c._with_retries(fn)
    assert calls["n"] == 1


def test_rate_limiter_spacing(monkeypatch):
    clock = {"t": 100.0}
    sleeps = []
    monkeypatch.setattr("time.monotonic", lambda: clock["t"])
    monkeypatch.setattr("time.sleep", lambda s: sleeps.append(s))
    lim = RateLimiter(rpm=6)  # one request per 10 s
    lim.wait()
    lim.wait()
    lim.wait()
    assert sleeps == [0.0, 10.0, 20.0]


def test_duration_note():
    assert "nothing" in duration_note(0, 5, None)
    note = duration_note(600, 5, 250)
    assert "2.0 h" in note and "3 day(s)" in note
    assert "no rate limits" in duration_note(10, None, None)


def test_effort_for_uses_global_default():
    from macroblind.config import load_config
    from macroblind.llm.registry import effort_for

    assert effort_for("flash-lite") == load_config("models")["request"]["effort"]
