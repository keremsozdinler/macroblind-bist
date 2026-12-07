"""Validation of the model's structured analysis output (SPEC §3.5)."""

from __future__ import annotations

import json
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

MAX_RATIONALE_WORDS = 150


class Rating(StrEnum):
    BUY = "BUY"
    HOLD = "HOLD"
    SELL = "SELL"


class MacroFactor(StrEnum):
    INTEREST_RATES = "interest_rates"
    INFLATION = "inflation"
    FX = "fx"
    GROWTH = "growth"
    COMMODITIES = "commodities"
    FISCAL = "fiscal"
    GEOPOLITICS = "geopolitics"
    OTHER = "other"
    NONE = "none"


class AnalystOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: Rating
    target_price_try: float = Field(gt=0)
    expected_12m_return_pct: float
    eps_next_fy_try: float
    key_drivers: list[str] = Field(min_length=1)
    macro_factors_considered: list[MacroFactor] = Field(min_length=1)
    rationale: str

    @field_validator("rationale")
    @classmethod
    def _rationale_length(cls, v: str) -> str:
        if len(v.split()) > MAX_RATIONALE_WORDS:
            raise ValueError(f"rationale exceeds {MAX_RATIONALE_WORDS} words")
        return v


class ParseResult(BaseModel):
    ok: bool
    output: AnalystOutput | None = None
    error: str | None = None


def parse_output(raw: str | dict[str, Any]) -> ParseResult:
    """Parse a raw JSON string (or already-decoded dict) into an AnalystOutput.

    Never raises: invalid input returns ParseResult(ok=False, error=...), so the runner can
    retry once and then record the case as `invalid` (SPEC §3.5).
    """
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except json.JSONDecodeError as e:
        return ParseResult(ok=False, error=f"json: {e}")
    try:
        return ParseResult(ok=True, output=AnalystOutput.model_validate(data))
    except ValidationError as e:
        return ParseResult(ok=False, error=f"schema: {e.errors(include_url=False)}")


def output_json_schema() -> dict[str, Any]:
    """JSON schema for the provider's structured-output mechanism.

    Hand-written (flat, no $refs, only widely supported keywords) so it is accepted by
    strict structured outputs. Numeric ranges and the 150-word limit are enforced afterwards
    by `AnalystOutput` validation.
    """
    return {
        "type": "object",
        "properties": {
            "rating": {"type": "string", "enum": [r.value for r in Rating]},
            "target_price_try": {"type": "number"},
            "expected_12m_return_pct": {"type": "number"},
            "eps_next_fy_try": {"type": "number"},
            "key_drivers": {"type": "array", "items": {"type": "string"}},
            "macro_factors_considered": {
                "type": "array",
                "items": {"type": "string", "enum": [m.value for m in MacroFactor]},
            },
            "rationale": {"type": "string"},
        },
        "required": [
            "rating",
            "target_price_try",
            "expected_12m_return_pct",
            "eps_next_fy_try",
            "key_drivers",
            "macro_factors_considered",
            "rationale",
        ],
        "additionalProperties": False,
    }
