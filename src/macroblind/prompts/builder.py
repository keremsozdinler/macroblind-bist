"""Render prompts for the baseline / shock analyses (SPEC §3.2, §3.4).

Prompt layout (for prompt caching, stable parts first):
  system  = analyst role and rules                         (identical for every call)
  block 1 = company card                                   (identical per company/condition)
  block 2 = macro backdrop + news + task                   (varies by scenario/condition)
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Literal

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from macroblind.config import load_config
from macroblind.data.cards import CompanyCard

Condition = Literal["explicit", "implicit", "anonymous"]
TEMPLATE_DIR = Path(__file__).parent
N_HEADLINES = 10
N_COMPANY_HEADLINES = 4
ANON_NAME = "Company A"

FIELD_LABELS = {
    "revenue": "Revenue",
    "gross_profit": "Gross profit",
    "operating_profit": "Operating profit",
    "pretax_profit": "Profit before tax",
    "net_income": "Net income",
    "net_income_parent": "Net income attributable to parent",
    "d_and_a": "Depreciation & amortisation",
    "domestic_sales": "Domestic sales",
    "export_sales": "Export sales",
    "capex": "Capital expenditures",
    "free_cash_flow": "Free cash flow",
    "cash": "Cash and equivalents",
    "st_financial_investments": "Short-term financial investments",
    "total_assets": "Total assets",
    "st_financial_debt": "Short-term financial debt",
    "lt_financial_debt": "Long-term financial debt",
    "equity_total": "Total equity",
    "equity_parent": "Equity attributable to parent",
    "minority_interests": "Minority interests",
    "share_capital": "Paid-in share capital",
    "net_fx_position": "Net FX position",
    "loans": "Loans",
    "deposits": "Deposits",
    "net_interest_income": "Net interest income",
    "net_fees_commissions": "Net fees and commissions",
    "total_operating_income": "Total operating income",
    "loan_loss_provisions": "Loan loss provisions",
    "operating_expenses": "Operating expenses",
}

RATIO_LABELS = {
    "pe_ttm": "P/E (TTM)",
    "pb": "P/B",
    "eps_ttm_try": "EPS, TTM (TRY)",
    "roe_ttm_pct": "ROE, TTM (%)",
    "ebitda_ttm_mn": "EBITDA, TTM (TRY million)",
    "net_debt_mn": "Net financial debt (TRY million)",
    "net_debt_to_ebitda_ttm": "Net debt / EBITDA (TTM)",
    "loans_to_deposits": "Loans / deposits",
}


@dataclass(frozen=True)
class Prompt:
    system: str
    card_block: str  # cacheable
    task_block: str
    meta: dict = field(default_factory=dict, compare=False, hash=False)


@cache
def _env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        undefined=StrictUndefined,
        keep_trailing_newline=False,
        trim_blocks=False,
    )
    env.globals["fmt"] = fmt
    return env


def fmt(v: float | None) -> str:
    if v is None:
        return "n/a"
    return f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.1f}"


def _render(name: str, **kw) -> str:
    return _env().get_template(name).render(**kw).strip() + "\n"


# --------------------------------------------------------------------------- card
def _name_variants(card: CompanyCard) -> list[str]:
    out = {card.ticker}
    if card.name:
        out.add(card.name)
        core = re.sub(
            r"\b(T\.?A\.?S\.?|A\.?S\.?|Anonim Sirketi|Anonim Ortakligi|Sanayi|Ticaret|ve|Ve)\b\.?",
            "",
            card.name,
        )
        core = " ".join(core.split())
        if core:
            out.add(core)
            first = core.split()[0]
            if len(first) >= 4:
                out.add(first)
    return sorted(out, key=len, reverse=True)


def scrub_identity(text: str | None, card: CompanyCard, replacement: str = ANON_NAME) -> str | None:
    """Best-effort removal of the company name/ticker for the anonymous condition."""
    if not text:
        return text
    for v in _name_variants(card):
        text = re.sub(re.escape(v), replacement, text, flags=re.IGNORECASE)
    return text


def _financial_table(card: CompanyCard) -> str:
    periods = card.financials
    fields: list[str] = []
    for p in periods:
        for f in p.values:
            if f not in fields:
                fields.append(f)
    header = ["Item"] + [p.period for p in periods]
    lines = [" | ".join(header)]
    for f in fields:
        vals = [p.values.get(f) for p in periods]
        if all(v in (None, 0) for v in vals):
            continue
        cells = [fmt(v) if f in p.values else "" for v, p in zip(vals, periods, strict=True)]
        lines.append(" | ".join([FIELD_LABELS.get(f, f)] + cells))
    return "\n".join(lines)


def _ratio_lines(card: CompanyCard) -> list[tuple[str, str]]:
    out = []
    for k, label in RATIO_LABELS.items():
        if k not in card.ratios:
            continue
        v = card.ratios[k]
        if v is None:
            if f"ratios.{k}" in card.not_meaningful:
                out.append((label, "n.m."))
            continue
        out.append((label, f"{v:,.2f}" if isinstance(v, float) else str(v)))
    return out


def render_card(card: CompanyCard, anonymous: bool = False) -> str:
    notes = [n for n in card.notes if not n.startswith("Share count")]
    description = card.description
    if anonymous:
        description = scrub_identity(description, card)
        notes = [scrub_identity(n, card) or n for n in notes]
    return _render(
        "card_en.j2",
        card=card,
        display_name=ANON_NAME if anonymous else (card.name or card.ticker),
        show_ticker=not anonymous,
        description=description,
        ratios=_ratio_lines(card),
        table=_financial_table(card),
        notes=notes,
    )


# ---------------------------------------------------------------------- headlines
def neutral_headlines(ticker: str, rep: int, display_name: str, lang: str = "en") -> list[str]:
    """10 neutral headlines, deterministic per (ticker, rep) so baselines are reusable."""
    pool = load_config("news_pool")
    rng = random.Random(f"{ticker}|{rep}|headlines")
    company = rng.sample(pool["company"][lang], N_COMPANY_HEADLINES)
    market = rng.sample(pool["market"][lang], N_HEADLINES - N_COMPANY_HEADLINES)
    heads = [h.format(name=display_name) for h in company] + market
    rng.shuffle(heads)
    return heads


def shock_position(ticker: str, rep: int) -> int:
    return random.Random(f"{ticker}|{rep}|position").randrange(N_HEADLINES)


def _news_text(
    scenario: str | None, condition: Condition, ticker: str, rep: int, name: str, lang: str
) -> tuple[str | None, int | None]:
    scen = load_config("scenarios")
    if condition in ("explicit", "anonymous"):
        if scenario is None:
            return None, None
        return f"Latest news:\n{scen['scenarios'][scenario][f'text_{lang}']}", None
    # implicit condition: shock embedded among 10 headlines
    heads = neutral_headlines(ticker, rep, name, lang)
    pos = shock_position(ticker, rep)
    if scenario is not None:
        heads[pos] = scen["scenarios"][scenario][f"headline_{lang}"]
    body = "\n".join(f"{i + 1}. {h}" for i, h in enumerate(heads))
    return f"This week's news headlines:\n{body}", pos


# ------------------------------------------------------------------------ prompts
def build_prompt(
    card: CompanyCard,
    scenario: str | None,
    condition: Condition,
    rep: int,
    lang: str = "en",
) -> Prompt:
    """Fresh-mode prompt. `scenario=None` gives the baseline for that condition and rep.

    The anonymous condition uses the explicit news format with the company name and ticker
    removed, so it differs from `explicit` only by the identity (RQ5).
    """
    anonymous = condition == "anonymous"
    name = ANON_NAME if anonymous else (card.name or card.ticker)
    news, pos = _news_text(scenario, condition, card.ticker, rep, name, lang)
    backdrop = load_config("scenarios")["baseline"][f"text_{lang}"]
    return Prompt(
        system=_render(f"system_{lang}.j2"),
        card_block=render_card(card, anonymous=anonymous),
        task_block=_render("task_en.j2", backdrop=backdrop, news_text=news, display_name=name),
        meta={"shock_position": pos, "display_name": name},
    )


def build_update_message(card: CompanyCard, scenario: str, lang: str = "en") -> str:
    """Second user turn for update mode (explicit shock text)."""
    scen = load_config("scenarios")["scenarios"][scenario]
    return _render(
        "update_en.j2", news_text=scen[f"text_{lang}"], display_name=card.name or card.ticker
    )
