"""Command-line interface: `python -m macroblind <command> ...`."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from macroblind import __version__

DISCLAIMER = "Academic benchmark. Outputs are NOT investment advice."


def _csv(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="macroblind",
        description=(
            "MacroBlind-BIST: do LLM equity-analyst agents correctly incorporate macro "
            f"shocks? {DISCLAIMER}"
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    data = sub.add_parser("data", help="Fetch prices/financials and build company cards (Phase 1)")
    data.add_argument("--tickers", type=_csv, default=None, help="Comma-separated tickers")
    data.add_argument("--snapshot", default=None, help="YYYY-MM-DD (default: universe.yaml)")
    data.add_argument("--refresh", action="store_true", help="Ignore the raw-data cache")
    data.add_argument("--macro", action="store_true", help="Also fetch EVDS macro series")

    run = sub.add_parser("run", help="Run the experiment (Phase 2/4)")
    run.add_argument("--model", required=True, help="Model alias from config/models.yaml")
    run.add_argument("--scenarios", type=_csv, required=True, help="e.g. S1,S6,P0")
    run.add_argument("--tickers", type=_csv, default=None, help="Default: full universe")
    run.add_argument("--reps", type=int, default=None, help="Repetitions per condition")
    run.add_argument(
        "--conditions",
        type=_csv,
        default=["explicit", "implicit"],
        help="explicit,implicit,anonymous",
    )
    run.add_argument("--mode", choices=["fresh", "update"], default="fresh")
    run.add_argument("--batch", action="store_true", help="Use the Message Batches API")
    run.add_argument("--yes", action="store_true", help="Skip the cost confirmation prompt")
    run.add_argument("--dry-run", action="store_true", help="Only print the cost estimate")
    run.add_argument(
        "--exact-tokens",
        action="store_true",
        help="Count input tokens with the provider's (free) token-count API instead of a "
        "character-based approximation (needs the API key)",
    )

    sub.add_parser("list-models", help="List Gemini models available to your API key")

    es = sub.add_parser("evds-search", help="Search EVDS series codes by keyword (needs key)")
    es.add_argument("keyword")

    sub.add_parser("groundtruth", help="Event study and beta estimates (Phase 3)")
    sub.add_parser("report", help="Rebuild all metric tables and figures (Phase 5)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "data":
        return _cmd_data(args)
    if args.command == "run":
        from macroblind.runner import cli_run

        return cli_run(args)
    if args.command == "report":
        from macroblind.report import build_report

        for line in build_report():
            print(line)
        return 0
    if args.command == "groundtruth":
        from macroblind.groundtruth.pipeline import run_groundtruth

        for line in run_groundtruth():
            print(line)
        return 0
    if args.command == "list-models":
        from macroblind.config import load_config
        from macroblind.llm.gemini_client import GeminiClient

        configured = {m["model_id"] for m in load_config("models")["models"].values()}
        try:
            models = GeminiClient("unused").list_models()
        except RuntimeError as e:  # missing key
            print(e)
            return 1
        for m in models:
            mark = "  <- configured" if m["id"] in configured else ""
            print(f"{m['id']:40s} {m['display_name'] or ''}{mark}")
        missing = (
            configured
            - {m["id"] for m in models}
            - {
                v["model_id"]
                for v in load_config("models")["models"].values()
                if v["provider"] != "google"
            }
        )
        if missing:
            print(f"\nConfigured but NOT available to this key: {', '.join(sorted(missing))}")
        return 0
    if args.command == "evds-search":
        from macroblind.data.macro import search_series

        print(search_series(args.keyword).to_string())
        return 0
    print(f"`{args.command}` is not implemented yet.")
    return 1


def _cmd_data(args: argparse.Namespace) -> int:
    from datetime import date

    from macroblind.data.build import build_all

    snapshot = date.fromisoformat(args.snapshot) if args.snapshot else None
    summary = build_all(args.tickers, snapshot=snapshot, refresh=args.refresh)
    ok = sum(r["ok"] for r in summary)
    print(f"Company cards: {ok}/{len(summary)} OK -> data/company_cards/_build_report.md")
    for r in summary:
        if not r["ok"]:
            print(f"  {r['ticker']}: ERROR {r['error']}")
        elif r["missing"]:
            print(f"  {r['ticker']}: missing {', '.join(r['missing'])}")
    if args.macro:
        from macroblind.data.macro import fetch_macro

        print(fetch_macro())
    return 0 if ok == len(summary) else 1
