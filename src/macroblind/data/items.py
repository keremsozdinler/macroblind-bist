"""Mapping from İş Yatırım MaliTablo item codes to card fields.

Two statement layouts exist on İş Yatırım:
- "industrial": XI_29 format (non-financial companies, holdings)
- "bank": UFRS / UFRS_K format (banks)

Income-statement and cash-flow items are cumulative year-to-date (3/6/9/12 months).
Item codes were checked against FROTO (XI_29) and AKBNK (UFRS) on 2026-12-06; the English
labels on İş Yatırım are sometimes wrong, so the codes are authoritative.
"""

from __future__ import annotations

INDUSTRIAL_ITEMS: dict[str, str] = {
    # balance sheet (point in time)
    "cash": "1AA",
    "st_financial_investments": "1AB",
    "total_assets": "1BL",
    "st_financial_debt": "2AA",
    "lt_financial_debt": "2BA",
    "equity_total": "2N",
    "equity_parent": "2O",
    "minority_interests": "2ODA",
    "share_capital": "2OA",
    # income statement (YTD flow)
    "revenue": "3C",
    "gross_profit": "3D",
    "operating_profit": "3DF",
    "pretax_profit": "3I",
    "net_income": "3L",
    "net_income_parent": "3Z",
    # footnotes / cash flow (YTD flow, except FX position)
    "d_and_a": "4B",
    "domestic_sales": "4BC",
    "export_sales": "4BD",
    "net_fx_position": "4BE",
    "capex": "4CAI",
    "free_cash_flow": "4CB",
}

BANK_ITEMS: dict[str, str] = {
    "total_assets": "1Z",
    "loans": "1AF",
    "deposits": "2A",
    "equity_total": "2O",
    "minority_interests": "2OVA",
    "share_capital": "2OA",
    "net_interest_income": "3C",
    "net_fees_commissions": "3CA",
    "total_operating_income": "3CE",
    "loan_loss_provisions": "3CF",
    "operating_expenses": "3CG",
    "pretax_profit": "3CL",
    "net_income": "3Z",
    "net_income_parent": "3ZA",
}

STOCK_ITEMS = {
    "cash",
    "st_financial_investments",
    "total_assets",
    "st_financial_debt",
    "lt_financial_debt",
    "equity_total",
    "equity_parent",
    "minority_interests",
    "share_capital",
    "net_fx_position",
    "loans",
    "deposits",
}

BANK_SECTORS = {"banks"}

# İş Yatırım financialGroup codes tried in order: '1'=XI_29, '2'=UFRS, '3'=UFRS_K
GROUP_PREFERENCE = {
    "bank": ["3", "2"],
    "industrial": ["1", "3", "2"],
}


def layout_for_sector(sector: str) -> str:
    return "bank" if sector in BANK_SECTORS else "industrial"


def items_for_layout(layout: str) -> dict[str, str]:
    return BANK_ITEMS if layout == "bank" else INDUSTRIAL_ITEMS
