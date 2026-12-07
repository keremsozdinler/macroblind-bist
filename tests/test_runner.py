import json

import pytest

from macroblind.data.cards import CARDS_DIR
from macroblind.llm.base import LLMClient, LLMRequest, LLMResponse
from macroblind.llm.cache import ResponseCache
from macroblind.llm.cost import BudgetExceeded, call_cost, check_budget
from macroblind.runner import BASE, Runner, build_request, plan_jobs

VALID = {
    "rating": "HOLD",
    "target_price_try": 70.0,
    "expected_12m_return_pct": 5.0,
    "eps_next_fy_try": 9.0,
    "key_drivers": ["exports"],
    "macro_factors_considered": ["fx"],
    "rationale": "ok",
}

needs_cards = pytest.mark.skipif(
    not (CARDS_DIR / "FROTO.json").exists(), reason="company cards not built"
)


class FakeClient(LLMClient):
    provider = "fake"
    model_id = "gemini-3.5-flash-lite"

    def __init__(self, outputs=None):
        self.calls = 0
        self.outputs = outputs  # optional list of raw texts returned in order

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        text = json.dumps(VALID)
        if self.outputs:
            text = self.outputs.pop(0)
        return LLMResponse(self.model_id, text, input_tokens=1000, output_tokens=500)

    def count_tokens(self, request: LLMRequest) -> int:
        return 1000


def test_plan_jobs_fresh_shares_baseline():
    jobs = plan_jobs(["A", "B"], ["S1", "P0"], ["explicit", "implicit"], "fresh", 2)
    # per ticker x rep x condition: 1 baseline + 2 scenarios
    assert len(jobs) == 2 * 2 * 2 * 3
    assert sum(j.scenario == BASE for j in jobs) == 8


def test_plan_jobs_update():
    jobs = plan_jobs(["A"], ["S1", "S6"], ["explicit"], "update", 1)
    assert [(j.scenario, j.mode) for j in jobs] == [
        (BASE, "fresh"),
        ("S1", "update"),
        ("S6", "update"),
    ]


def test_call_cost():
    # haiku: $0.10 in / $0.50 out per 1M
    assert call_cost("claude-haiku-5-5", 1_000_000, 1_000_000) == pytest.approx(0.60)
    assert call_cost("claude-haiku-5-5", 1_000_000, 0, batch=True) == pytest.approx(0.05)


def test_budget_check():
    from macroblind.config import load_config

    cap = float(load_config("budget")["total_usd_cap"])
    with pytest.raises(BudgetExceeded):
        check_budget(cap / 2 + 1, cap / 2)
    check_budget(cap / 4, cap / 4)


@needs_cards
def test_runner_caches_and_resumes(tmp_path):
    cache = ResponseCache(tmp_path / "c.sqlite")
    jobs = plan_jobs(["FROTO"], ["S1", "P0"], ["explicit", "implicit"], "fresh", 1)
    fake = FakeClient()
    s1 = Runner("flash-lite", cache=cache, client=fake).run(jobs, max_workers=2)
    assert fake.calls == len(jobs) == 6
    assert s1["valid"] == 6 and s1["invalid_rate"] == 0
    fake2 = FakeClient()
    s2 = Runner("flash-lite", cache=cache, client=fake2).run(jobs, max_workers=2)
    assert fake2.calls == 0  # fully cached
    assert s2["spend_this_run_usd"] == 0


@needs_cards
def test_runner_retries_invalid_once(tmp_path):
    cache = ResponseCache(tmp_path / "c.sqlite")
    jobs = plan_jobs(["FROTO"], [], ["explicit"], "fresh", 1)  # just the baseline
    fake = FakeClient(outputs=["not json", "still not json"])
    s = Runner("flash-lite", cache=cache, client=fake).run(jobs)
    assert fake.calls == 2
    assert s["valid"] == 0 and s["invalid_rate"] == 1.0
    rec = cache.records()[0]
    assert rec["error"].startswith("json")


@needs_cards
def test_batch_estimate_discounts_only_fresh_jobs(tmp_path, monkeypatch):
    # Batch pricing only exists for the (paid, optional) Anthropic provider: stub its entry.
    import macroblind.runner as runner_mod

    entry = {"provider": "anthropic", "model_id": "claude-haiku-5-5"}
    monkeypatch.setattr(runner_mod, "model_entry", lambda alias: entry)
    monkeypatch.setattr(runner_mod, "effort_for", lambda alias: "medium")
    cache = ResponseCache(tmp_path / "c.sqlite")
    fresh = plan_jobs(["FROTO"], ["S1"], ["explicit"], "fresh", 1)
    upd = [j for j in plan_jobs(["FROTO"], ["S1"], ["explicit"], "update", 1) if j.mode == "update"]
    r_sync = Runner("haiku", cache=cache, client=FakeClient(), batch=False)
    r_batch = Runner("haiku", cache=cache, client=FakeClient(), batch=True)
    assert r_batch.estimate(fresh).usd == pytest.approx(0.5 * r_sync.estimate(fresh).usd)
    assert r_batch.estimate(upd).usd == pytest.approx(r_sync.estimate(upd).usd)


@needs_cards
def test_update_request_has_three_turns():
    from macroblind.runner import Job

    req, _ = build_request(Job("FROTO", "S1", "explicit", "update", 0), baseline_text="{}")
    assert [m.role for m in req.messages] == ["user", "assistant", "user"]
    assert req.messages[0].cache_after_block == 0


@needs_cards
def test_implicit_baseline_and_shock_differ_by_one_headline():
    from macroblind.runner import Job

    base, _ = build_request(Job("FROTO", BASE, "implicit", "fresh", 0))
    shock, meta = build_request(Job("FROTO", "S1", "implicit", "fresh", 0))
    b = base.messages[0].blocks[1].splitlines()
    s = shock.messages[0].blocks[1].splitlines()
    assert base.messages[0].blocks[0] == shock.messages[0].blocks[0]  # same card block
    diff = [i for i, (x, y) in enumerate(zip(b, s, strict=True)) if x != y]
    assert len(diff) == 1 and "CBRT" in s[diff[0]]


@needs_cards
def test_anonymous_card_has_no_name_or_ticker():
    from macroblind.runner import Job

    req, _ = build_request(Job("FROTO", "S6", "anonymous", "fresh", 0))
    text = "\n".join(m.text for m in req.messages)
    assert "FROTO" not in text and "Ford" not in text and "Company A" in text
