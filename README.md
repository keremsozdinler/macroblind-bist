# MacroBlind-BIST

**Do LLM equity-analyst agents see macro shocks?** An open-source, reproducible benchmark
testing whether LLM "sell-side analysts" update their rating, target price and EPS forecast
in the economically correct direction and magnitude after Turkey-specific macro shocks
(CBRT rate decisions, inflation surprises, TRY shocks), using 30 Borsa Istanbul companies.

> ⚠️ **Not investment advice.** All ratings and target prices produced by this project are
> outputs of an academic benchmark and must not be used for investment decisions.

See [SPEC.md](SPEC.md) for the full design and [paper/draft.md](paper/draft.md) for the
working-paper skeleton.

## Status

| Phase | State |
|---|---|
| 0 Setup | done |
| 1 Data & company cards | 30/30 cards (snapshot 2026-12-04); EVDS macro series pending API key |
| 2 Prompts & pilot | prompts, Gemini client (free tier), cache, rate pacing, cost guard done; pilot pending Gemini API key |
| 3 Ground truth | β_FX done (92 events); β_rate / β_CPI need survey expectations (EVDS); expected-sign table to be filled by the author |
| 4 Main experiment | pending (after pilot) |
| 5 Analysis | `report` command done, tested on synthetic data |
| 6 Paper | skeleton in `paper/draft.md` |

## Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -e ".[dev,data,analysis]"
cp .env.example .env               # then fill in your own API keys
```

**Models.** The benchmark runs on the **free tier of the Google Gemini API** (no cost): create
a key at <https://aistudio.google.com/apikey> and keep the Google project *without* billing
(with billing enabled, paid prices apply). Free-tier limits are shown in AI Studio
(<https://aistudio.google.com/rate-limit>); copy them into `rpm` / `rpd` in
`config/models.yaml` so runs are paced correctly. An Anthropic adapter is kept as an optional
paid alternative.

## Usage

```bash
python -m macroblind data                      # fetch data, build data/company_cards/*.json
python -m macroblind groundtruth               # event study -> results/groundtruth/
python -m macroblind list-models               # models available to your Gemini key
python -m macroblind run --model flash-lite --scenarios S1,S6,P0 \
    --tickers AKBNK,FROTO,BIMAS,THYAO,EREGL --reps 2 --dry-run   # estimate only
python -m macroblind run --model flash-lite --scenarios S1,S6,P0 \
    --tickers AKBNK,FROTO,BIMAS,THYAO,EREGL --reps 2              # pilot (asks to confirm)
python -m macroblind run --model flash --scenarios S1,S2,S3,S4,S5,S6,S7,P0   # main run
python -m macroblind report                    # all metric tables and figures -> results/
pytest
```

Every run prints an estimated call count, token count, USD cost and duration and asks for
confirmation (unless `--yes`). It stops if the budget cap in `config/budget.yaml` would be
exceeded. All responses are cached in SQLite (`data/cache/`), so re-runs are free and
interrupted runs resume. When the daily free quota runs out the run pauses cleanly
(`PAUSED (quota)`); run the same command again after the reset (midnight Pacific time).
`--batch` (Anthropic Message Batches API, 50% price) applies only to the paid alternative.

## Repository layout

```
config/        universe, scenarios, news pool, expected signs, models, pricing, budget,
               macro series, ground-truth settings
data/          company cards and event tables (raw data and cache are git-ignored)
src/macroblind data/ (download, cards), prompts/ (Jinja2), llm/ (client, cache, cost),
               runner.py, parse.py, groundtruth/ (event study), metrics.py, report.py
results/       metric CSVs and figures
paper/         working paper draft
tests/
```

## Results

_To be added after Phase 5._
