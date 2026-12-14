# MacroBlind-BIST: Do LLM Equity-Analyst Agents See Macroeconomic Shocks?

> **Working draft skeleton.** Sections marked `[TODO]` need results (Phase 4–5) or Kerem's
> own writing. No result, number or citation in this file may be invented: every figure must
> come from `results/`, every reference from Kerem's literature review
> (`paper/related_work_todo.md`). Kerem rewrites every section in their own words.
>
> **Not investment advice.** All ratings and target prices are outputs of an academic
> benchmark.

## Abstract

Large language models are increasingly used as equity-research assistants, but whether they
update company views correctly after macroeconomic news is largely untested outside the US.
We build MacroBlind-BIST, an open benchmark that gives an LLM "sell-side analyst" a fixed
company card for each of 30 Borsa Istanbul stocks and measures how its 12-month target price
changes when one fictional Turkish macro shock is added: policy-rate surprises, inflation
surprises, a 15% lira depreciation, real lira appreciation, and an irrelevant placebo. Shocks
are presented either directly or hidden among ten neutral headlines, and model reactions are
compared with stocks' empirical FX sensitivities from a 2018–2025 event study. Across 2,700
responses from Gemini 3.5 Flash-Lite (five repetitions per cell), the model cuts the target
price of 24 of 30 stocks after the lira shock although 24 of 30 have positive empirical FX
betas in TRY terms; the rank correlation between model reactions and betas is −0.27 (95% CI
−0.58 to 0.09). Placebo news alone moves target prices by 6.6% on average, and several macro
shocks barely exceed this noise floor. Hiding a shock among other headlines lowers the
reaction by 1.7 percentage points on average (95% CI 0.8 to 2.7). Outputs are not investment
advice.

## 1. Introduction

[TODO — Kerem. Motivation: LLMs increasingly used as equity-analyst assistants; whether they
update company views correctly after macro news is untested for emerging markets; Türkiye
offers frequent, large macro shocks (policy-rate surprises, inflation surprises, TRY moves).
State RQ1–RQ5 and contributions.]

Research questions:
- **RQ1 – Direction:** Does the model update its target price, rating and EPS forecast in the
  economically correct direction after a macro shock?
- **RQ2 – Magnitude:** Is the size of the update proportional to the company's empirical
  sensitivity to that shock?
- **RQ3 – Attention:** Is the shock still noticed when buried among ten news headlines?
- **RQ4 – Over-reaction:** Does the model change its view after irrelevant (placebo) news?
- **RQ5 – Memorisation vs. reasoning:** Do results change when the company is anonymised?

## 2. Related Work

[TODO — Kerem, from his own literature search. Do not cite anything not personally verified.]

## 3. Data and Design

### 3.1 Company universe and company cards
Thirty Borsa Istanbul companies across 13 sectors chosen to separate macro channels (banks,
holdings, exporters in autos/durables, airlines, steel, food retail, energy/refining, telecom,
defence, glass/chemicals, food & beverage, cement, REIT). For each company a fixed
"company card" is built, pinned to a single snapshot date (4 December 2026): last close
(Yahoo Finance), shares outstanding (paid-in capital at 1 TRY nominal), market
capitalisation, four fiscal years (FY2022–FY2025) plus 9M2026 and trailing-twelve-month
summary financials from İş Yatırım statement tables, valuation ratios (P/E, P/B, ROE, net
debt/EBITDA or loans/deposits for banks), export share of sales and net FX position where
reported. Non-financial companies report under IAS 29 from FY2023, so periods are in
different measuring units; the cards state this.

### 3.2 Counterfactual shocks
To avoid look-ahead bias, no historical event is queried. Every company receives the same
baseline information; only the macro scenario changes, and the quantity of interest is the
difference between the shocked and the baseline analysis. Scenarios (dated just after the
snapshot, fictional but plausible): S1 +500 bp surprise hike; S2 −500 bp surprise cut; S3
hold against an expected 250 bp cut; S4/S5 monthly CPI 2 pp above/below consensus; S6 TRY
−15% against USD in a week; S7 marked real TRY appreciation; P0 placebo (Norwegian fishing
quota). Texts are written as news items in English (Turkish versions available).

### 3.3 Conditions and modes
- *Explicit:* the shock is given as a single news item.
- *Implicit:* the shock headline is placed at a random position among ten headlines; the other
  nine are neutral company or market items. The implicit baseline uses the same ten
  positions with a neutral filler in the shock slot, so baseline and shock differ by exactly
  one headline.
- *Anonymous:* as explicit, but company name and ticker are replaced by "Company A" (sector and
  financials unchanged).
- *Fresh mode* (main results): baseline and shocked analyses are independent calls.
- *Update mode:* the baseline answer is kept in the conversation and the model is asked to
  update it (anchoring).

