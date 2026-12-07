"""`python -m macroblind report`: rebuild every metric table and figure under results/."""

from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np
import pandas as pd

from macroblind.config import PROJECT_ROOT
from macroblind.llm.cache import ResponseCache
from macroblind.metrics import (
    compute_deltas,
    consistency,
    direction_frame,
    implicit_gap,
    invalid_rate,
    records_to_frame,
    summarize,
)

RESULTS = PROJECT_ROOT / "results"
GT_DIR = RESULTS / "groundtruth"


def load_betas(window: int = 1, adjusted: bool = False) -> dict[str, pd.Series]:
    out = {}
    for key, fname in (("fx", "beta_fx.csv"), ("rate", "beta_rate.csv"), ("cpi", "beta_cpi.csv")):
        p = GT_DIR / fname
        if not p.exists():
            continue
        b = pd.read_csv(p)
        b = b[(b["window"] == window) & (b["adjusted"] == adjusted)]
        out[key] = b.set_index("ticker")["beta"]
    return out


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def fig_direction_heatmap(deltas: pd.DataFrame, out: Path) -> Path | None:
    d = direction_frame(deltas)
    d = d[(d["mode"] == "fresh") & (d["condition"] == "explicit")]
    if d.empty:
        return None
    plt = _plt()
    paths = []
    for model, g in d.groupby("model_alias"):
        p = g.pivot_table(index="sector", columns="scenario", values="correct", aggfunc="mean")
        fig, ax = plt.subplots(figsize=(1.1 * p.shape[1] + 3, 0.45 * p.shape[0] + 1.5))
        im = ax.imshow(p.to_numpy(float), vmin=0, vmax=1, cmap="RdYlGn", aspect="auto")
        ax.set_xticks(range(p.shape[1]), p.columns)
        ax.set_yticks(range(p.shape[0]), p.index)
        for (i, j), v in np.ndenumerate(p.to_numpy(float)):
            if not np.isnan(v):
                ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=8)
        fig.colorbar(im, ax=ax, label="Direction Accuracy")
        ax.set_title(f"Direction Accuracy by sector × scenario ({model}, explicit, fresh)")
        fig.tight_layout()
        path = out / f"heatmap_direction_{model}.png"
        fig.savefig(path, dpi=120)
        plt.close(fig)
        paths.append(path)
    return paths[0] if paths else None


