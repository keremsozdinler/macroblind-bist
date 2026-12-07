"""Company-card schema and builder (SPEC §5).

A card is the fixed company information given to the model. All cards are pinned to the
same snapshot date. Amounts are in TRY millions unless stated otherwise.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date
from pathlib import Path
from typing import Any, Literal

import pandas as pd
from pydantic import BaseModel, Field

from macroblind.config import PROJECT_ROOT
from macroblind.data.items import STOCK_ITEMS, items_for_layout

CARDS_DIR = PROJECT_ROOT / "data" / "company_cards"
MN = 1e6
FX_BALANCED_PCT = 10.0  # |net FX position| / parent equity below this -> "roughly balanced"
SHARES_MISMATCH_PCT = 5.0
MAX_DESCRIPTION_SENTENCES = 3

SECTOR_LABELS = {
    "banks": "Banking",
    "holdings": "Diversified holding",
    "auto_durables_exporters": "Automotive / consumer durables (exporter)",
    "airlines": "Airlines",
    "iron_steel": "Iron & steel",
    "food_retail": "Food retail",
    "energy_refining": "Energy / refining",
    "telecom": "Telecommunications",
    "defense": "Defense electronics",
    "glass_chemicals": "Glass / chemicals",
    "food_beverage": "Food & beverage",
    "cement": "Cement",
    "reit": "Real estate investment trust",
}


class PeriodFinancials(BaseModel):
    period: str  # e.g. FY2024, 9M2026, TTM, LATEST
    values: dict[str, float | None]


class CompanyCard(BaseModel):
    ticker: str
    name: str | None
    sector: str
    sector_label: str
    statement_layout: Literal["industrial", "bank"]
    snapshot_date: date
    currency: Literal["TRY"] = "TRY"
    units: str = "TRY millions unless stated otherwise"
    description: str | None
    price: dict[str, Any]  # {"date": ..., "close_try": ...}
    shares_outstanding_mn: float | None
    market_cap_mn: float | None
    financials: list[PeriodFinancials]  # annual FYs, latest YTD, TTM (flows), LATEST (stocks)
    ratios: dict[str, float | None]
    fx_position_note: str | None
    export_share_pct: float | None
    notes: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)  # data not available
    not_meaningful: list[str] = Field(default_factory=list)  # e.g. P/E with negative earnings
    sources: dict[str, str]


# ------------------------------------------------------------------------- helpers
def _num(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def _period_cols(df: pd.DataFrame, cutoff: date | None = None) -> list[str]:
    cols = [c for c in df.columns if re.fullmatch(r"\d{4}/\d{1,2}", str(c))]
    cols.sort(key=lambda c: (int(c.split("/")[0]), int(c.split("/")[1])))
    if cutoff is not None:
        cols = [c for c in cols if date(int(c.split("/")[0]), int(c.split("/")[1]), 1) <= cutoff]
    return cols


def _row_values(df: pd.DataFrame, code: str) -> dict[str, float | None] | None:
    rows = df[df["FINANCIAL_ITEM_CODE"].astype(str) == code]
    if rows.empty:
        return None
    row = rows.iloc[0]
    return {c: _num(row[c]) for c in _period_cols(df)}


def _label(col: str) -> str:
    y, m = col.split("/")
    return f"FY{y}" if m == "12" else f"{int(m)}M{y}"


def _mn(v: float | None) -> float | None:
    return None if v is None else round(v / MN, 1)


def _ratio(a: float | None, b: float | None, digits: int = 2) -> float | None:
    if a is None or b is None or b == 0:
        return None
    return round(a / b, digits)


def short_description(summary: str | None) -> str | None:
    """First (up to) 3 sentences of the business summary."""
    if not summary:
        return None
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", summary.strip())
    return " ".join(sentences[:MAX_DESCRIPTION_SENTENCES]).strip()


def fx_note(net_fx: float | None, equity: float | None) -> str | None:
    if net_fx is None:
        return None
    if not equity:
        return f"Net FX position {net_fx / MN:,.0f} mn TRY."
    pct = 100 * net_fx / equity
    if abs(pct) < FX_BALANCED_PCT:
        stance = "roughly balanced FX position"
    elif pct < 0:
        stance = "net short FX (FX liabilities exceed FX assets)"
    else:
        stance = "net long FX (FX assets exceed FX liabilities)"
    return (
        f"Net FX position (incl. hedges) {net_fx / MN:,.0f} mn TRY "
        f"({pct:+.0f}% of parent equity): {stance}."
    )


# ------------------------------------------------------------------------ builder
def build_card(
    *,
    ticker: str,
    sector: str,
    layout: str,
    snapshot: date,
    fin: pd.DataFrame,
    fin_group: str,
    price_close: float | None,
    price_date: date | None,
    info: dict,
    n_years: int = 4,
) -> CompanyCard:
    items = items_for_layout(layout)
    notes: list[str] = []
    missing: list[str] = []
    not_meaningful: list[str] = []

    raw: dict[str, dict[str, float | None]] = {}
    for field, code in items.items():
        vals = _row_values(fin, code)
        if vals is None:
            missing.append(f"financials.{field} (item {code} not found)")
            vals = {}
        raw[field] = vals

    cols = _period_cols(fin, cutoff=snapshot)
    fy_cols = [c for c in cols if c.endswith("/12")][-n_years:]
    latest = cols[-1] if cols else None
    if latest is None:
        raise ValueError(f"{ticker}: no financial periods before snapshot")

    def val(field: str, col: str | None) -> float | None:
        return raw.get(field, {}).get(col) if col else None

    def ttm(field: str) -> float | None:
        if latest.endswith("/12"):
            return val(field, latest)
        y, m = latest.split("/")
        fy_prev, ytd_prev = f"{int(y) - 1}/12", f"{int(y) - 1}/{m}"
        parts = [val(field, latest), val(field, fy_prev), val(field, ytd_prev)]
        if any(p is None for p in parts):
            return None
        return parts[0] + parts[1] - parts[2]

    flow_fields = [f for f in items if f not in STOCK_ITEMS]
    stock_fields = [f for f in items if f in STOCK_ITEMS]

    periods: list[PeriodFinancials] = []
    for c in fy_cols:
        periods.append(
            PeriodFinancials(period=_label(c), values={f: _mn(val(f, c)) for f in items})
        )
    if not latest.endswith("/12"):
        periods.append(
            PeriodFinancials(period=_label(latest), values={f: _mn(val(f, latest)) for f in items})
        )
    ttm_vals = {f: ttm(f) for f in flow_fields}
    periods.append(PeriodFinancials(period="TTM", values={f: _mn(v) for f, v in ttm_vals.items()}))
    stock_vals = {f: val(f, latest) for f in stock_fields}
    periods.append(
        PeriodFinancials(
            period=f"LATEST ({_label(latest)})", values={f: _mn(v) for f, v in stock_vals.items()}
        )
    )

    # shares: BIST shares have 1 TRY nominal value -> paid-in capital (TRY) = share count
    shares = stock_vals.get("share_capital")
    yf_shares = _num(info.get("sharesOutstanding"))
    if shares and yf_shares:
        diff = 100 * abs(shares - yf_shares) / shares
        if diff > SHARES_MISMATCH_PCT:
            notes.append(
                f"Share count from paid-in capital ({shares / MN:,.0f} mn) differs from "
                f"yfinance ({yf_shares / MN:,.0f} mn) by {diff:.0f}%; check."
            )
    if not shares:
        shares = yf_shares
        if shares:
            notes.append("Share count taken from yfinance (paid-in capital missing).")

    mcap = price_close * shares if (price_close and shares) else None
    ni_ttm = ttm_vals.get("net_income_parent")
    equity_parent = (
        stock_vals.get("equity_parent")
        if layout == "industrial"
        else (stock_vals.get("equity_total") or 0) - (stock_vals.get("minority_interests") or 0)
        or None
    )

    ratios: dict[str, float | None] = {
        "pe_ttm": _ratio(mcap, ni_ttm, 1) if (ni_ttm and ni_ttm > 0) else None,
        "pb": _ratio(mcap, equity_parent, 2),
        "eps_ttm_try": _ratio(ni_ttm, shares, 2),
        "roe_ttm_pct": None
        if _ratio(ni_ttm, equity_parent, 4) is None
        else round(100 * ni_ttm / equity_parent, 1),
    }
    if ni_ttm is not None and ni_ttm <= 0:
        notes.append("TTM net income attributable to parent is negative: P/E not meaningful.")
        not_meaningful.append("ratios.pe_ttm")

    export_share = None
    fx_position_note = None
    if layout == "industrial":
        ebitda = (
            ttm_vals["operating_profit"] + ttm_vals["d_and_a"]
            if ttm_vals.get("operating_profit") is not None and ttm_vals.get("d_and_a") is not None
            else None
        )
        debt_parts = [stock_vals.get("st_financial_debt"), stock_vals.get("lt_financial_debt")]
        cash_parts = [stock_vals.get("cash"), stock_vals.get("st_financial_investments")]
        net_debt = (
            sum(debt_parts) - sum(p or 0 for p in cash_parts)
            if all(p is not None for p in debt_parts)
            else None
        )
        ratios["ebitda_ttm_mn"] = _mn(ebitda)
        ratios["net_debt_mn"] = _mn(net_debt)
        ratios["net_debt_to_ebitda_ttm"] = (
            _ratio(net_debt, ebitda, 2) if (ebitda and ebitda > 0) else None
        )
        if ebitda is not None and ebitda <= 0:
            notes.append("TTM EBITDA is non-positive: net debt/EBITDA not meaningful.")
            not_meaningful.append("ratios.net_debt_to_ebitda_ttm")
        dom, exp = ttm_vals.get("domestic_sales"), ttm_vals.get("export_sales")
        if dom is not None and exp is not None and (dom + exp) > 0:
            export_share = round(100 * exp / (dom + exp), 1)
        if sector == "holdings":
            notes.append(
                "Holding: consolidated statements include banking/financial subsidiaries; "
                "revenue covers non-financial net sales only and leverage ratios exclude "
                "financial-operations liabilities, so they are not comparable to operating "
                "companies."
            )
        fx_position_note = fx_note(stock_vals.get("net_fx_position"), equity_parent)
        notes.append("EBITDA = operating profit (incl. other operating income/expense) + D&A, TTM.")
        notes.append(
            "Turkish non-financial companies report under IAS 29 (hyperinflation accounting) "
            "from FY2023; periods may be in different measuring units, so year-on-year "
            "comparisons and TTM sums are approximate."
        )
    else:
        ratios["loans_to_deposits"] = _ratio(stock_vals.get("loans"), stock_vals.get("deposits"))
        ratios["net_debt_to_ebitda_ttm"] = None  # not meaningful for banks
        notes.append("Bank: net debt/EBITDA and FX-position line not applicable / not reported.")

    for k, v in ratios.items():
        key = f"ratios.{k}"
        if v is None and key not in not_meaningful:
            if layout == "bank" and k == "net_debt_to_ebitda_ttm":
                not_meaningful.append(key)
            else:
                missing.append(key)
    if layout == "industrial":
        if export_share is None:
            missing.append("export_share_pct (domestic/export sales split not reported)")
        if fx_position_note is None:
            missing.append("fx_position_note")
    description = short_description(info.get("longBusinessSummary"))
    if description is None:
        missing.append("description")
    name = info.get("longName") or info.get("shortName")
    if name is None:
        missing.append("name")
    if price_close is None:
        missing.append("price")

    return CompanyCard(
        ticker=ticker,
        name=name,
        sector=sector,
        sector_label=SECTOR_LABELS.get(sector, sector),
        statement_layout=layout,  # type: ignore[arg-type]
        snapshot_date=snapshot,
        description=description,
        price={
            "date": price_date.isoformat() if price_date else None,
            "close_try": None if price_close is None else round(price_close, 2),
        },
        shares_outstanding_mn=_mn(shares),
        market_cap_mn=_mn(mcap),
        financials=periods,
        ratios=ratios,
        fx_position_note=fx_position_note,
        export_share_pct=export_share,
        notes=notes,
        missing_fields=missing,
        not_meaningful=not_meaningful,
        sources={
            "financials": f"İş Yatırım MaliTablo (financialGroup={fin_group}) via isyatirimhisse",
            "price": "Yahoo Finance via yfinance (unadjusted close)",
            "description_name": "Yahoo Finance company profile via yfinance",
        },
    )


def write_card(card: CompanyCard, out_dir: Path = CARDS_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{card.ticker}.json"
    path.write_text(
        json.dumps(card.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return path


def load_card(ticker: str, cards_dir: Path = CARDS_DIR) -> CompanyCard:
    return CompanyCard.model_validate_json((cards_dir / f"{ticker}.json").read_text("utf-8"))
