"""Phase 1 pipeline: download raw data and write all company cards + a missing-field report."""

from __future__ import annotations

from datetime import date

import pandas as pd

from macroblind.config import all_tickers, load_config, ticker_sector
from macroblind.data.cards import CARDS_DIR, build_card, write_card
from macroblind.data.fetch import fetch_financials, fetch_info, fetch_prices
from macroblind.data.items import layout_for_sector


def price_on(prices: pd.DataFrame, ticker: str, snapshot: date) -> tuple[float | None, date | None]:
    """Last unadjusted close on or before the snapshot date."""
    try:
        s = prices[("Close", ticker)].dropna()
    except KeyError:
        return None, None
    s = s[s.index.date <= snapshot]
    if s.empty:
        return None, None
    return float(s.iloc[-1]), s.index[-1].date()


def build_all(
    tickers: list[str] | None = None, snapshot: date | None = None, refresh: bool = False
) -> list[dict]:
    universe = load_config("universe")
    sectors = ticker_sector(universe)
    tickers = tickers or all_tickers(universe)
    if snapshot is None:
        if not universe.get("snapshot_date"):
            raise ValueError("Set snapshot_date in config/universe.yaml or pass --snapshot.")
        snapshot = date.fromisoformat(str(universe["snapshot_date"]))

    prices = fetch_prices(all_tickers(universe), refresh=refresh)
    summary: list[dict] = []
    for t in tickers:
        layout = layout_for_sector(sectors[t])
        row: dict = {"ticker": t, "layout": layout}
        try:
            fin, group = fetch_financials(t, layout, refresh=refresh)
            close, pdate = price_on(prices, t, snapshot)
            card = build_card(
                ticker=t,
                sector=sectors[t],
                layout=layout,
                snapshot=snapshot,
                fin=fin,
                fin_group=group,
                price_close=close,
                price_date=pdate,
                info=fetch_info(t, refresh=refresh),
            )
            write_card(card)
            row.update(
                ok=True,
                latest_period=next(
                    p.period for p in reversed(card.financials) if p.period.startswith("LATEST")
                ),
                missing=card.missing_fields,
                not_meaningful=card.not_meaningful,
                notes=[n for n in card.notes if "differs" in n],
            )
        except Exception as e:  # noqa: BLE001 — report and continue
            row.update(ok=False, error=str(e), missing=[], not_meaningful=[], notes=[])
        summary.append(row)
    write_report(summary, snapshot)
    return summary


def write_report(summary: list[dict], snapshot: date) -> None:
    lines = [
        "# Company card build report",
        "",
        f"Snapshot date: **{snapshot.isoformat()}**  ",
        f"Cards OK: **{sum(r['ok'] for r in summary)} / {len(summary)}**",
        "",
        "| Ticker | Layout | Latest period | Missing (no data) | Not meaningful | Warnings |",
        "|---|---|---|---|---|---|",
    ]
    for r in summary:
        if not r["ok"]:
            lines.append(f"| {r['ticker']} | {r['layout']} | ERROR | {r['error']} | | |")
            continue
        lines.append(
            f"| {r['ticker']} | {r['layout']} | {r['latest_period']} | "
            f"{', '.join(r['missing']) or '—'} | {', '.join(r['not_meaningful']) or '—'} | "
            f"{' '.join(r['notes']) or '—'} |"
        )
    lines += [
        "",
        "Not meaningful = value exists conceptually but is undefined for this company "
        "(e.g. P/E with negative TTM earnings, net debt/EBITDA for banks).",
    ]
    (CARDS_DIR / "_build_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
