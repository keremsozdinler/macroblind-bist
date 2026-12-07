"""Event study: per-stock sensitivity (β) of event-window returns to macro surprises.

For each stock i and event e with surprise s_e:
    r_{i,e} = a_i + β_i · s_e + ε_{i,e}
estimated by OLS (HC1 standard errors) with an event-bootstrap 95% CI for β_i.
Returns are close(t-1) -> close(t+h-1) for a window of h trading days on BIST.
Market-adjusted returns (r_i - r_XU100) are reported as well; they shift every β by the same
event-level amount, so the cross-sectional ranking used for Magnitude Alignment is robust.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class BetaResult:
    ticker: str
    window: int
    adjusted: bool
    n_events: int
    beta: float
    se_hc1: float
    t_stat: float
    ci_low: float
    ci_high: float
    r2: float


def simple_returns(prices: pd.DataFrame) -> pd.DataFrame:
    return prices.sort_index().pct_change(fill_method=None)


def align_event_dates(dates: pd.Series, trading_days: pd.DatetimeIndex) -> pd.Series:
    """Map each event date to the first trading day on or after it (NaT if beyond sample)."""
    td = trading_days.sort_values()
    pos = td.searchsorted(pd.to_datetime(dates).values)
    out = [td[p] if p < len(td) else pd.NaT for p in pos]
    return pd.Series(out, index=dates.index)


def window_returns(prices: pd.DataFrame, event_days: pd.Series, h: int) -> pd.DataFrame:
    """Cumulative return from close(t-1) to close(t+h-1) for each event day t (rows=events)."""
    px = prices.sort_index()
    idx = px.index
    rows = {}
    for eid, d in event_days.items():
        if pd.isna(d) or d not in idx:
            continue
        p = idx.get_loc(d)
        if p == 0 or p + h - 1 >= len(idx):
            continue
        rows[eid] = px.iloc[p + h - 1] / px.iloc[p - 1] - 1
    return pd.DataFrame(rows).T


def ols_beta(y: np.ndarray, x: np.ndarray) -> tuple[float, float, float]:
    """Slope, HC1 standard error and R² of y = a + b x."""
    n = len(y)
    X = np.column_stack([np.ones(n), x])
    xtx_inv = np.linalg.inv(X.T @ X)
    coef = xtx_inv @ X.T @ y
    resid = y - X @ coef
    meat = X.T @ (X * (resid**2)[:, None])
    cov = xtx_inv @ meat @ xtx_inv * n / max(n - 2, 1)
    ss_tot = ((y - y.mean()) ** 2).sum()
    r2 = 1 - (resid**2).sum() / ss_tot if ss_tot > 0 else float("nan")
    return float(coef[1]), float(np.sqrt(cov[1, 1])), float(r2)


def bootstrap_beta_ci(
    y: np.ndarray, x: np.ndarray, reps: int, rng: np.random.Generator
) -> tuple[float, float]:
    n = len(y)
    betas = []
    for _ in range(reps):
        i = rng.integers(0, n, n)
        if np.ptp(x[i]) == 0:
            continue
        betas.append(ols_beta(y[i], x[i])[0])
    if not betas:
        return float("nan"), float("nan")
    lo, hi = np.percentile(betas, [2.5, 97.5])
    return float(lo), float(hi)


def estimate_betas(
    returns_by_event: pd.DataFrame,
    surprise: pd.Series,
    window: int,
    adjusted: bool,
    bootstrap_reps: int = 2000,
    seed: int = 0,
    min_events: int = 8,
) -> list[BetaResult]:
    """returns_by_event: rows=events, cols=tickers; surprise: indexed by the same events."""
    rng = np.random.default_rng(seed)
    out = []
    for t in returns_by_event.columns:
        df = pd.concat([returns_by_event[t], surprise], axis=1, keys=["r", "s"]).dropna()
        if len(df) < min_events or df["s"].nunique() < 2:
            continue
        y, x = df["r"].to_numpy(float), df["s"].to_numpy(float)
        b, se, r2 = ols_beta(y, x)
        lo, hi = bootstrap_beta_ci(y, x, bootstrap_reps, rng)
        out.append(
            BetaResult(t, window, adjusted, len(df), b, se, b / se if se else np.nan, lo, hi, r2)
        )
    return out


def fx_events(usdtry: pd.Series, trading_days: pd.DatetimeIndex, threshold_pct: float) -> pd.Series:
    """Daily USD/TRY % changes on BIST trading days with |change| >= threshold (in %)."""
    fx = usdtry.dropna().sort_index()
    fx = fx[fx.index.isin(trading_days)]
    chg = 100 * fx.pct_change(fill_method=None).dropna()
    ev = chg[chg.abs() >= threshold_pct]
    ev.index.name = "date"
    return ev
