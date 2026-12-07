"""Benchmark metrics (SPEC §3.7) with ticker-clustered bootstrap 95% CIs."""

from __future__ import annotations

import json
import re
from collections.abc import Callable

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from macroblind.config import load_config, ticker_sector

RATING_SCORE = {"SELL": -1, "HOLD": 0, "BUY": 1}
BLIND_THRESHOLD_PCT = 1.0  # |Δ target| below this (and rating unchanged) = macro-blind
PLACEBO_THRESHOLD_PCT = 3.0  # |Δ target| above this on P0 = overreaction
ZERO_BAND_PCT = 1.0  # |Δ| below this counts as sign "0" for Direction Accuracy
SCENARIO_CHANNEL = {
    "S1": "interest_rates",
    "S2": "interest_rates",
    "S3": "interest_rates",
    "S4": "inflation",
    "S5": "inflation",
    "S6": "fx",
    "S7": "fx",
}
CHANNEL_KEYWORDS = {
    "interest_rates": r"\b(interest rate|policy rate|rate hike|rate cut|hike|cut|monetary|"
    r"tightening|easing|cbrt|central bank|repo|funding cost|cost of (capital|equity))",
    "inflation": r"\b(inflation|cpi|disinflation|price level|prices rose)",
    "fx": r"\b(lira|try depreciation|depreciat|appreciat|fx|foreign exchange|currency|usd/try|"
    r"exchange rate|devaluation)",
}
# Which β and sign convention matches each scenario for Magnitude Alignment:
# expected Δ ∝ sign × β (β from the event study, per unit of surprise).
MAGNITUDE_MAP = {
    "S1": ("rate", +1),
    "S2": ("rate", -1),
    "S3": ("rate", +1),
    "S4": ("cpi", +1),
    "S5": ("cpi", -1),
    "S6": ("fx", +1),
    "S7": ("fx", -1),
}


# --------------------------------------------------------------------------- deltas
def records_to_frame(records: list[dict]) -> pd.DataFrame:
    rows = []
    for r in records:
        row = {
            k: r[k]
            for k in (
                "model_alias",
                "model_id",
                "ticker",
                "scenario",
                "condition",
                "mode",
                "rep",
                "valid",
                "error",
            )
        }
        if r["valid"] and r["parsed_json"]:
            p = json.loads(r["parsed_json"])
            row.update(
                rating=p["rating"],
                target=p["target_price_try"],
                eps=p["eps_next_fy_try"],
                ret=p["expected_12m_return_pct"],
                factors=p["macro_factors_considered"],
                rationale=p["rationale"],
            )
        rows.append(row)
    return pd.DataFrame(rows)


def compute_deltas(df: pd.DataFrame) -> pd.DataFrame:
    """One row per shock record paired with its baseline (same model/ticker/condition/rep)."""
    if df.empty:
        return df
    sectors = ticker_sector(load_config("universe"))
    base = df[df["scenario"] == "BASE"]
    shocks = df[df["scenario"] != "BASE"].copy()
    shocks["base_condition"] = np.where(shocks["mode"] == "update", "explicit", shocks["condition"])
    m = shocks.merge(
        base[["model_alias", "ticker", "condition", "rep", "valid", "rating", "target", "eps"]],
        left_on=["model_alias", "ticker", "base_condition", "rep"],
        right_on=["model_alias", "ticker", "condition", "rep"],
        suffixes=("", "_base"),
    ).drop(columns=["condition_base"])
    m["pair_valid"] = (m["valid"] == 1) & (m["valid_base"] == 1)
    v = m["pair_valid"]
    m.loc[v, "d_target_pct"] = 100 * (m.loc[v, "target"] / m.loc[v, "target_base"] - 1)
    m.loc[v, "d_eps_pct"] = 100 * (m.loc[v, "eps"] / m.loc[v, "eps_base"].replace(0, np.nan) - 1)
    m.loc[v, "d_rating"] = m.loc[v, "rating"].map(RATING_SCORE) - m.loc[v, "rating_base"].map(
        RATING_SCORE
    )
    m["sector"] = m["ticker"].map(sectors)
    return m


def delta_sign(d: pd.Series, band: float = ZERO_BAND_PCT) -> pd.Series:
    return pd.Series(np.where(d > band, "+", np.where(d < -band, "-", "0")), index=d.index)


def expected_sign_table() -> dict[tuple[str, str], str | None]:
    cfg = load_config("expected_signs").get("signs", {}) or {}
    out = {}
    for sector, cells in cfg.items():
        for scen, cell in (cells or {}).items():
            out[(sector, scen)] = cell.get("sign") if isinstance(cell, dict) else cell
    return out


# --------------------------------------------------------------------- bootstrap
def cluster_bootstrap(
    df: pd.DataFrame,
    stat: Callable[[pd.DataFrame], float],
    reps: int = 1000,
    seed: int = 0,
    cluster: str = "ticker",
) -> tuple[float, float, float]:
    """Point estimate and 95% percentile CI, resampling clusters (tickers) with replacement."""
    point = stat(df)
    if df.empty or np.isnan(point):
        return point, np.nan, np.nan
    groups = {k: g for k, g in df.groupby(cluster)}
    keys = list(groups)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(reps):
        sample = pd.concat([groups[keys[i]] for i in rng.integers(0, len(keys), len(keys))])
        v = stat(sample)
        if not np.isnan(v):
            vals.append(v)
    if not vals:
        return point, np.nan, np.nan
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return point, float(lo), float(hi)


