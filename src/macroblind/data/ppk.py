"""CBRT (TCMB) policy-rate decisions.

Source: the CBRT "1 Week Repo" rate history page. It lists only the dates on which the
one-week repo lending rate CHANGED, and those dates are *effective* dates (typically the
business day after the MPC announcement). Hold decisions and survey expectations needed for
the surprise table (`data/events/ppk_surprises.csv`) come from the MPC meeting calendar and
the EVDS Survey of Market Participants (Phase 3).
"""

from __future__ import annotations

import io
from datetime import date

import pandas as pd

from macroblind.config import PROJECT_ROOT

REPO_URL = (
    "https://www.tcmb.gov.tr/wps/wcm/connect/EN/TCMB+EN/Main+Menu/Core+Functions/"
    "Monetary+Policy/Central+Bank+Interest+Rates/1+Week+Repo"
)
EVENTS_DIR = PROJECT_ROOT / "data" / "events"
USER_AGENT = "macroblind-bist research script (academic benchmark)"


def parse_repo_table(html: str) -> pd.DataFrame:
    tables = pd.read_html(io.StringIO(html))
    t = max(tables, key=len).iloc[:, [0, 2]]
    t.columns = ["effective_date", "policy_rate_pct"]
    t = t[pd.to_datetime(t["effective_date"], format="%d.%m.%Y", errors="coerce").notna()].copy()
    t["effective_date"] = pd.to_datetime(t["effective_date"], format="%d.%m.%Y").dt.date
    t["policy_rate_pct"] = pd.to_numeric(t["policy_rate_pct"], errors="coerce")
    t = t.dropna().sort_values("effective_date").reset_index(drop=True)
    t["change_bp"] = (t["policy_rate_pct"].diff() * 100).round().astype("Int64")
    t["source"] = "CBRT 1-week repo history page"
    return t


def fetch_rate_changes(save: bool = True) -> pd.DataFrame:
    import requests
    import truststore

    truststore.inject_into_ssl()
    r = requests.get(REPO_URL, timeout=30, headers={"User-Agent": USER_AGENT})
    r.raise_for_status()
    df = parse_repo_table(r.text)
    if save:
        EVENTS_DIR.mkdir(parents=True, exist_ok=True)
        out = df.copy()
        out["retrieved"] = date.today().isoformat()
        out.to_csv(EVENTS_DIR / "ppk_rate_changes.csv", index=False)
    return df
