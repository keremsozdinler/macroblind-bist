"""Model alias -> client factory, driven by config/models.yaml."""

from __future__ import annotations

from macroblind.config import load_config
from macroblind.llm.base import LLMClient


def model_entry(alias: str) -> dict:
    models = load_config("models")["models"]
    if alias not in models:
        raise KeyError(f"Unknown model alias '{alias}'. Known: {', '.join(models)}")
    return models[alias]


def make_client(alias: str) -> LLMClient:
    entry = model_entry(alias)
    provider = entry["provider"]
    if provider == "google":
        from macroblind.llm.gemini_client import GeminiClient

        return GeminiClient(entry["model_id"], rpm=entry.get("rpm"))
    if provider == "anthropic":
        from macroblind.llm.anthropic_client import AnthropicClient

        return AnthropicClient(entry["model_id"])
    raise NotImplementedError(f"Provider '{provider}' has no adapter yet (add one in llm/).")


def effort_for(alias: str) -> str | None:
    """Per-model effort override (key present, even if null) or the global default."""
    entry = model_entry(alias)
    if "effort" in entry:
        return entry["effort"]
    return load_config("models")["request"].get("effort")
