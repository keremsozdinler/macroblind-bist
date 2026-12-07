"""SQLite response cache + spend ledger (SPEC §7).

Key = sha256(model_id + canonical request JSON) + repetition index. Re-running a finished
job costs nothing and an interrupted run resumes where it stopped.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from dataclasses import asdict
from pathlib import Path

from macroblind.config import PROJECT_ROOT
from macroblind.llm.base import LLMRequest, LLMResponse

DEFAULT_DB = PROJECT_ROOT / "data" / "cache" / "responses.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS responses (
    key TEXT PRIMARY KEY,
    model_id TEXT NOT NULL,
    prompt_hash TEXT NOT NULL,
    rep INTEGER NOT NULL,
    attempt INTEGER NOT NULL,
    request_json TEXT NOT NULL,
    response_model_id TEXT,
    raw_text TEXT,
    input_tokens INTEGER,
    output_tokens INTEGER,
    cache_read_tokens INTEGER,
    cache_write_tokens INTEGER,
    stop_reason TEXT,
    cost_usd REAL NOT NULL,
    batch INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS records (
    run_id TEXT NOT NULL,
    model_alias TEXT NOT NULL,
    model_id TEXT NOT NULL,
    ticker TEXT NOT NULL,
    scenario TEXT NOT NULL,      -- 'BASE' for baselines
    condition TEXT NOT NULL,     -- explicit | implicit | anonymous
    mode TEXT NOT NULL,          -- fresh | update
    rep INTEGER NOT NULL,
    response_key TEXT,
    valid INTEGER NOT NULL,
    error TEXT,
    parsed_json TEXT,
    shock_position INTEGER,
    PRIMARY KEY (model_alias, ticker, scenario, condition, mode, rep)
);
"""


def request_to_json(model_id: str, request: LLMRequest) -> str:
    d = {"model_id": model_id, **asdict(request)}
    return json.dumps(d, sort_keys=True, ensure_ascii=False)


def prompt_hash(model_id: str, request: LLMRequest) -> str:
    return hashlib.sha256(request_to_json(model_id, request).encode("utf-8")).hexdigest()


def cache_key(model_id: str, request: LLMRequest, rep: int, attempt: int = 0) -> str:
    return f"{prompt_hash(model_id, request)}:{rep}:{attempt}"


class ResponseCache:
    def __init__(self, path: Path = DEFAULT_DB):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    # ---------------------------------------------------------------- responses
    def get(self, key: str) -> LLMResponse | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT response_model_id, raw_text, input_tokens, output_tokens, "
                "cache_read_tokens, cache_write_tokens, stop_reason FROM responses WHERE key=?",
                (key,),
            ).fetchone()
        if row is None:
            return None
        return LLMResponse(
            model_id=row[0],
            raw_text=row[1] or "",
            input_tokens=row[2] or 0,
            output_tokens=row[3] or 0,
            cache_read_tokens=row[4] or 0,
            cache_write_tokens=row[5] or 0,
            stop_reason=row[6],
            extra={"cached": True},
        )

    def put(
        self,
        key: str,
        model_id: str,
        request: LLMRequest,
        rep: int,
        attempt: int,
        resp: LLMResponse,
        cost_usd: float,
        batch: bool = False,
    ) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO responses (key, model_id, prompt_hash, rep, attempt, "
                "request_json, response_model_id, raw_text, input_tokens, output_tokens, "
                "cache_read_tokens, cache_write_tokens, stop_reason, cost_usd, batch) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    key,
                    model_id,
                    prompt_hash(model_id, request),
                    rep,
                    attempt,
                    request_to_json(model_id, request),
                    resp.model_id,
                    resp.raw_text,
                    resp.input_tokens,
                    resp.output_tokens,
                    resp.cache_read_tokens,
                    resp.cache_write_tokens,
                    resp.stop_reason,
                    cost_usd,
                    int(batch),
                ),
            )
            self._conn.commit()

    def total_spend(self) -> float:
        with self._lock:
            (v,) = self._conn.execute("SELECT COALESCE(SUM(cost_usd),0) FROM responses").fetchone()
        return float(v)

    def spend_since(self, since_iso: str) -> float:
        with self._lock:
            (v,) = self._conn.execute(
                "SELECT COALESCE(SUM(cost_usd),0) FROM responses WHERE created_at >= ?",
                (since_iso,),
            ).fetchone()
        return float(v)

    # ------------------------------------------------------------------ records
    def put_record(self, rec: dict) -> None:
        cols = (
            "run_id model_alias model_id ticker scenario condition mode rep response_key "
            "valid error parsed_json shock_position"
        ).split()
        with self._lock:
            self._conn.execute(
                f"INSERT OR REPLACE INTO records ({','.join(cols)}) "
                f"VALUES ({','.join('?' * len(cols))})",
                tuple(rec.get(c) for c in cols),
            )
            self._conn.commit()

    def records(self) -> list[dict]:
        with self._lock:
            cur = self._conn.execute("SELECT * FROM records")
            names = [d[0] for d in cur.description]
            return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]

    def close(self) -> None:
        self._conn.close()
