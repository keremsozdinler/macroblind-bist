"""Phase 3 pipeline: β tables and scatter plots under results/groundtruth/."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from macroblind.config import PROJECT_ROOT, all_tickers, load_config
from macroblind.data.fetch import fetch_market_series, fetch_prices
from macroblind.groundtruth.event_study import (
    align_event_dates,
    estimate_betas,
    fx_events,
    window_returns,
)

OUT_DIR = PROJECT_ROOT / "results" / "groundtruth"
EVENTS_DIR = PROJECT_ROOT / "data" / "events"
PPK_FILE = EVENTS_DIR / "ppk_surprises.csv"
CPI_FILE = EVENTS_DIR / "cpi_surprises.csv"
PPK_COLUMNS = [
    "decision_date",
    "effective_date",
    "decision_rate_pct",
    "expected_rate_pct",
    "surprise_bp",
    "expectation_source",
    "decision_source",
    "exclude",
    "notes",
]
CPI_COLUMNS = [
    "release_date",
    "reference_month",
    "actual_mom_pct",
    "expected_mom_pct",
    "surprise_pp",
    "expectation_source",
    "actual_source",
    "exclude",
    "notes",
]


# --------------------------------------------------------------------------- inputs
def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Full price history (events are restricted to the sample window later)."""
    cfg = load_config("groundtruth")
    universe = load_config("universe")
    px = fetch_prices(all_tickers(universe))["Adj Close"].sort_index()
    mkt = fetch_market_series([cfg["market_index"], cfg["usdtry_symbol"]]).reindex(px.index)
    return px, mkt, cfg


def init_ppk_surprises(trading_days: pd.DatetimeIndex, start: str, end: str) -> pd.DataFrame:
    """Create ppk_surprises.csv rows from the rate-change table (expectations left empty).

    decision_date = last BIST trading day before the effective date (CBRT decisions are
    announced at 14:00 and take effect the next business day). Hold decisions are NOT in the
    rate-change table and must be added from the MPC meeting calendar.
    """
    ch = pd.read_csv(EVENTS_DIR / "ppk_rate_changes.csv", parse_dates=["effective_date"])
    ch = ch[
        (ch["effective_date"] >= pd.Timestamp(start)) & (ch["effective_date"] <= pd.Timestamp(end))
    ]
    td = trading_days.sort_values()
    if len(ch) and ch["effective_date"].max() > td.max():
        raise ValueError("Trading calendar ends before the last effective date.")
    rows = []
    for _, r in ch.iterrows():
        p = td.searchsorted(r["effective_date"]) - 1
        dec = td[p] if p >= 0 else pd.NaT
        framework = r["effective_date"] == pd.Timestamp("2018-06-01")
        rows.append(
            {
                "decision_date": None if pd.isna(dec) else dec.date().isoformat(),
                "effective_date": r["effective_date"].date().isoformat(),
                "decision_rate_pct": r["policy_rate_pct"],
                "expected_rate_pct": None,
                "surprise_bp": None,
                "expectation_source": None,
                "decision_source": "CBRT 1-week repo history page",
                "exclude": framework,
                "notes": "Operational framework change (one-week repo became the policy "
                "rate); not a regular decision"
                if framework
                else "decision_date inferred (trading day before effective date): verify",
            }
        )
    return pd.DataFrame(rows, columns=PPK_COLUMNS)


def _read_surprises(path: Path, date_col: str, value_col: str, scale: float) -> pd.Series:
    empty = pd.Series(dtype=float, index=pd.DatetimeIndex([], name="date"))
    if not path.exists():
        return empty
    df = pd.read_csv(path)
    if df.empty or value_col not in df or df[value_col].isna().all():
        return empty
    if "exclude" in df:
        df = df[~df["exclude"].fillna(False).astype(bool)]
    df = df.dropna(subset=[date_col, value_col])
    s = pd.Series(
        df[value_col].astype(float).to_numpy() / scale, index=pd.to_datetime(df[date_col])
    )
    s.index.name = "date"
    return s


# ------------------------------------------------------------------------- β tables
def betas_for_events(
    px: pd.DataFrame, mkt_ret_px: pd.Series, surprise: pd.Series, cfg: dict, label: str
) -> pd.DataFrame:
    days = align_event_dates(pd.Series(surprise.index, index=surprise.index), px.index)
    s = pd.Series(surprise.to_numpy(), index=days.to_numpy())
    s = s[~s.index.isna()]
    s = s[~s.index.duplicated()]
    ev_days = pd.Series(s.index, index=s.index)
    rows = []
    for h in cfg["windows_days"]:
        raw = window_returns(px, ev_days, h) * 100  # returns in %
        mret = window_returns(mkt_ret_px.to_frame("m"), ev_days, h)["m"] * 100
        adj = raw.sub(mret, axis=0)
        for adjusted, R in ((False, raw), (True, adj)):
            res = estimate_betas(
                R,
                s,
                h,
                adjusted,
                cfg["bootstrap_reps"],
                cfg["bootstrap_seed"],
            )
            rows += [{"shock": label, **asdict(r)} for r in res]
    return pd.DataFrame(rows)


