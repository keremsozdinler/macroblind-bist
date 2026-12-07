import subprocess
import sys

import pytest

from macroblind.cli import build_parser, main
from macroblind.config import CONFIG_FILES, all_tickers, load_config
from macroblind.parse import parse_output

VALID = {
    "rating": "BUY",
    "target_price_try": 52.5,
    "expected_12m_return_pct": 18.0,
    "eps_next_fy_try": 6.1,
    "key_drivers": ["net interest margin recovery"],
    "macro_factors_considered": ["interest_rates", "inflation"],
    "rationale": "Short rationale.",
}


@pytest.mark.parametrize("name", CONFIG_FILES)
def test_configs_load(name):
    assert isinstance(load_config(name), dict)


def test_universe_has_30_unique_tickers():
    tickers = all_tickers(load_config("universe"))
    assert len(tickers) == 30
    assert len(set(tickers)) == 30


def test_scenarios_codes():
    assert set(load_config("scenarios")["scenarios"]) == {f"S{i}" for i in range(1, 8)} | {"P0"}


def test_cli_help_module():
    r = subprocess.run(
        [sys.executable, "-m", "macroblind", "--help"], capture_output=True, text=True
    )
    assert r.returncode == 0
    assert "run" in r.stdout and "report" in r.stdout


def test_cli_run_args():
    args = build_parser().parse_args(
        [
            "run",
            "--model",
            "haiku",
            "--scenarios",
            "S1,P0",
            "--tickers",
            "AKBNK,FROTO",
            "--reps",
            "2",
        ]
    )
    assert args.scenarios == ["S1", "P0"]
    assert args.tickers == ["AKBNK", "FROTO"]
    assert args.reps == 2


def test_cli_no_command_prints_help():
    assert main([]) == 0


def test_parse_valid():
    r = parse_output(VALID)
    assert r.ok and r.output.target_price_try == 52.5


def test_parse_valid_json_string():
    import json

    assert parse_output(json.dumps(VALID)).ok


@pytest.mark.parametrize(
    "patch",
    [
        {"rating": "STRONG BUY"},
        {"target_price_try": -1},
        {"macro_factors_considered": ["weather"]},
        {"rationale": "word " * 151},
        {"unexpected_field": 1},
    ],
)
def test_parse_invalid(patch):
    assert not parse_output({**VALID, **patch}).ok


def test_parse_bad_json():
    r = parse_output("{not json")
    assert not r.ok and r.error.startswith("json")
