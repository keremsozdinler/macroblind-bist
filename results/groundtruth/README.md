# Ground truth (event study)

Sample: 2018-01-01 to 2025-12-31. β = OLS slope of event-window return (in %) on surprise (FX: % change of USD/TRY; rates: per 100 bp; CPI: per 1 pp); HC1 SE; event-bootstrap 95% CI (2000 reps). Windows: [1, 3] trading days. `adjusted=True` uses returns minus XU100.

- β_kur: 92 FX events, 30 stocks -> beta_fx.csv
- β_faiz: skipped — no surprise_bp values yet (needs survey expectations)
- β_enf: skipped — no surprise_pp values yet (needs survey expectations)

Caveats: small, noisy samples; Yahoo USD/TRY close and BIST close are not synchronous (the 3-day window partly absorbs this); FX events are endogenous market moves, not exogenous shocks.
