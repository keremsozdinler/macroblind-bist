"""Token pricing, cost estimation and budget enforcement (SPEC §7)."""

from __future__ import annotations

from dataclasses import dataclass

from macroblind.config import load_config

# Fallback multipliers relative to the base input price when pricing.yaml leaves a cache
# price null (Anthropic: cache writes ~1.25x, cache reads ~0.1x). Used only for recording
# actual spend; estimates assume no cache discount (conservative).
CACHE_WRITE_MULT = 1.25
CACHE_READ_MULT = 0.10
CHARS_PER_TOKEN = 3.5  # rough offline input-token estimate when count_tokens is unavailable


class BudgetExceeded(RuntimeError):
    pass


@dataclass(frozen=True)
class Price:
    input: float
    output: float
    cache_write: float
    cache_read: float
    batch_discount: float


def price_for(model_id: str) -> Price:
    cfg = load_config("pricing")
    p = cfg["models"].get(model_id)
    if not p or p.get("input") is None or p.get("output") is None:
        raise KeyError(f"No input/output price for {model_id} in config/pricing.yaml")
    return Price(
        input=p["input"],
        output=p["output"],
        cache_write=p.get("cache_write_5m") or p["input"] * CACHE_WRITE_MULT,
        cache_read=p.get("cache_read") or p["input"] * CACHE_READ_MULT,
        batch_discount=cfg.get("batch_discount") or 1.0,
    )


def call_cost(
    model_id: str,
    input_tokens: int,
    output_tokens: int,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
    batch: bool = False,
) -> float:
    """USD cost of one call. `input_tokens` = uncached input tokens (as the API reports)."""
    p = price_for(model_id)
    usd = (
        input_tokens * p.input
        + output_tokens * p.output
        + cache_write_tokens * p.cache_write
        + cache_read_tokens * p.cache_read
    ) / 1e6
    return usd * (p.batch_discount if batch else 1.0)


@dataclass
class Estimate:
    model_id: str
    n_calls: int
    input_tokens: int
    output_tokens: int
    usd: float

    def __str__(self) -> str:
        return (
            f"Estimate for {self.model_id}: {self.n_calls} calls, "
            f"~{self.input_tokens:,} input + ~{self.output_tokens:,} output tokens "
            f"(incl. thinking) -> ~${self.usd:.2f} (no cache discount assumed)"
        )


def estimate(
    model_id: str, input_tokens_per_call: list[int], output_tokens_per_call: int, batch: bool
) -> Estimate:
    n = len(input_tokens_per_call)
    tin = sum(input_tokens_per_call)
    tout = n * output_tokens_per_call
    return Estimate(model_id, n, tin, tout, call_cost(model_id, tin, tout, batch=batch))


def check_budget(estimated_usd: float, spent_usd: float) -> None:
    b = load_config("budget")
    cap = float(b["total_usd_cap"])
    if spent_usd + estimated_usd > cap:
        raise BudgetExceeded(
            f"Budget cap ${cap:.2f} would be exceeded: spent ${spent_usd:.2f} + "
            f"estimated ${estimated_usd:.2f}."
        )
    per_run = b.get("per_run_usd_cap")
    if per_run is not None and estimated_usd > float(per_run):
        raise BudgetExceeded(f"Per-run cap ${per_run:.2f} exceeded by ${estimated_usd:.2f}.")
