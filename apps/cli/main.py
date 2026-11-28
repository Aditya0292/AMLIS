"""AMLIS command-line entry point. Paper trading only (DEMO mode)."""

from __future__ import annotations

import argparse
from pathlib import Path

MODE = "DEMO"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="amlis", description="AMLIS decision-support CLI (DEMO mode only)")
    parser.add_argument("--version", action="store_true", help="print version and mode")
    commands = parser.add_subparsers(dest="command")
    ledger = commands.add_parser("ledger").add_subparsers(dest="ledger", required=True)
    verify = ledger.add_parser("verify", help="verify a SQLite audit chain without writing")
    verify.add_argument("path", type=Path)
    verify.add_argument("--expected-head")
    reports = commands.add_parser("report").add_subparsers(dest="report", required=True)
    quant = reports.add_parser("quant", help="run the frozen SPY quant benchmark")
    quant.add_argument("--bars", type=Path, help="360 daily SPY closes in OHLCVBar CSV format")
    quant.add_argument("--registry", type=Path, default=Path("artifacts/quant"))
    quant.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    research = reports.add_parser("research", help="run the local mock research benchmark")
    research.add_argument("--arm", choices=("all", "single", "vote", "debate"), default="all")
    research.add_argument("--audit", type=Path, default=Path("artifacts/research.db"))
    research.add_argument("--disable-research", action="store_true", help="exercise the research kill switch")
    routing = reports.add_parser("routing", help="evaluate bounded offline routing policies")
    routing.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    routing.add_argument("--registry", type=Path, help="durable registry directory on a local filesystem")
    args = parser.parse_args(argv)
    if args.command == "ledger":
        from sqlite3 import Error as DatabaseError

        from services.ledger.audit import verify_existing

        try:
            print(f"Verified audit head {verify_existing(args.path, args.expected_head)}")
        except (OSError, ValueError, DatabaseError) as error:
            parser.exit(2, f"ledger verify: {error}\n")
        return 0
    if args.command == "report" and args.report == "routing":
        from sqlite3 import Error as DatabaseError
        from tempfile import mkdtemp

        from apps.cli.routing import routing_benchmark

        try:
            registry = args.registry if args.registry is not None else Path(mkdtemp(prefix="amlis-routing-"))
            print(f"Routing artifacts {registry.resolve()}", flush=True)
            print(routing_benchmark(registry, args.device))
        except (ValueError, OSError, ImportError, DatabaseError) as error:
            parser.exit(2, f"routing benchmark: {error}\n")
        return 0
    if args.command == "report" and args.report == "research":
        from sqlite3 import Error as DatabaseError

        from apps.cli.research import research_benchmark

        try:
            args.audit.parent.mkdir(parents=True, exist_ok=True)
            print(research_benchmark(args.arm, args.audit, enabled=not args.disable_research))
        except (ValueError, OSError, ImportError, DatabaseError) as error:
            parser.exit(2, f"research benchmark: {error}\n")
        return 0
    if args.command == "report":
        from apps.cli.quant import benchmark, read_bars, synthetic_bars
        from libs.common.model_registry import ModelRegistry

        try:
            bars = read_bars(args.bars) if args.bars else synthetic_bars()
            print(
                benchmark(
                    bars,
                    ModelRegistry(args.registry),
                    args.device,
                    str(args.bars) if args.bars else "synthetic seed 17",
                )
            )
        except (ValueError, OSError, ImportError) as error:
            parser.exit(2, f"quant benchmark: {error}\n")
        return 0
    if args.version:
        print(f"amlis 0.1.0 [{MODE}]")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
