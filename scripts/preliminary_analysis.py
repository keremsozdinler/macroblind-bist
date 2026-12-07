"""Preliminary (balanced) analysis: all repetitions that are complete for every ticker, so every
ticker has the same weight while the 5-rep main run is still in progress.

Run after `python -m macroblind report` (reads results/deltas.csv).
Outputs: results/preliminary/{summary.json, by_scenario.csv, s6_vs_beta.csv, chart.png}
Not investment advice.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from balanced import balanced, n_reps  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "preliminary"
NAMES = {
    "S1": "Rate hike\n+500bp",
    "S2": "Rate cut\n-500bp",
    "S3": "Surprise\nhold",
    "S4": "CPI +2pp",
    "S5": "CPI -2pp",
    "S6": "TRY\n-15%",
    "S7": "Real TRY\nappreciation",
}
MAIN, SECOND = "flash-lite", "flash-lite-31"


def cluster_boot(df: pd.DataFrame, stat, reps: int = 2000, seed: int = 0) -> list[float]:
    rng = np.random.default_rng(seed)
    groups = {t: g for t, g in df.groupby("ticker")}
    keys = list(groups)
    vals = []
    for _ in range(reps):
        s = pd.concat([groups[k] for k in rng.choice(keys, len(keys))])
        vals.append(stat(s))
    return [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(ROOT / "results" / "deltas.csv")
    d = balanced(d)
    m = d[d["model_alias"] == MAIN]
    shocks = m[m["scenario"] != "P0"]

    def gap(s):
        g = s.groupby("condition")["abs"].mean()
        return g.get("explicit", np.nan) - g.get("implicit", np.nan)

    by_sc = shocks.groupby(["scenario", "condition"])["abs"].mean().unstack().reindex(list(NAMES))
    placebo = m[m["scenario"] == "P0"].groupby("condition")["abs"].mean()
    s6 = (
        m[(m["scenario"] == "S6") & (m["condition"] == "explicit")]
        .groupby("ticker")
        .agg(d_target_pct=("d_target_pct", "mean"), sector=("sector", "first"))
    )
    beta = pd.read_csv(ROOT / "results" / "groundtruth" / "beta_fx.csv")
    beta = beta[(beta["window"] == 1) & (~beta["adjusted"])].set_index("ticker")["beta"]
    s6b = s6[["d_target_pct", "sector"]].join(beta, how="inner")
    rho, p = spearmanr(s6b["beta"], s6b["d_target_pct"])
    exporters = s6b[s6b["sector"] == "auto_durables_exporters"]["d_target_pct"]

    summary = {
        "model": MAIN,
        "reps": n_reps(d, MAIN),
        "tickers": int(m["ticker"].nunique()),
        "pairs": int(len(m)),
        "mean_abs_shock_explicit": float(shocks[shocks.condition == "explicit"]["abs"].mean()),
        "mean_abs_shock_implicit": float(shocks[shocks.condition == "implicit"]["abs"].mean()),
        "explicit_minus_implicit": float(gap(shocks)),
        "explicit_minus_implicit_ci95": cluster_boot(shocks, gap),
        "placebo_mean_abs": {k: float(v) for k, v in placebo.items()},
        "s6_spearman_model_vs_beta_fx": float(rho),
        "s6_spearman_p": float(p),
        "s6_spearman_ci95": cluster_boot(
            s6b.reset_index(), lambda s: spearmanr(s["beta"], s["d_target_pct"])[0]
        ),
        "s6_exporters_mean_d_target_pct": float(exporters.mean()) if len(exporters) else None,
        "s6_share_negative_d_target": float((s6b["d_target_pct"] < 0).mean()),
        "s6_share_positive_beta_fx": float((s6b["beta"] > 0).mean()),
    }
    sec = d[(d["model_alias"] == SECOND) & (d["condition"] == "explicit")]
    if len(sec):
        both = m[m["condition"] == "explicit"]
        summary["second_model"] = {
            "model": SECOND,
            "tickers": int(sec["ticker"].nunique()),
            "pairs": int(len(sec)),
            "mean_abs_shock_explicit": float(sec[sec.scenario != "P0"]["abs"].mean()),
            "placebo_mean_abs": float(sec[sec.scenario == "P0"]["abs"].mean()),
            "main_model_same_cells_mean_abs_shock": float(
                both[both.scenario != "P0"]["abs"].mean()
            ),
        }
        by_sc[SECOND + "_explicit"] = (
            sec[sec.scenario != "P0"].groupby("scenario")["abs"].mean().reindex(list(NAMES))
        )

    by_sc.round(2).to_csv(OUT / "by_scenario.csv")
    s6b.round(3).to_csv(OUT / "s6_vs_beta.csv")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    x = np.arange(len(by_sc))
    cols = [("explicit", "Shock stated directly", "#2563eb")]
    cols.append(("implicit", "Same shock hidden among 10 headlines", "#93c5fd"))
    if SECOND + "_explicit" in by_sc:
        cols.append(
            (SECOND + "_explicit", "Stated directly - 2nd model (3.1 flash-lite)", "#f59e0b")
        )
    w = 0.8 / len(cols)
    for i, (c, label, color) in enumerate(cols):
        ax.bar(x - 0.4 + w * (i + 0.5), by_sc[c], w, label=label, color=color)
    pl = float(placebo.mean())
    ax.axhline(pl, ls="--", color="#6b7280", lw=1)
    ax.text(-0.45, pl + 0.35, f"Irrelevant news (placebo): {pl:.1f}%", fontsize=8, color="#4b5563")
    ax.set_xticks(x, [NAMES[s] for s in by_sc.index], fontsize=8.5)
    ax.set_ylabel("Avg. |change in target price| (%)")
    ax.set_title(
        "How much does an LLM analyst move its BIST target price after a macro shock?",
        fontsize=10,
        loc="left",
    )
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, fontsize=8, loc="upper center")
    fig.text(
        0.01,
        0.01,
        f"Preliminary: gemini-3.5-flash-lite, {summary['tickers']} BIST stocks, "
        f"{summary['reps']} repetition(s), "
        "fictional scenarios. Full run (N=5) in progress. Not investment advice.",
        fontsize=6.5,
        color="#6b7280",
    )
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUT / "chart.png", dpi=200)
    print(json.dumps(summary, indent=2))
    print(by_sc.round(1))


if __name__ == "__main__":
    main()
