"""TCMB EVDS macro series (requires a free EVDS_API_KEY in .env)."""

from __future__ import annotations

import os
from datetime import date

import pandas as pd

from macroblind.config import PROJECT_ROOT, load_config

MACRO_DIR = PROJECT_ROOT / "data" / "raw" / "macro"


def _api():
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env")
    key = os.getenv("EVDS_API_KEY")
    if not key:
        raise RuntimeError(
            "EVDS_API_KEY is not set. Get a free key at https://evds3.tcmb.gov.tr and add it to "
            ".env (see .env.example)."
        )
    from evds import evdsAPI

    return evdsAPI(key, lang="ENG")


def search_series(keyword: str) -> pd.DataFrame:
    """Search EVDS data groups by keyword and list their series codes (for verification)."""
    api = _api()
    groups = api.get_sub_categories(detail=True)
    hits = groups[groups.apply(lambda r: keyword.lower() in " ".join(map(str, r)).lower(), axis=1)]
    out = []
    for code in hits.get("DATAGROUP_CODE", []):
        s = api.get_series(code, detail=True)
        s["DATAGROUP_CODE"] = code
        out.append(s)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def fetch_macro(end: date | None = None) -> str:
    """Download every configured series that has a code; returns a short status text."""
    cfg = load_config("macro_series")
    try:
        api = _api()
    except RuntimeError as e:
        return f"[macro] skipped: {e}"
    MACRO_DIR.mkdir(parents=True, exist_ok=True)
    start = pd.Timestamp(cfg["start_date"]).strftime("%d-%m-%Y")
    end_s = (end or date.today()).strftime("%d-%m-%Y")
    lines = []
    for name, s in cfg["series"].items():
        if not s.get("code"):
            lines.append(f"[macro] {name}: no code configured")
            continue
        try:
            df = api.get_data([s["code"]], startdate=start, enddate=end_s)
            df.to_csv(MACRO_DIR / f"{name}.csv", index=False)
            flag = "" if s.get("verified") else " (UNVERIFIED code)"
            lines.append(f"[macro] {name}: {len(df)} rows{flag}")
        except Exception as e:  # noqa: BLE001
            lines.append(f"[macro] {name}: ERROR {e}")
    return "\n".join(lines)