### 3.4 Models and output
Models are Google Gemini models accessed through the free tier of the Gemini API
(`config/models.yaml`). The main model is `gemini-3.5-flash-lite` (pilot from 6 December
2026, main run from 6 December 2026 onward); `gemini-3.1-flash-lite` is a second model run on
the explicit condition with one repetition (7 December 2026). Both IDs were confirmed with the
API's model list. The originally planned main model, `gemini-3.8-flash`, and the other flash
variants (3.5–3.7) returned HTTP 503 "high demand" on every request on 6 December 2026, and
`gemini-4-carbon` had no free-tier quota for the project, so they were not used. [TODO —
report the model versions returned by the API and the run dates from `results/runs/*.json`.]
Using the free tier keeps the benchmark reproducible at zero cost; the trade-off is that
limits are set by the provider and can change. During our runs the free-tier limit was 500
requests per day per model, so the 2,700-call main run spans several days. Jobs are ordered
repetition-first (all 30 stocks for repetition 1, then repetition 2, ...), so that each
day's partial results stay balanced across stocks; requests are paced client-side and every
response is cached, so interrupted runs resume without repeating calls.
Web search and tools are disabled. Sampling parameters are left at provider defaults;
reasoning effort is fixed to the same level for all models. The model must return a JSON
object (rating, 12-month target price, expected return, next-FY EPS, key drivers, macro
factors considered, ≤150-word rationale), enforced with structured outputs and validated;
invalid outputs are retried once and otherwise recorded as invalid. Each condition is
repeated N times.

### 3.5 Ground truth
*Theory-based expected signs:* a sector × scenario table of expected target-price direction
(+, −, 0, ?) with a one-line justification per cell (`config/expected_signs.yaml`). The table
was drafted by a different LLM (Claude, Anthropic) from standard textbook transmission
channels at the author's request and reviewed by the author; it is deliberately conservative
(37 of 91 cells are "?", i.e. ambiguous, and excluded from Direction Accuracy). Because an LLM
drafted part of the yardstick, the FX scenario is also scored against the empirical betas
below, which involve no judgement.
*Empirical sensitivities:* an event study over 2018–2025 regresses 1- and 3-day stock returns
on (i) CBRT policy-rate surprises (decision minus survey expectation), (ii) CPI surprises, and
(iii) large daily USD/TRY moves (|Δ| ≥ 2%, 92 events), giving a per-stock β with HC1 standard
errors and event-bootstrap 95% confidence intervals.

### 3.6 Metrics
Direction Accuracy; Macro-Blindness Rate (|Δ target| < 1% and unchanged rating); Placebo
Overreaction (|Δ target| > 3% on P0); Magnitude Alignment (Spearman ρ between per-stock Δ
target and β); Channel Recall; Consistency (coefficient of variation across repetitions);
Implicit Gap (explicit minus implicit Direction Accuracy). All with ticker-clustered
bootstrap 95% confidence intervals, by model × scenario × sector.

## 4. Results

*Numbers are from `results/preliminary/summary.json`, `by_scenario.csv` and the report tables
in `results/` (main model: five complete repetitions for all 30 stocks, collected 6–14
December 2026; second model: one repetition, 7–8 December 2026). Confidence intervals are
ticker-clustered bootstraps (2,000 draws).*

### 4.1 Output validity
All 2,700 main-model responses and all 540 second-model responses returned schema-valid
JSON (invalid-output rate 0%; `results/invalid_rate.csv`).

### 4.2 Direction Accuracy against theory-based signs (RQ1)
*Source: `results/metrics_by_model.csv`, `metrics_by_model_scenario.csv`.*
Against the 54 non-ambiguous sector × scenario cells, Gemini 3.5 Flash-Lite moves the target
price in the expected direction in 56% of explicit shock pairs (95% CI 51–62%, n = 635);
Gemini 3.1 Flash-Lite (one repetition) in 57% (51–65%). Accuracy is highest for the rate hike
(75% and 87%), followed by the rate cut (63% and 63%) and real lira appreciation (64% and
56%). It is low for the hawkish hold (46% and 53%): a "non-event" that should be read as a
tightening often is not. It is lowest for the lira depreciation (30% and 14%), i.e. below
chance, consistent with the empirical-beta comparison below. When the shock is hidden among
ten headlines, accuracy of Gemini 3.5 Flash-Lite falls to 48% (42–53%).

### 4.3 Reaction size and the placebo benchmark (RQ4)
Table 1 reports the mean absolute change in the 12-month target price relative to the
baseline. With the shock stated explicitly, the seven macro shocks move the target price by
9.9% on average; the irrelevant placebo moves it by 6.6%. Because baseline and shocked
answers are independent samples, part of every change is sampling variation; the placebo
row is therefore the relevant noise floor. The policy-rate moves (S1 10.8%, S2 9.3%), real
lira appreciation (S7 9.8%) and above all the lira depreciation (S6 18.3%) are clearly above
it; the surprise hold (S3 6.9%) and the CPI surprises (S4 7.2%, S5 7.4%) are close to the
placebo level. Repetitions of the same prompt differ by a coefficient of variation of about
6% in the target price (`results/consistency.csv`).