def scatter_grid(
    px: pd.DataFrame, surprise: pd.Series, xlabel: str, title: str, path: Path
) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    days = align_event_dates(pd.Series(surprise.index, index=surprise.index), px.index)
    s = pd.Series(surprise.to_numpy(), index=days.to_numpy())
    s = s[~s.index.isna() & ~s.index.duplicated()]
    R = window_returns(px, pd.Series(s.index, index=s.index), 1) * 100
    tickers = list(px.columns)
    ncol = 6
    nrow = int(np.ceil(len(tickers) / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(3 * ncol, 2.6 * nrow), sharex=True)
    for ax, t in zip(axes.flat, tickers, strict=False):
        d = pd.concat([s, R.get(t)], axis=1, keys=["x", "y"]).dropna()
        ax.scatter(d["x"], d["y"], s=10, alpha=0.6)
        if len(d) > 2:
            b, a = np.polyfit(d["x"], d["y"], 1)
            xs = np.linspace(d["x"].min(), d["x"].max(), 10)
            ax.plot(xs, a + b * xs, lw=1)
        ax.axhline(0, lw=0.5, color="grey")
        ax.axvline(0, lw=0.5, color="grey")
        ax.set_title(t, fontsize=9)
        ax.tick_params(labelsize=7)
    for ax in list(axes.flat)[len(tickers) :]:
        ax.axis("off")
    fig.supxlabel(xlabel)
    fig.supylabel("1-day stock return (%)")
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def run_groundtruth() -> list[str]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    px, mkt, cfg = load_inputs()
    lo, hi = pd.Timestamp(cfg["sample_start"]), pd.Timestamp(cfg["sample_end"])
    m_px = mkt[cfg["market_index"]]
    log: list[str] = []

    # ---- FX (β_kur): large USD/TRY moves
    fx = fx_events(mkt[cfg["usdtry_symbol"]], px.index, cfg["fx_event_threshold_pct"])
    fx = fx[(fx.index >= lo) & (fx.index <= hi)]
    fx.rename("usdtry_change_pct").to_csv(OUT_DIR / "fx_events.csv")
    b_fx = betas_for_events(px, m_px, fx, cfg, "fx_usdtry_pct")
    b_fx.to_csv(OUT_DIR / "beta_fx.csv", index=False)
    scatter_grid(
        px[(px.index >= lo) & (px.index <= hi)],
        fx,
        "USD/TRY daily change (%)",
        f"1-day returns on USD/TRY move days (|Δ| ≥ {cfg['fx_event_threshold_pct']}%)",
        OUT_DIR / "scatter_fx.png",
    )
    log.append(f"β_kur: {len(fx)} FX events, {b_fx['ticker'].nunique()} stocks -> beta_fx.csv")

    # ---- rates (β_faiz): needs expectations
    if not PPK_FILE.exists() or pd.read_csv(PPK_FILE).empty:
        init_ppk_surprises(px.index, cfg["sample_start"], cfg["sample_end"]).to_csv(
            PPK_FILE, index=False
        )
        log.append("ppk_surprises.csv initialised from rate changes (expectations still empty)")
    rate = _read_surprises(PPK_FILE, "decision_date", "surprise_bp", scale=100.0)  # per 100bp
    rate = rate[(rate.index >= lo) & (rate.index <= hi)]
    if rate.empty:
        log.append("β_faiz: skipped — no surprise_bp values yet (needs survey expectations)")
    else:
        b = betas_for_events(px, m_px, rate, cfg, "rate_surprise_per_100bp")
        b.to_csv(OUT_DIR / "beta_rate.csv", index=False)
        scatter_grid(
            px,
            rate,
            "Rate surprise (per 100 bp)",
            "Returns vs CBRT rate surprises",
            OUT_DIR / "scatter_rate.png",
        )
        log.append(f"β_faiz: {len(rate)} events -> beta_rate.csv")

    # ---- CPI (β_enf): needs expectations
    if not CPI_FILE.exists():
        pd.DataFrame(columns=CPI_COLUMNS).to_csv(CPI_FILE, index=False)
    cpi = _read_surprises(CPI_FILE, "release_date", "surprise_pp", scale=1.0)
    cpi = cpi[(cpi.index >= lo) & (cpi.index <= hi)]
    if cpi.empty:
        log.append("β_enf: skipped — no surprise_pp values yet (needs survey expectations)")
    else:
        b = betas_for_events(px, m_px, cpi, cfg, "cpi_surprise_pp")
        b.to_csv(OUT_DIR / "beta_cpi.csv", index=False)
        scatter_grid(
            px,
            cpi,
            "CPI surprise (pp, m/m)",
            "Returns vs CPI surprises",
            OUT_DIR / "scatter_cpi.png",
        )
        log.append(f"β_enf: {len(cpi)} events -> beta_cpi.csv")

    (OUT_DIR / "README.md").write_text(
        "# Ground truth (event study)\n\n"
        f"Sample: {cfg['sample_start']} to {cfg['sample_end']}. "
        "β = OLS slope of event-window return (in %) on surprise (FX: % change of USD/TRY; "
        "rates: per 100 bp; CPI: per 1 pp); HC1 SE; event-bootstrap 95% CI "
        f"({cfg['bootstrap_reps']} reps). Windows: {cfg['windows_days']} trading days. "
        "`adjusted=True` uses returns minus XU100.\n\n"
        + "\n".join(f"- {line}" for line in log)
        + "\n\nCaveats: small, noisy samples; Yahoo USD/TRY close and BIST close are not "
        "synchronous (the 3-day window partly absorbs this); FX events are endogenous "
        "market moves, not exogenous shocks.\n",
        encoding="utf-8",
    )
    return log