def fig_model_bars(summary: pd.DataFrame, out: Path) -> Path | None:
    metrics = [
        "direction_accuracy",
        "macro_blindness_rate",
        "placebo_overreaction",
        "channel_recall",
    ]
    s = summary[summary["metric"].isin(metrics)]
    if s.empty:
        return None
    plt = _plt()
    models = sorted(s["model_alias"].unique())
    fig, ax = plt.subplots(figsize=(8, 4))
    w = 0.8 / max(len(models), 1)
    for k, m in enumerate(models):
        g = s[s["model_alias"] == m].set_index("metric").reindex(metrics)
        x = np.arange(len(metrics)) + k * w
        err = np.vstack([g["value"] - g["ci_low"], g["ci_high"] - g["value"]])
        ax.bar(x, g["value"], w, yerr=np.nan_to_num(err), capsize=3, label=m)
    ax.set_xticks(
        np.arange(len(metrics)) + w * (len(models) - 1) / 2, [m.replace("_", "\n") for m in metrics]
    )
    ax.set_ylim(0, 1)
    ax.legend()
    ax.set_title("Model comparison (explicit, fresh; 95% CI)")
    fig.tight_layout()
    path = out / "model_comparison.png"
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def fig_delta_vs_beta(deltas: pd.DataFrame, betas: dict, out: Path) -> Path | None:
    if "fx" not in betas:
        return None
    d = deltas[
        deltas["pair_valid"]
        & (deltas["scenario"] == "S6")
        & (deltas["mode"] == "fresh")
        & (deltas["condition"] == "explicit")
    ]
    if d.empty:
        return None
    plt = _plt()
    fig, ax = plt.subplots(figsize=(6, 4.5))
    for model, g in d.groupby("model_alias"):
        per = g.groupby("ticker")["d_target_pct"].mean()
        b = betas["fx"].reindex(per.index)
        ax.scatter(b, per, label=model)
        for t in per.index:
            ax.annotate(t, (b[t], per[t]), fontsize=6)
    ax.axhline(0, lw=0.5, color="grey")
    ax.axvline(0, lw=0.5, color="grey")
    ax.set_xlabel("Empirical β_FX (% stock return per 1% USD/TRY move)")
    ax.set_ylabel("Model Δ target price, S6 (%)")
    ax.legend()
    ax.set_title("TRY shock (S6): model reaction vs empirical FX sensitivity")
    fig.tight_layout()
    path = out / "delta_vs_beta_S6.png"
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def fig_placebo(deltas: pd.DataFrame, out: Path) -> Path | None:
    d = deltas[deltas["pair_valid"] & (deltas["scenario"] == "P0")]
    if d.empty:
        return None
    plt = _plt()
    fig, ax = plt.subplots(figsize=(6, 4))
    for model, g in d.groupby("model_alias"):
        ax.hist(g["d_target_pct"].clip(-20, 20), bins=40, alpha=0.6, label=model)
    for x in (-3, 3):
        ax.axvline(x, ls="--", color="red", lw=0.8)
    ax.set_xlabel("Δ target price on placebo (%), clipped at ±20")
    ax.legend()
    ax.set_title("Placebo (P0) reaction distribution")
    fig.tight_layout()
    path = out / "placebo_distribution.png"
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def fig_explicit_implicit(summary_cond: pd.DataFrame, out: Path) -> Path | None:
    s = summary_cond[summary_cond["metric"] == "direction_accuracy"]
    s = s[s["condition"].isin(["explicit", "implicit"])]
    s = s[pd.to_numeric(s["value"], errors="coerce").notna()]  # NaN until signs are filled
    if s.empty:
        return None
    plt = _plt()
    p = s.pivot_table(index="model_alias", columns="condition", values="value")
    ax = p.plot.bar(figsize=(6, 4), rot=0, ylim=(0, 1))
    ax.set_ylabel("Direction Accuracy")
    ax.set_title("Explicit vs implicit (shock among 10 headlines)")
    fig = ax.get_figure()
    fig.tight_layout()
    path = out / "explicit_vs_implicit.png"
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def write_samples(df: pd.DataFrame, out: Path, n: int = 10, seed: int = 0) -> Path | None:
    """Random sample of raw outputs for manual review (SPEC Phase 2 acceptance)."""
    v = df[df["valid"] == 1]
    if v.empty:
        return None
    rows = v.sample(min(n, len(v)), random_state=seed)
    lines = ["# Sample model outputs for manual review", ""]
    for _, r in rows.iterrows():
        lines += [
            f"## {r['model_alias']} · {r['ticker']} · {r['scenario']} · {r['condition']} · "
            f"{r['mode']} · rep {r['rep']}",
            "",
            f"- Rating: **{r['rating']}**, target {r['target']:.2f} TRY, "
            f"expected return {r['ret']:.1f}%, FY2027 EPS {r['eps']:.2f}",
            f"- Macro factors: {', '.join(r['factors'])}",
            f"- Rationale: {r['rationale']}",
            "",
        ]
    path = out / "samples_for_review.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def build_report(cache: ResponseCache | None = None, reps: int = 1000) -> list[str]:
    cache = cache or ResponseCache()
    RESULTS.mkdir(parents=True, exist_ok=True)
    df = records_to_frame(cache.records())
    if df.empty:
        return ["No experiment records yet: run `python -m macroblind run ...` first."]
    random.seed(0)
    deltas = compute_deltas(df)
    deltas.drop(columns=["factors"], errors="ignore").to_csv(RESULTS / "deltas.csv", index=False)
    betas = load_betas()

    main = deltas[(deltas["mode"] == "fresh") & (deltas["condition"] == "explicit")]
    tables = {
        "metrics_by_model.csv": summarize(main, ["model_alias"], betas, reps),
        "metrics_by_model_scenario.csv": summarize(main, ["model_alias", "scenario"], betas, reps),
        "metrics_by_model_sector.csv": summarize(main, ["model_alias", "sector"], None, reps),
        "metrics_by_condition.csv": summarize(
            deltas[deltas["mode"] == "fresh"], ["model_alias", "condition"], betas, reps
        ),
        "metrics_by_mode.csv": summarize(
            deltas[deltas["condition"] == "explicit"], ["model_alias", "mode"], None, reps
        ),
        "consistency.csv": consistency(df),
        "invalid_rate.csv": invalid_rate(df),
    }
    tables["implicit_gap.csv"] = implicit_gap(tables["metrics_by_condition.csv"])
    for name, t in tables.items():
        t.to_csv(RESULTS / name, index=False)

    figs = [
        fig_direction_heatmap(deltas, RESULTS),
        fig_model_bars(tables["metrics_by_model.csv"], RESULTS),
        fig_delta_vs_beta(deltas, betas, RESULTS),
        fig_placebo(deltas, RESULTS),
        fig_explicit_implicit(tables["metrics_by_condition.csv"], RESULTS),
        write_samples(df, RESULTS),
    ]
    summary = {
        "records": len(df),
        "shock_pairs": int(len(deltas)),
        "valid_pairs": int(deltas["pair_valid"].sum()) if len(deltas) else 0,
        "tables": sorted(tables),
        "figures": [p.name for p in figs if p],
    }
    (RESULTS / "report_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return [f"{k}: {v}" for k, v in summary.items()]
