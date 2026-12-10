"""Experiment orchestration (SPEC §3.2): company × scenario × condition × mode × rep.

Fresh mode: one baseline per (ticker, condition, rep), shared by all scenarios, plus one
independent shock call per scenario. Update mode: the explicit fresh baseline is replayed
as an assistant turn, followed by "this happened, update your analysis".
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from macroblind.config import PROJECT_ROOT, all_tickers, load_config
from macroblind.data.cards import load_card
from macroblind.llm.base import ChatMessage, LLMClient, LLMRequest, LLMResponse, QuotaExhausted
from macroblind.llm.cache import ResponseCache, cache_key
from macroblind.llm.cost import (
    CHARS_PER_TOKEN,
    BudgetExceeded,
    Estimate,
    call_cost,
    check_budget,
    estimate,
)
from macroblind.llm.registry import effort_for, make_client, model_entry
from macroblind.parse import output_json_schema, parse_output
from macroblind.prompts.builder import build_prompt, build_update_message

BASE = "BASE"
RUNS_DIR = PROJECT_ROOT / "results" / "runs"
UPDATE_BASELINE_PLACEHOLDER_TOKENS = 400
BATCH_POLL_S = 30


@dataclass(frozen=True)
class Job:
    ticker: str
    scenario: str  # BASE or scenario code
    condition: str  # explicit | implicit | anonymous
    mode: str  # fresh | update
    rep: int


def plan_jobs(
    tickers: list[str], scenarios: list[str], conditions: list[str], mode: str, reps: int
) -> list[Job]:
    # Rep-major order: when a daily quota stops a run, every ticker has the same number of
    # completed repetitions, so partial results stay balanced across the universe.
    jobs: list[Job] = []
    for rep in range(reps):
        for t in tickers:
            if mode == "fresh":
                for cond in conditions:
                    jobs.append(Job(t, BASE, cond, "fresh", rep))
                    jobs += [Job(t, s, cond, "fresh", rep) for s in scenarios]
            else:  # update: explicit baseline is the first turn
                jobs.append(Job(t, BASE, "explicit", "fresh", rep))
                jobs += [Job(t, s, "explicit", "update", rep) for s in scenarios]
    # de-duplicate while keeping order
    return list(dict.fromkeys(jobs))


def _req_cfg() -> dict:
    return load_config("models")["request"]


_DEFAULT = object()


def build_request(
    job: Job, baseline_text: str | None = None, effort: str | None | object = _DEFAULT
) -> tuple[LLMRequest, dict]:
    card = load_card(job.ticker)
    cfg = _req_cfg()
    if effort is _DEFAULT:
        effort = cfg.get("effort")
    if job.mode == "fresh":
        p = build_prompt(
            card, None if job.scenario == BASE else job.scenario, job.condition, job.rep
        )  # type: ignore[arg-type]
        msgs = (ChatMessage("user", (p.card_block, p.task_block), cache_after_block=0),)
        meta = p.meta
    else:
        base = build_prompt(card, None, "explicit", job.rep)
        msgs = (
            ChatMessage("user", (base.card_block, base.task_block), cache_after_block=0),
            ChatMessage("assistant", (baseline_text or "{}",)),
            ChatMessage("user", (build_update_message(card, job.scenario),)),
        )
        p, meta = base, {"shock_position": None}
    req = LLMRequest(
        system=p.system,
        messages=msgs,
        output_schema=output_json_schema(),
        max_tokens=int(cfg["max_tokens"]),
        effort=effort,  # type: ignore[arg-type]
    )
    return req, meta


def _approx_tokens(req: LLMRequest) -> int:
    chars = len(req.system) + sum(len(m.text) for m in req.messages)
    chars += len(json.dumps(req.output_schema))
    return int(chars / CHARS_PER_TOKEN)


class Runner:
    def __init__(
        self,
        model_alias: str,
        cache: ResponseCache | None = None,
        client: LLMClient | None = None,
        batch: bool = False,
    ):
        self.alias = model_alias
        self.model_id = model_entry(model_alias)["model_id"]
        self.cache = cache or ResponseCache()
        self._client = client
        self.batch = batch
        self.effort = effort_for(model_alias)
        self.run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + f"_{model_alias}"
        self.calls_made = 0
        self.spend_this_run = 0.0

    @property
    def client(self) -> LLMClient:
        if self._client is None:
            self._client = make_client(self.alias)
        return self._client

    # ------------------------------------------------------------------ estimate
    def estimate(self, jobs: list[Job], exact_tokens: bool = False):
        """Cost of uncached jobs. In batch mode only fresh first attempts go through the
        Batch API (discounted); update-mode turns run synchronously at full price."""
        cfg = _req_cfg()
        out_tokens = int(cfg["est_output_tokens"])
        batched: list[int] = []
        sync: list[int] = []
        for job in jobs:
            placeholder = (
                "{}"
                if job.mode == "fresh"
                else "x" * int(UPDATE_BASELINE_PLACEHOLDER_TOKENS * CHARS_PER_TOKEN)
            )
            req, _ = build_request(job, baseline_text=placeholder, effort=self.effort)
            if self.cache.get(cache_key(self.model_id, req, job.rep)) is not None:
                continue  # already cached -> free
            n = self.client.count_tokens(req) if exact_tokens else _approx_tokens(req)
            (batched if self.batch and job.mode == "fresh" else sync).append(n)
        eb = estimate(self.model_id, batched, out_tokens, batch=True)
        es = estimate(self.model_id, sync, out_tokens, batch=False)
        return Estimate(
            self.model_id,
            eb.n_calls + es.n_calls,
            eb.input_tokens + es.input_tokens,
            eb.output_tokens + es.output_tokens,
            eb.usd + es.usd,
        )

    # ------------------------------------------------------------------- execute
    def _call(self, req: LLMRequest, rep: int, attempt: int) -> LLMResponse:
        key = cache_key(self.model_id, req, rep, attempt)
        hit = self.cache.get(key)
        if hit is not None:
            return hit
        check_budget(0.0, self.cache.total_spend())  # hard stop if the cap is already hit
        resp = self.client.complete(req)
        cost = call_cost(
            self.model_id,
            resp.input_tokens,
            resp.output_tokens,
            resp.cache_write_tokens,
            resp.cache_read_tokens,
        )
        self.cache.put(key, self.model_id, req, rep, attempt, resp, cost)
        self.calls_made += 1
        self.spend_this_run += cost
        return resp

    def _record(self, job: Job, req: LLMRequest, meta: dict, resp: LLMResponse, attempt: int):
        parsed = parse_output(resp.raw_text)
        error = parsed.error
        if resp.stop_reason == "refusal":
            error = f"refusal; {error or ''}".strip("; ")
        self.cache.put_record(
            {
                "run_id": self.run_id,
                "model_alias": self.alias,
                "model_id": resp.model_id or self.model_id,
                "ticker": job.ticker,
                "scenario": job.scenario,
                "condition": job.condition,
                "mode": job.mode,
                "rep": job.rep,
                "response_key": cache_key(self.model_id, req, job.rep, attempt),
                "valid": int(parsed.ok),
                "error": None if parsed.ok else error,
                "parsed_json": parsed.output.model_dump_json() if parsed.ok else None,
                "shock_position": meta.get("shock_position"),
            }
        )
        return parsed

    def run_job(self, job: Job, baseline_text: str | None = None) -> str | None:
        """Run one job with one retry on invalid output. Returns the valid raw JSON or None."""
        req, meta = build_request(job, baseline_text, effort=self.effort)
        for attempt in (0, 1):
            resp = self._call(req, job.rep, attempt)
            parsed = self._record(job, req, meta, resp, attempt)
            if parsed.ok:
                return resp.raw_text
        return None

    def run(self, jobs: list[Job], max_workers: int | None = None) -> dict:
        max_workers = max_workers or int(_req_cfg().get("max_workers", 4))
        t0 = time.time()
        if self.batch:
            self._run_batch_first_attempts(jobs)
        baselines: dict[tuple, str | None] = {}
        base_jobs = [j for j in jobs if j.scenario == BASE]
        other = [j for j in jobs if j.scenario != BASE]
        for group in (base_jobs, other):
            with ThreadPoolExecutor(max_workers=max_workers) as ex:
                futs = {}
                for j in group:
                    bt = baselines.get((j.ticker, j.rep)) if j.mode == "update" else None
                    if j.mode == "update" and bt is None:
                        continue  # baseline invalid -> cannot run the update turn
                    futs[ex.submit(self.run_job, j, bt)] = j
                for i, f in enumerate(as_completed(futs), 1):
                    j = futs[f]
                    try:
                        out = f.result()
                    except (BudgetExceeded, QuotaExhausted):
                        ex.shutdown(cancel_futures=True)
                        raise
                    except Exception as e:  # noqa: BLE001 — e.g. 503 after all retries
                        # Skip this job (nothing cached), keep going; a later run retries it.
                        self.skipped_errors = getattr(self, "skipped_errors", 0) + 1
                        print(f"  skipped {j.ticker}/{j.scenario}/{j.condition}/rep{j.rep}: "
                              f"{type(e).__name__}: {str(e)[:120]}")
                        continue
                    if j.scenario == BASE and j.condition == "explicit":
                        baselines[(j.ticker, j.rep)] = out
                    if i % 20 == 0:
                        print(f"  {i}/{len(futs)} done, ${self.spend_this_run:.3f} spent this run")
        return self.summary(jobs, time.time() - t0)

    # --------------------------------------------------------------------- batch
    def _run_batch_first_attempts(self, jobs: list[Job]) -> None:
        """Send uncached first attempts of fresh jobs through the Message Batches API (50%).

        Update-mode jobs and retries run synchronously afterwards.
        """
        from macroblind.llm.anthropic_client import AnthropicClient

        pending = {}
        for j in jobs:
            if j.mode != "fresh":
                continue
            req, _ = build_request(j, effort=self.effort)
            key = cache_key(self.model_id, req, j.rep, 0)
            if self.cache.get(key) is None:
                pending[f"r{len(pending)}"] = (key, req, j)
        if not pending:
            return
        client = self.client
        if not isinstance(client, AnthropicClient):
            raise NotImplementedError("Batch mode is implemented for Anthropic only.")
        check_budget(0.0, self.cache.total_spend())
        sdk = client._client
        batch = sdk.messages.batches.create(
            requests=[
                {"custom_id": cid, "params": AnthropicClient.build_params(self.model_id, req)}
                for cid, (_, req, _) in pending.items()
            ]
        )
        print(f"  batch {batch.id} submitted with {len(pending)} requests")
        while sdk.messages.batches.retrieve(batch.id).processing_status != "ended":
            time.sleep(BATCH_POLL_S)
        for res in sdk.messages.batches.results(batch.id):
            key, req, job = pending[res.custom_id]
            if res.result.type != "succeeded":
                continue  # will be retried synchronously by run_job
            m = res.result.message
            text = next((b.text for b in m.content if getattr(b, "type", None) == "text"), "")
            u = m.usage
            resp = LLMResponse(
                model_id=m.model,
                raw_text=text,
                input_tokens=u.input_tokens or 0,
                output_tokens=u.output_tokens or 0,
                cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
                cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
                stop_reason=m.stop_reason,
            )
            cost = call_cost(
                self.model_id,
                resp.input_tokens,
                resp.output_tokens,
                resp.cache_write_tokens,
                resp.cache_read_tokens,
                batch=True,
            )
            self.cache.put(key, self.model_id, req, job.rep, 0, resp, cost, batch=True)
            self.calls_made += 1
            self.spend_this_run += cost

    # ------------------------------------------------------------------- summary
    def summary(self, jobs: list[Job], seconds: float) -> dict:
        wanted = {(j.ticker, j.scenario, j.condition, j.mode, j.rep) for j in jobs}
        recs = [
            r
            for r in self.cache.records()
            if r["model_alias"] == self.alias
            and (r["ticker"], r["scenario"], r["condition"], r["mode"], r["rep"]) in wanted
        ]
        n_valid = sum(r["valid"] for r in recs)
        return {
            "run_id": self.run_id,
            "model_alias": self.alias,
            "model_id": self.model_id,
            "jobs": len(jobs),
            "records": len(recs),
            "valid": n_valid,
            "invalid_rate": None if not recs else round(1 - n_valid / len(recs), 4),
            "api_calls_made": self.calls_made,
            "spend_this_run_usd": round(self.spend_this_run, 4),
            "total_spend_usd": round(self.cache.total_spend(), 4),
            "seconds": round(seconds, 1),
        }


def save_run(meta: dict) -> Path:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = RUNS_DIR / f"{meta['run_id']}.json"
    path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def duration_note(n_calls: int, rpm: float | None, rpd: float | None) -> str:
    """Rough wall-clock estimate under free-tier limits (retries not included)."""
    if not n_calls:
        return "Duration: nothing to call."
    parts = []
    if rpm:
        parts.append(f"~{n_calls / rpm / 60:.1f} h at {rpm:g} requests/min")
    if rpd:
        parts.append(f"~{-(-n_calls // int(rpd))} day(s) at {rpd:g} requests/day")
    if not parts:
        return "Duration: no rate limits configured for this model."
    return "Duration: " + ", ".join(parts) + " (interrupted runs resume from the cache)."


def cli_run(args) -> int:
    universe = load_config("universe")
    tickers = args.tickers or all_tickers(universe)
    reps = args.reps or int(load_config("models")["reps"]["main"])
    jobs = plan_jobs(tickers, args.scenarios, args.conditions, args.mode, reps)
    entry = model_entry(args.model)
    if args.batch and entry["provider"] != "anthropic":
        print("--batch is only implemented for Anthropic models; run without --batch.")
        return 1
    runner = Runner(args.model, batch=args.batch)
    try:
        est = runner.estimate(jobs, exact_tokens=args.exact_tokens)
    except Exception as e:  # noqa: BLE001 — e.g. missing API key with --exact-tokens
        print(f"Could not estimate cost: {e}")
        return 1
    print(f"{len(jobs)} jobs planned ({len(tickers)} tickers, {reps} reps, mode={args.mode}).")
    print(est)
    print(duration_note(est.n_calls, entry.get("rpm"), entry.get("rpd")))
    print(
        f"Spent so far (all runs): ${runner.cache.total_spend():.2f} / "
        f"cap ${float(load_config('budget')['total_usd_cap']):.2f}"
    )
    try:
        check_budget(est.usd, runner.cache.total_spend())
    except BudgetExceeded as e:
        print(f"STOP: {e}")
        return 2
    if args.dry_run or est.n_calls == 0:
        print("Dry run: no API calls made." if args.dry_run else "Everything is cached.")
        if args.dry_run:
            return 0
    if not args.yes and est.n_calls > 0:
        if not sys.stdin.isatty():
            print("Confirmation required: re-run with --yes to proceed.")
            return 3
        if input("Proceed? [y/N] ").strip().lower() not in ("y", "yes"):
            print("Aborted.")
            return 3
    t0 = time.time()
    stopped = None
    try:
        summary = runner.run(jobs)
    except BudgetExceeded as e:
        print(f"STOP (budget): {e}")
        return 2
    except QuotaExhausted as e:
        stopped = str(e)
        print(f"PAUSED (quota): {e}\nRe-run the same command after the reset to continue.")
        summary = runner.summary(jobs, time.time() - t0)
    summary["stopped"] = stopped
    summary.update(
        {
            "estimate_usd": round(est.usd, 4),
            "estimate_vs_actual_pct": None
            if not est.usd or not runner.spend_this_run
            else round(100 * (runner.spend_this_run - est.usd) / est.usd, 1),
            "args": {
                "tickers": tickers,
                "scenarios": args.scenarios,
                "conditions": args.conditions,
                "mode": args.mode,
                "reps": reps,
                "batch": args.batch,
            },
        }
    )
    path = save_run(summary)
    print(json.dumps(summary, indent=2))
    print(f"Saved run summary -> {path}")
    return 0
