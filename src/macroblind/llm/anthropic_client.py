"""Anthropic Claude adapter (official `anthropic` SDK).

- No tools, no web search: the model sees only the prompt.
- Sampling parameters are not sent (provider defaults; current models reject them).
- Structured JSON via `output_config.format` (json_schema); validated again with pydantic.
- Reasoning effort pinned via `output_config.effort` for comparability across models.
- Server-side refusal fallbacks are deliberately NOT enabled: a fallback would let a
  different model answer and contaminate the benchmark. Refusals are recorded as invalid.
- Rate limits / 5xx: the SDK retries with exponential backoff (`max_retries`).
"""

from __future__ import annotations

from typing import Any

from macroblind.llm.base import LLMClient, LLMRequest, LLMResponse


class AnthropicClient(LLMClient):
    provider = "anthropic"

    def __init__(self, model_id: str, max_retries: int = 8, timeout_s: float = 600.0):
        import anthropic
        from dotenv import load_dotenv

        from macroblind.config import PROJECT_ROOT

        load_dotenv(PROJECT_ROOT / ".env")
        self.model_id = model_id
        self._client = anthropic.Anthropic(max_retries=max_retries, timeout=timeout_s)

    @staticmethod
    def build_params(model_id: str, req: LLMRequest) -> dict[str, Any]:
        messages = []
        for m in req.messages:
            content = []
            for i, b in enumerate(m.blocks):
                block: dict[str, Any] = {"type": "text", "text": b}
                if m.cache_after_block == i:
                    block["cache_control"] = {"type": "ephemeral"}
                content.append(block)
            messages.append({"role": m.role, "content": content})
        output_config: dict[str, Any] = {
            "format": {"type": "json_schema", "schema": req.output_schema}
        }
        if req.effort:
            output_config["effort"] = req.effort
        return {
            "model": model_id,
            "max_tokens": req.max_tokens,
            "system": [{"type": "text", "text": req.system}],
            "messages": messages,
            "output_config": output_config,
        }

    def complete(self, request: LLMRequest) -> LLMResponse:
        r = self._client.messages.create(**self.build_params(self.model_id, request))
        text = next((b.text for b in r.content if getattr(b, "type", None) == "text"), "")
        u = r.usage
        return LLMResponse(
            model_id=r.model,
            raw_text=text,
            input_tokens=u.input_tokens or 0,
            output_tokens=u.output_tokens or 0,
            cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
            cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
            stop_reason=r.stop_reason,
            extra={"request_id": getattr(r, "_request_id", None)},
        )

    def count_tokens(self, request: LLMRequest) -> int:
        p = self.build_params(self.model_id, request)
        r = self._client.messages.count_tokens(
            model=p["model"],
            system=p["system"],
            messages=p["messages"],
            output_config=p["output_config"],
        )
        return r.input_tokens
