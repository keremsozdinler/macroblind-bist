"""Loading of YAML config files from `config/`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "config"

CONFIG_FILES = (
    "universe",
    "scenarios",
    "expected_signs",
    "models",
    "pricing",
    "budget",
    "macro_series",
)


def load_config(name: str, config_dir: Path = CONFIG_DIR) -> dict[str, Any]:
    """Load `config/<name>.yaml` and return it as a dict (empty file -> {})."""
    path = config_dir / f"{name}.yaml"
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data or {}


def all_tickers(universe: dict[str, Any]) -> list[str]:
    """Flatten the sector -> tickers mapping into a single list (order preserved)."""
    return [t for tickers in universe["sectors"].values() for t in tickers]


def ticker_sector(universe: dict[str, Any]) -> dict[str, str]:
    return {t: sector for sector, tickers in universe["sectors"].items() for t in tickers}
