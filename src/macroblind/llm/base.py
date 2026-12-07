"""Provider-agnostic LLM client interface.

Adding a provider = adding one module implementing `LLMClient` and registering it in
`macroblind.llm.registry`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ChatMessage:
    role: str  # "user" | "assistant"
    blocks: tuple[str, ...]  # text blocks, concatenated in order
    cache_after_block: int | None = None  # index of the last block of the cacheable prefix

    @property
    def text(self) -> str:
        return "\n".join(self.blocks)


@dataclass(frozen=True)
class LLMRequest:
    system: str
    messages: tuple[ChatMessage, ...]
    output_schema: dict[str, Any]
    max_tokens: int = 16000
    effort: str | None = "medium"  # reasoning effort, pinned for comparability


@dataclass
class LLMResponse:
    model_id: str  # full model ID reported by the provider
    raw_text: str
    input_tokens: int  # uncached input tokens
    output_tokens: int  # includes reasoning/thinking tokens where billed as output
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    stop_reason: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


class QuotaExhausted(RuntimeError):
    """Provider quota (e.g. free-tier requests per day) is used up: stop and resume later."""


class LLMClient(ABC):
    provider: str
    model_id: str

    @abstractmethod
    def complete(self, request: LLMRequest) -> LLMResponse:
        """Single synchronous call. Tools / web search must be disabled."""

    @abstractmethod
    def count_tokens(self, request: LLMRequest) -> int:
        """Input token count used by the pre-run cost estimator."""
