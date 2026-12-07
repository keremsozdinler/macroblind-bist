"""Shared helper: keep only repetitions that are complete for every ticker (balanced panel)."""

from __future__ import annotations

import pandas as pd


def balanced(d: pd.DataFrame) -> pd.DataFrame:
    """Per model and condition, keep reps where every (ticker, scenario) pair is valid."""
    d = d[d["pair_valid"] & (d["mode"] == "fresh")].copy()
    out = []
    for (_model, _cond), g in d.groupby(["model_alias", "condition"]):
        need = g["ticker"].nunique() * g["scenario"].nunique()
        sizes = g.groupby("rep").size()
        reps = sorted(r for r, n in sizes.items() if n == need)
        # Only a prefix 0..k of complete reps, so later partial reps never mix in.
        prefix = [r for i, r in enumerate(reps) if r == i]
        out.append(g[g["rep"].isin(prefix)])
    res = pd.concat(out) if out else d.iloc[0:0]
    res["abs"] = res["d_target_pct"].abs()
    return res


def n_reps(d: pd.DataFrame, model: str, condition: str = "explicit") -> int:
    return int(d[(d["model_alias"] == model) & (d["condition"] == condition)]["rep"].nunique())
