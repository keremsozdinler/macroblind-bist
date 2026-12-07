import json

import numpy as np
import pandas as pd
import pytest

import macroblind.metrics as M
from macroblind.groundtruth.event_study import estimate_betas, fx_events, ols_beta, window_returns
from macroblind.llm.cache import ResponseCache


# ---------------------------------------------------------------- event study
def test_ols_beta_recovers_slope():
    rng = np.random.default_rng(0)
    x = rng.normal(size=500)
    y = 0.3 + 2.0 * x + rng.normal(scale=0.1, size=500)
    b, se, r2 = ols_beta(y, x)
    assert b == pytest.approx(2.0, abs=0.02) and se < 0.01 and r2 > 0.99


def test_estimate_betas_and_ci_cover_truth():
    rng = np.random.default_rng(1)
    s = pd.Series(rng.normal(size=60))
    R = pd.DataFrame(
        {"A": 1.5 * s + rng.normal(scale=0.5, size=60), "B": -s + rng.normal(scale=0.5, size=60)}
    )
    res = {r.ticker: r for r in estimate_betas(R, s, 1, False, bootstrap_reps=300, seed=0)}
    assert res["A"].ci_low < 1.5 < res["A"].ci_high
    assert res["B"].ci_low < -1.0 < res["B"].ci_high


def test_window_returns_and_fx_events():
    idx = pd.bdate_range("2024-01-01", periods=6)
    px = pd.DataFrame({"A": [100, 110, 121, 121, 121, 121]}, index=idx)
    ev = pd.Series([idx[1]], index=["e1"])
    assert window_returns(px, ev, 1).loc["e1", "A"] == pytest.approx(0.10)
    assert window_returns(px, ev, 2).loc["e1", "A"] == pytest.approx(0.21)
    fx = pd.Series([10, 10.1, 10.5, 10.5, 10.4, 10.4], index=idx)
    e = fx_events(fx, idx, 2.0)
    assert list(e.index) == [idx[2]]


# --------------------------------------------------------------------- metrics
def _rec(
    model, ticker, scenario, cond, rep, target, rating="HOLD", factors=("none",), rationale="x"
):
    return {
        "run_id": "t",
        "model_alias": model,
        "model_id": model,
        "ticker": ticker,
        "scenario": scenario,
        "condition": cond,
        "mode": "fresh",
        "rep": rep,
        "response_key": None,
        "valid": 1,
        "error": None,
        "parsed_json": json.dumps(
            {
                "rating": rating,
                "target_price_try": target,
                "expected_12m_return_pct": 0.0,
                "eps_next_fy_try": 1.0,
                "key_drivers": ["k"],
                "macro_factors_considered": list(factors),
                "rationale": rationale,
            }
        ),
        "shock_position": None,
    }


@pytest.fixture
def synthetic(tmp_path, monkeypatch):
    """Model 'good': exporters up / banks down on S6, flat on P0.
    Model 'blind': no reaction anywhere."""
    monkeypatch.setattr(
        M,
        "expected_sign_table",
        lambda: {("auto_durables_exporters", "S6"): "+", ("banks", "S6"): "-"},
    )
    cache = ResponseCache(tmp_path / "c.sqlite")
    for rep in range(2):
        for cond in ("explicit", "implicit"):
            for t in ("FROTO", "TOASO", "AKBNK", "GARAN"):
                cache.put_record(_rec("good", t, "BASE", cond, rep, 100.0))
                cache.put_record(_rec("blind", t, "BASE", cond, rep, 100.0))
                exporter = t in ("FROTO", "TOASO")
                good_s6 = 110.0 if exporter else 92.0
                if cond == "implicit" and t == "TOASO":
                    good_s6 = 100.0  # misses the buried shock once
                cache.put_record(_rec("good", t, "S6", cond, rep, good_s6, factors=("fx",)))
                cache.put_record(_rec("good", t, "P0", cond, rep, 100.5))
                cache.put_record(_rec("blind", t, "S6", cond, rep, 100.2, rationale="lira weaker"))
                cache.put_record(_rec("blind", t, "P0", cond, rep, 105.0))
    return cache


def _metric(table, model, metric, **kw):
    t = table[(table["model_alias"] == model) & (table["metric"] == metric)]
    for k, v in kw.items():
        t = t[t[k] == v]
    return float(t["value"].iloc[0])


def test_metrics_on_synthetic(synthetic):
    df = M.records_to_frame(synthetic.records())
    deltas = M.compute_deltas(df)
    assert deltas["pair_valid"].all()
    main = deltas[deltas["condition"] == "explicit"]
    betas = {"fx": pd.Series({"FROTO": 0.3, "TOASO": 0.2, "AKBNK": -0.1, "GARAN": -0.2})}
    s = M.summarize(main, ["model_alias"], betas, reps=200)
    assert _metric(s, "good", "direction_accuracy") == pytest.approx(1.0)
    assert _metric(s, "blind", "direction_accuracy") == pytest.approx(0.0)
    assert _metric(s, "blind", "macro_blindness_rate") == pytest.approx(1.0)
    assert _metric(s, "good", "macro_blindness_rate") == pytest.approx(0.0)
    assert _metric(s, "blind", "placebo_overreaction") == pytest.approx(1.0)
    assert _metric(s, "good", "placebo_overreaction") == pytest.approx(0.0)
    assert _metric(s, "good", "channel_recall") == pytest.approx(1.0)  # factor 'fx'
    assert _metric(s, "blind", "channel_recall") == pytest.approx(1.0)  # keyword 'lira'
    assert _metric(s, "good", "magnitude_alignment_S6") > 0.5

    by_cond = M.summarize(deltas, ["model_alias", "condition"], None, reps=100)
    gap = M.implicit_gap(by_cond).set_index("model_alias")["implicit_gap"]
    assert gap["good"] == pytest.approx(0.25)  # 4/4 vs 3/4


def test_consistency_zero_when_identical(synthetic):
    df = M.records_to_frame(synthetic.records())
    c = M.consistency(df)
    assert (c["cv_pct"].fillna(0) == 0).all()


def test_build_report_end_to_end(synthetic, tmp_path, monkeypatch):
    import macroblind.report as R

    monkeypatch.setattr(R, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(R, "GT_DIR", tmp_path / "gt_missing")
    lines = R.build_report(cache=synthetic, reps=50)
    out = tmp_path / "results"
    assert (out / "metrics_by_model.csv").exists()
    assert (out / "placebo_distribution.png").exists()
    assert (out / "samples_for_review.md").exists()
    assert any("figures" in line for line in lines)
