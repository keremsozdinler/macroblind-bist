from datetime import date

import pandas as pd
import pytest

from macroblind.data.cards import CompanyCard, build_card, fx_note, short_description
from macroblind.data.items import INDUSTRIAL_ITEMS
from macroblind.data.ppk import parse_repo_table

COLS = ["2024/9", "2024/12", "2025/9", "2025/12", "2026/3", "2026/6", "2026/9"]


def _fin(values: dict[str, list[float]]) -> pd.DataFrame:
    rows = []
    for field, code in INDUSTRIAL_ITEMS.items():
        vals = values.get(field, [0.0] * len(COLS))
        rows.append(
            {
                "FINANCIAL_ITEM_CODE": code,
                "FINANCIAL_ITEM_NAME_EN": field,
                **dict(zip(COLS, vals, strict=True)),
            }
        )
    return pd.DataFrame(rows)


def _card(**overrides) -> CompanyCard:
    b = 1e9
    fin = _fin(
        {
            # YTD flows: FY2025 = 100, 9M2025 = 70, 9M2026 = 90 -> TTM = 120
            "revenue": [70 * b, 100 * b, 70 * b, 100 * b, 30 * b, 60 * b, 90 * b],
            "net_income_parent": [7 * b, 10 * b, 7 * b, 10 * b, 3 * b, 6 * b, 9 * b],
            "operating_profit": [14 * b, 20 * b, 14 * b, 20 * b, 6 * b, 12 * b, 18 * b],
            "d_and_a": [3 * b, 4 * b, 3 * b, 4 * b, 1 * b, 2 * b, 3 * b],  # TTM 4
            "domestic_sales": [0, 0, 21 * b, 30 * b, 9 * b, 18 * b, 27 * b],  # TTM 36
            "export_sales": [0, 0, 49 * b, 70 * b, 21 * b, 42 * b, 63 * b],  # TTM 84
            "st_financial_debt": [0] * 6 + [30 * b],
            "lt_financial_debt": [0] * 6 + [20 * b],
            "cash": [0] * 6 + [10 * b],
            "equity_parent": [0] * 6 + [100 * b],
            "share_capital": [0] * 6 + [1 * b],
            "net_fx_position": [0] * 6 + [-40 * b],
        }
    )
    kw = dict(
        ticker="TEST",
        sector="auto_durables_exporters",
        layout="industrial",
        snapshot=date(2026, 12, 4),
        fin=fin,
        fin_group="1",
        price_close=100.0,
        price_date=date(2026, 12, 4),
        info={"longName": "Test A.S.", "longBusinessSummary": "One. Two. Three. Four."},
    )
    kw.update(overrides)
    return build_card(**kw)


def test_ttm_and_ratios():
    c = _card()
    ttm = next(p for p in c.financials if p.period == "TTM").values
    assert ttm["revenue"] == pytest.approx(120_000.0)
    assert ttm["net_income_parent"] == pytest.approx(12_000.0)
    assert c.market_cap_mn == pytest.approx(100_000.0)  # 100 TRY * 1bn shares
    assert c.ratios["pe_ttm"] == pytest.approx(8.3, abs=0.05)  # 100bn / 12bn
    assert c.ratios["pb"] == pytest.approx(1.0)
    assert c.ratios["eps_ttm_try"] == pytest.approx(12.0)
    # EBITDA TTM = 24 + 4 = 28; net debt = 50 - 10 = 40 -> 1.43
    assert c.ratios["net_debt_to_ebitda_ttm"] == pytest.approx(1.43)
    assert c.export_share_pct == pytest.approx(70.0)
    assert "net short FX" in c.fx_position_note
    assert [p.period for p in c.financials][:2] == ["FY2024", "FY2025"]
    assert "9M2026" in [p.period for p in c.financials]


def test_snapshot_cutoff_excludes_later_periods():
    c = _card(snapshot=date(2026, 7, 15))
    latest = next(p.period for p in c.financials if p.period.startswith("LATEST"))
    assert latest == "LATEST (6M2026)"


def test_missing_price_reported():
    c = _card(price_close=None)
    assert c.ratios["pe_ttm"] is None
    assert "price" in c.missing_fields


def test_description_trimmed_to_three_sentences():
    assert short_description("One. Two. Three. Four.") == "One. Two. Three."
    assert short_description(None) is None


def test_fx_note_balanced():
    assert "roughly balanced" in fx_note(5e9, 100e9)


def test_all_cards_on_disk_match_schema():
    from macroblind.config import all_tickers, load_config
    from macroblind.data.cards import CARDS_DIR, load_card

    universe = load_config("universe")
    if not any(CARDS_DIR.glob("*.json")):
        pytest.skip("company cards not built yet (run `python -m macroblind data`)")
    snapshot = date.fromisoformat(str(universe["snapshot_date"]))
    for t in all_tickers(universe):
        card = load_card(t)  # raises if the JSON does not match the schema
        assert card.snapshot_date == snapshot
        assert card.price["close_try"] and card.market_cap_mn


def test_parse_repo_table():
    html = """<table><tr><td>DATE</td><td>Borrowing</td><td>Lending</td></tr>
    <tr><td>21.01.2011</td><td>-</td><td>6.25</td></tr>
    <tr><td>20.05.2010</td><td>-</td><td>7.00</td></tr></table>"""
    df = parse_repo_table(html)
    assert list(df["policy_rate_pct"]) == [7.0, 6.25]
    assert int(df["change_bp"].iloc[1]) == -75
