"""Google Gemini adapter (official `google-genai` SDK), for the free tier of the Gemini API.

- No tools, no search grounding: the model sees only the prompt.
- Temperature not sent (provider default).
- Structured JSON via `response_mime_type="application/json"` + `response_json_schema`;
  validated again with pydantic.
- Reasoning depth pinned via `thinking_config.thinking_level` (from `effort`); set the
  model's `effort: null` in config/models.yaml if a model rejects it.
- Thinking tokens are counted as output tokens (they are billed as output on paid tiers).
- Rate limits: client-side pacing to `rpm`, exponential backoff on 429/5xx; a daily-quota
  429 raises `QuotaExhausted` so the run stops cleanly and can resume after the reset
  (midnight Pacific time).
"""

from __future__ import annotations

import os
import re
import threading
import time

from macroblind.llm.base import LLMClient, LLMRequest, LLMResponse, QuotaExhausted

EFFORT_TO_LEVEL = {"minimal": "MINIMAL", "low": "LOW", "medium": "MEDIUM", "high": "HIGH"}
# Matches e.g. "...requests_per_day", quotaId "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
DAILY_QUOTA_PATTERN = re.compile(r"per[ _-]?day|daily", re.IGNORECASE)
RETRY_DELAY_PATTERN = re.compile(r"retry in ([\d.]+)s|'retryDelay': '(\d+)s'", re.IGNORECASE)


class RateLimiter:
    """Thread-safe minimum spacing between requests (requests per minute)."""

    def __init__(self, rpm: float | None):
        self.interval = 60.0 / rpm if rpm else 0.0
        self._next = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        if not self.interval:
            return
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next)
            self._next = start + self.interval
        time.sleep(max(0.0, start - now))


def _api_key() -> str:
    from dotenv import load_dotenv

    from macroblind.config import PROJECT_ROOT

    load_dotenv(PROJECT_ROOT / ".env")
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Create a free key at https://aistudio.google.com/apikey "
            "and put it in .env (see .env.example)."
        )
    return key


class GeminiClient(LLMClient):
    provider = "google"

    def __init__(self, model_id: str, rpm: float | None = None, max_retries: int = 6):
        from google import genai

        self.model_id = model_id
        self.max_retries = max_retries
        self.limiter = RateLimiter(rpm)
        self._client = genai.Client(api_key=_api_key())

    # ------------------------------------------------------------------ request
    @staticmethod
    def build_contents(req: LLMRequest) -> list[dict]:
        role = {"user": "user", "assistant": "model"}
        return [{"role": role[m.role], "parts": [{"text": m.text}]} for m in req.messages]

    @staticmethod
    def build_config(req: LLMRequest):
        from google.genai import types

        kw = {
            "system_instruction": req.system,
            "response_mime_type": "application/json",
            "response_json_schema": req.output_schema,
            "max_output_tokens": req.max_tokens,
        }
        if req.effort:
            level = EFFORT_TO_LEVEL.get(req.effort.lower())
            if level is None:
                raise ValueError(f"Unsupported effort '{req.effort}' for Gemini")
            kw["thinking_config"] = types.ThinkingConfig(thinking_level=level)
        return types.GenerateContentConfig(**kw)

    # ------------------------------------------------------------------- calls
    def _with_retries(self, fn):
        from google.genai import errors

        delay = 5.0
        for attempt in range(self.max_retries + 1):
            self.limiter.wait()
            try:
                return fn()
            except errors.APIError as e:
                msg = f"{getattr(e, 'status', '')} {getattr(e, 'message', '')} {e}"
                if e.code == 429 and DAILY_QUOTA_PATTERN.search(msg):
                    raise QuotaExhausted(
                        f"Gemini daily quota exhausted for {self.model_id}; resume after the "
                        f"reset (midnight Pacific). Details: {getattr(e, 'message', e)}"
                    ) from e
                retryable = e.code == 429 or (e.code is not None and e.code >= 500)
                if not retryable or attempt == self.max_retries:
                    raise
                m = RETRY_DELAY_PATTERN.search(msg)
                wait = float(next(g for g in m.groups() if g)) if m else delay
                time.sleep(min(wait, 120.0))
                delay = min(delay * 2, 120.0)
        raise RuntimeError("unreachable")

    def complete(self, request: LLMRequest) -> LLMResponse:
        contents = self.build_contents(request)
        config = self.build_config(request)
        r = self._with_retries(
            lambda: self._client.models.generate_content(
                model=self.model_id, contents=contents, config=config
            )
        )
        u = r.usage_metadata
        prompt = (u.prompt_token_count or 0) if u else 0
        cached = (u.cached_content_token_count or 0) if u else 0
        output = ((u.candidates_token_count or 0) + (u.thoughts_token_count or 0)) if u else 0
        stop = None
        if getattr(r, "prompt_feedback", None) and r.prompt_feedback.block_reason:
            stop = "refusal"
        elif r.candidates:
            fr = r.candidates[0].finish_reason
            stop = getattr(fr, "name", None) or (str(fr) if fr else None)
            if stop in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"):
                stop = "refusal"
        try:
            text = r.text or ""
        except Exception:  # noqa: BLE001 — blocked responses have no text
            text = ""
        return LLMResponse(
            model_id=getattr(r, "model_version", None) or self.model_id,
            raw_text=text,
            input_tokens=prompt - cached,
            output_tokens=output,
            cache_read_tokens=cached,
            stop_reason=stop,
            extra={"response_id": getattr(r, "response_id", None)},
        )

    def count_tokens(self, request: LLMRequest) -> int:
        contents = [{"role": "user", "parts": [{"text": request.system}]}]
        contents += self.build_contents(request)
        r = self._with_retries(
            lambda: self._client.models.count_tokens(model=self.model_id, contents=contents)
        )
        return r.total_tokens or 0

    def list_models(self) -> list[dict]:
        out = []
        for m in self._client.models.list():
            actions = m.supported_actions or []
            if "generateContent" in actions:
                out.append(
                    {
                        "id": (m.name or "").removeprefix("models/"),
                        "display_name": m.display_name,
                        "thinking": m.thinking,
                    }
                )
        return out
