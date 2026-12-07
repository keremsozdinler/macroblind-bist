# MacroBlind-BIST: Do LLM Equity-Analyst Agents See Macroeconomic Shocks?

> **Working draft skeleton.** Sections marked `[TODO]` need results (Phase 4–5) or Kerem's
> own writing. No result, number or citation in this file may be invented: every figure must
> come from `results/`, every reference from Kerem's literature review
> (`paper/related_work_todo.md`). Kerem rewrites every section in their own words.
>
> **Not investment advice.** All ratings and target prices are outputs of an academic
> benchmark.

## Abstract

[TODO — write last, after results. ~150 words: question, design (counterfactual macro shocks,
30 BIST stocks, 8 scenarios, N models), headline findings with CIs, one-line implication.]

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
(+, −, 0, ?), filled and justified by the author (`config/expected_signs.yaml`); ambiguous
cells are excluded from Direction Accuracy.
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

[TODO — after Phase 4/5. Use only numbers from `results/*.csv`; every figure from
`results/*.png`. Suggested order: invalid-output rate → RQ1 heatmap → RQ4 placebo → RQ2
Δ-vs-β → RQ3 explicit vs implicit → RQ5 anonymous → update-mode anchoring → consistency.]

## 5. Limitations

- Small sample: 30 companies, 8 scenarios; event-study samples are short and noisy (e.g.
  roughly 40 rate decisions in 2018–2025, many with small surprises); confidence intervals
  are wide.
- Scenarios are fictional; models may treat hypothetical news differently from real news.
- The expected-sign table is a subjective, theory-based judgement by the author.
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