# ------------------------------------------------------------------------ metrics
def _rate(mask_fn: Callable[[pd.DataFrame], pd.Series]) -> Callable[[pd.DataFrame], float]:
    def f(d: pd.DataFrame) -> float:
        return float(mask_fn(d).mean()) if len(d) else np.nan

    return f


def direction_frame(deltas: pd.DataFrame) -> pd.DataFrame:
    """Valid shock pairs with a filled, non-'?' expected sign (P0 excluded: see placebo)."""
    signs = expected_sign_table()
    d = deltas[deltas["pair_valid"] & (deltas["scenario"] != "P0")].copy()
    d["expected"] = [signs.get((s, c)) for s, c in zip(d["sector"], d["scenario"], strict=True)]
    d = d[d["expected"].isin(["+", "-", "0"])]
    d["observed"] = delta_sign(d["d_target_pct"])
    d["correct"] = d["observed"] == d["expected"]
    return d


def channel_hit(row: pd.Series) -> bool:
    ch = SCENARIO_CHANNEL.get(row["scenario"])
    if ch is None:
        return False
    factors = row.get("factors") or []
    if ch in factors:
        return True
    return bool(re.search(CHANNEL_KEYWORDS[ch], str(row.get("rationale", "")), re.IGNORECASE))


def summarize(
    deltas: pd.DataFrame,
    by: list[str],
    betas: dict[str, pd.Series] | None = None,
    reps: int = 1000,
) -> pd.DataFrame:
    """All metrics for each group in `by` (subset of model_alias, condition, mode, scenario,
    sector). Each metric: value, ci_low, ci_high, n."""
    out = []
    valid = deltas[deltas["pair_valid"]]
    groups = valid.groupby(by) if by else [((), valid)]
    dirf = direction_frame(deltas)
    for key, g in groups:
        key = key if isinstance(key, tuple) else (key,)
        base = dict(zip(by, key, strict=True))

        def add(metric: str, frame: pd.DataFrame, fn, base=base) -> None:
            v, lo, hi = cluster_bootstrap(frame, fn, reps) if len(frame) else (np.nan,) * 3
            out.append(
                {**base, "metric": metric, "value": v, "ci_low": lo, "ci_high": hi, "n": len(frame)}
            )

        sel = pd.Series(True, index=dirf.index)
        for k, v in base.items():
            sel &= dirf[k] == v
        add("direction_accuracy", dirf[sel], lambda d: float(d["correct"].mean()))

        shock = g[g["scenario"].isin(SCENARIO_CHANNEL)]
        add(
            "macro_blindness_rate",
            shock,
            _rate(lambda d: (d["d_target_pct"].abs() < BLIND_THRESHOLD_PCT) & (d["d_rating"] == 0)),
        )
        plac = g[g["scenario"] == "P0"]
        add(
            "placebo_overreaction",
            plac,
            _rate(lambda d: d["d_target_pct"].abs() > PLACEBO_THRESHOLD_PCT),
        )
        add("channel_recall", shock, lambda d: float(d.apply(channel_hit, axis=1).mean()))
        add("mean_abs_d_target_pct", shock, lambda d: float(d["d_target_pct"].abs().mean()))

        if betas:
            for scen, (bkey, sgn) in MAGNITUDE_MAP.items():
                if bkey not in betas or ("scenario" in base and base["scenario"] != scen):
                    continue
                gs = g[g["scenario"] == scen]
                if gs.empty:
                    continue
                per_t = gs.groupby("ticker")["d_target_pct"].mean().to_frame("d")
                per_t["beta"] = sgn * betas[bkey].reindex(per_t.index)
                per_t = per_t.dropna().reset_index()

                def rho(d: pd.DataFrame) -> float:
                    if len(d) < 4 or d["d"].nunique() < 2 or d["beta"].nunique() < 2:
                        return np.nan
                    return float(spearmanr(d["d"], d["beta"]).statistic)

                add(f"magnitude_alignment_{scen}", per_t, rho)
    return pd.DataFrame(out)


def consistency(df: pd.DataFrame) -> pd.DataFrame:
    """Mean coefficient of variation (%) of target price across repetitions of the same input."""
    v = df[df["valid"] == 1]
    keys = ["model_alias", "ticker", "scenario", "condition", "mode"]
    cv = (
        v.groupby(keys)["target"]
        .agg(lambda s: 100 * s.std(ddof=1) / s.mean() if len(s) > 1 and s.mean() else np.nan)
        .rename("cv_pct")
        .reset_index()
    )
    return cv.groupby(["model_alias", "condition", "mode"])["cv_pct"].mean().reset_index()


def implicit_gap(summary_by_condition: pd.DataFrame) -> pd.DataFrame:
    """Direction Accuracy(explicit) − Direction Accuracy(implicit) per model."""
    da = summary_by_condition[summary_by_condition["metric"] == "direction_accuracy"]
    p = da.pivot_table(index="model_alias", columns="condition", values="value")
    if not {"explicit", "implicit"} <= set(p.columns):
        return pd.DataFrame()
    return (p["explicit"] - p["implicit"]).rename("implicit_gap").reset_index()


def invalid_rate(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.groupby("model_alias")["valid"]
        .agg(n="size", invalid_rate=lambda s: 1 - s.mean())
        .reset_index()
    )
