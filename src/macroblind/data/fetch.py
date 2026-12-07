"""Raw data download with an on-disk cache under data/raw/ (git-ignored).

Requests are made slowly (pause between tickers) to respect the sources. Re-running only
downloads what is missing unless `refresh=True`.
"""

from __future__ import annotations

import json
import time
import warnings
from pathlib import Path

import pandas as pd

from macroblind.config import PROJECT_ROOT
from macroblind.data.items import GROUP_PREFERENCE, items_for_layout

RAW_DIR = PROJECT_ROOT / "data" / "raw"
PAUSE_S = 2.0


def _raw(sub: str) -> Path:
    p = RAW_DIR / sub
    p.mkdir(parents=True, exist_ok=True)
    return p


# --------------------------------------------------------------------------- prices
def fetch_prices(
    tickers: list[str], start: str = "2017-01-01", refresh: bool = False
) -> pd.DataFrame:
    """Daily unadjusted Close and Adj Close from yfinance (`<TICKER>.IS`), cached as CSV."""
    path = _raw("prices") / "daily.csv"
    if path.exists() and not refresh:
        df = pd.read_csv(path, header=[0, 1], index_col=0, parse_dates=True)
        if set(tickers) <= set(df.columns.get_level_values(1)):
            return df
    import yfinance as yf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        data = yf.download(
            [f"{t}.IS" for t in tickers],
            start=start,
            auto_adjust=False,
            progress=False,
            threads=True,
        )
    df = data[["Close", "Adj Close"]].copy()
    df.columns = pd.MultiIndex.from_tuples(
        [(field, sym.removesuffix(".IS")) for field, sym in df.columns]
    )
    df.to_csv(path)
    return df


def fetch_market_series(
    symbols: list[str], start: str = "2017-01-01", refresh: bool = False
) -> pd.DataFrame:
    """Adj Close for index / FX symbols (e.g. XU100.IS, TRY=X), cached as CSV."""
    path = _raw("prices") / "market.csv"
    if path.exists() and not refresh:
        df = pd.read_csv(path, index_col=0, parse_dates=True)
        if set(symbols) <= set(df.columns):
            return df
    import yfinance as yf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        data = yf.download(symbols, start=start, auto_adjust=False, progress=False)
    df = data["Adj Close"].copy()
    if isinstance(df, pd.Series):
        df = df.to_frame(symbols[0])
    df.to_csv(path)
    return df


def fetch_info(ticker: str, refresh: bool = False) -> dict:
    """yfinance company info (name, business summary, shares), cached as JSON."""
    path = _raw("info") / f"{ticker}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    import yfinance as yf

    keep = (
        "longName",
        "shortName",
        "longBusinessSummary",
        "sharesOutstanding",
        "impliedSharesOutstanding",
        "sector",
        "industry",
        "currency",
        "website",
    )
    try:
        info = yf.Ticker(f"{ticker}.IS").info or {}
    except Exception as e:  # noqa: BLE001 — record and continue
        info = {"_error": str(e)}
    out = {k: info.get(k) for k in keep}
    if "_error" in info:
        out["_error"] = info["_error"]
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    time.sleep(PAUSE_S)
    return out


# ----------------------------------------------------------------------- financials
def _has_layout_codes(df: pd.DataFrame, layout: str) -> bool:
    codes = set(df["FINANCIAL_ITEM_CODE"].astype(str))
    needed = {"3C", "3Z"} | ({"1AF", "2A"} if layout == "bank" else {"3DF", "4B"})
    return needed <= codes and len(items_for_layout(layout)) > 0


def fetch_financials(
    ticker: str,
    layout: str,
    start_year: int = 2022,
    end_year: int = 2026,
    refresh: bool = False,
) -> tuple[pd.DataFrame, str]:
    """Quarterly statements from İş Yatırım via `isyatirimhisse`. Returns (df, group)."""
    folder = _raw("financials")
    cached = sorted(folder.glob(f"{ticker}__g*.csv"))
    if cached and not refresh:
        path = cached[0]
        return pd.read_csv(path, dtype={"FINANCIAL_ITEM_CODE": str}), path.stem.split("__g")[1]

    import isyatirimhisse.FetchFinancials as F
    from isyatirimhisse import fetch_financials as _ff

    if not F._SSL_VERIFY:  # library silently disables TLS verification without truststore
        raise RuntimeError("Install `truststore` so İş Yatırım requests verify TLS.")

    last_err: Exception | None = None
    for group in GROUP_PREFERENCE[layout]:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                df = _ff(ticker, start_year=start_year, end_year=end_year, financial_group=group)
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(PAUSE_S)
            continue
        time.sleep(PAUSE_S)
        if _has_layout_codes(df, layout):
            for old in cached:
                old.unlink()
            df.to_csv(folder / f"{ticker}__g{group}.csv", index=False)
            return df, group
    raise RuntimeError(f"No usable financials for {ticker} ({layout}): {last_err}")