*Table 1. Mean |Δ target price| (%), Gemini 3.5 Flash-Lite unless noted.*

| Scenario | Explicit | Implicit (among 10 headlines) | Gemini 3.1 Flash-Lite, explicit |
|---|---|---|---|
| S1 +500 bp hike | 10.8 | 7.8 | 11.6 |
| S2 −500 bp cut | 9.3 | 9.1 | 9.8 |
| S3 hold vs. expected cut | 6.9 | 6.6 | 10.3 |
| S4 CPI +2 pp | 7.2 | 6.6 | 9.1 |
| S5 CPI −2 pp | 7.4 | 6.3 | 11.3 |
| S6 TRY −15% | 18.3 | 14.9 | 20.7 |
| S7 real TRY appreciation | 9.8 | 6.5 | 8.5 |
| P0 placebo | 6.6 | 5.7 | 9.8 |

*Gemini 3.5 Flash-Lite: mean over five repetitions; Gemini 3.1 Flash-Lite: one repetition.*

### 4.4 Magnitude and direction against empirical FX sensitivity (RQ2)
After the 15% lira depreciation the model lowers the average (over five repetitions) target
price for 24 of 30 stocks (80%), including exporters (autos/durables mean −18.8%; Ford Otosan
−27.1%) and holdings (−32.0%). In the event study,
24 of 30 stocks (80%) have a positive one-day FX beta, i.e. their TRY price tends to rise on
large USD/TRY jumps. The Spearman correlation between the model's S6 reaction and the
empirical beta is −0.27 (95% CI −0.58 to 0.09; p = 0.15). The sign is the opposite of what
the event study implies, but with 30 stocks the correlation is not statistically different
from zero: the model's cross-section of reactions is at best unrelated to observed FX
sensitivity. The rationales point to a balance-sheet channel: the
model cites net short FX positions and financing costs and gives little weight to FX-linked
revenues. [TODO: check individual β confidence intervals before interpreting single stocks;
compare with the literature finding that returns fall on depreciation in USD terms.]

### 4.5 Explicit vs. implicit presentation (RQ3)
Hiding the shock among ten neutral headlines lowers the reaction in all seven scenarios.
The largest drops are for the lira depreciation (18.3% → 14.9%), real lira appreciation
(9.8% → 6.5%) and the rate hike (10.8% → 7.8%). Averaged over all shocks the gap is 1.7
percentage points (9.9% vs. 8.2%; 95% CI 0.8 to 2.7), statistically different from zero. The
gap was borderline with one repetition (1.5 pp, CI −0.1 to 3.4) and became significant as
repetitions reduced sampling noise. Hidden shocks are also read in the expected direction
less often (48% vs. 56%; Section 4.2).

### 4.6 Second model
Gemini 3.1 Flash-Lite (one repetition) reacts more strongly to the macro shocks (11.6% on
average, explicit) but also to the placebo (9.8%). Its margin over the placebo (1.8 pp) is
smaller than that of Gemini 3.5 Flash-Lite (3.4 pp): a larger reaction is not a
better-targeted one. With a single repetition this comparison is preliminary.

[TODO: Direction Accuracy heatmap by sector; update-mode anchoring and anonymous condition
(RQ5) sub-samples; second model with five repetitions.]

## 5. Limitations

- Small sample: 30 companies, 8 scenarios; event-study samples are short and noisy (e.g.
  roughly 40 rate decisions in 2018–2025, many with small surprises); confidence intervals
  are wide.
- Scenarios are fictional; models may treat hypothetical news differently from real news.
- The expected-sign table is a theory-based judgement drafted by an LLM (Claude) and reviewed
  by the author; a different judge could classify some cells differently.
- Event-study noise: overlapping news, BIST daily price limits (±10%), asynchronous USD/TRY
  and BIST closing times, endogeneity of FX moves.
- IAS 29 hyperinflation accounting makes multi-year financials and TTM sums approximate.
- Anonymisation is imperfect: business descriptions can still reveal identity (e.g. brand
  names), and financial figures themselves may be recognisable.
- Model versions change over time; results apply to the exact model IDs and run dates
  reported.
- Not investment advice.

## 6. Conclusion

[TODO — Kerem.]

## Appendix

- A. Scenario texts (`config/scenarios.yaml`) and neutral headline pool (`config/news_pool.yaml`)
- B. System prompt and prompt templates (`src/macroblind/prompts/`)
- C. Company-card example
- D. Expected-sign table with justifications
- E. β tables (`results/groundtruth/`)
