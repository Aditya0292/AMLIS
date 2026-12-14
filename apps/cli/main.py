"""AMLIS command-line entry point. Paper trading only (DEMO mode)."""

from __future__ import annotations

import argparse
from pathlib import Path

MODE = "DEMO"


def _read_env_setting(path: Path, key: str) -> str:
    if not path.is_file():
        raise ValueError(f"Missing {path} for {key}")
    values = [
        value.strip().strip("\"'")
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        for name, sep, value in (line.partition("="),)
        if sep and name.strip() == key
    ]
    if len(values) != 1 or not values[0] or any(ch.isspace() for ch in values[0]):
        raise ValueError(f"Set exactly one {key} in the ignored local {path} file")
    return values[0]


def _build_hosted_provider(args: argparse.Namespace) -> object | None:
    if args.hosted_provider is None:
        return None
    from services.llm_research.free_hosted import (
        DEFAULT_FREE_MODELS,
        FreeHostedProvider,
        QuotaGuard,
        http_hosted_transport,
    )

    name = str(args.hosted_provider)
    model = str(args.hosted_model or DEFAULT_FREE_MODELS[name])
    env_path = Path(".env")
    env_keys = {
        "groq": "GROQ_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
        "cloudflare": "CLOUDFLARE_API_TOKEN",
    }
    api_key = _read_env_setting(env_path, env_keys[name])
    account_id = _read_env_setting(env_path, "CLOUDFLARE_ACCOUNT_ID") if name == "cloudflare" else ""
    transport = http_hosted_transport(name, api_key, account_id=account_id)
    return FreeHostedProvider(
        name,
        model,
        transport,
        billing_disabled_confirmed=bool(args.confirm_billing_disabled),
        quota=QuotaGuard(int(args.hosted_quota)),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="amlis", description="AMLIS decision-support CLI (DEMO mode only)")
    parser.add_argument("--version", action="store_true", help="print version and mode")
    commands = parser.add_subparsers(dest="command")
    health = commands.add_parser("health", help="probe a pinned paper ledger and optional local services")
    health.add_argument("paper_db", type=Path)
    health.add_argument("--expected-head", required=True)
    health.add_argument("--model-port", type=int)
    health.add_argument("--model-sha256")
    health.add_argument("--research-db", type=Path)
    health.add_argument("--research-head")
    paper = commands.add_parser("paper").add_subparsers(dest="paper", required=True)
    trial = paper.add_parser("demo", help="submit a synthetic SPY paper order")
    trial.add_argument("--db", type=Path, required=True)
    trial.add_argument("--id", required=True)
    trial.add_argument("--mode", choices=("DEMO", "LIVE"), default="DEMO")
    trial.add_argument("--scenario", choices=("pass", "flag", "reduce", "abstain", "halt"), default="pass")
    from libs.contracts import CoordinationMode

    showcase = commands.add_parser("demo", help="run a complete offline paper desk demonstration")
    showcase.add_argument("--db", type=Path, help="new paper ledger path")
    showcase.add_argument(
        "--coordination", choices=tuple(CoordinationMode), default=CoordinationMode.QUANT_ONLY
    )
    desk_cmd = commands.add_parser("desk", help="launch the interactive user-logged-in hedge-fund desk")
    desk_cmd.add_argument("--user", help="user profile ID to sign in directly")
    desk_cmd.add_argument(
        "--workspace",
        type=Path,
        default=Path("artifacts/users"),
        help="directory for per-user ledgers and runs",
    )
    inspect_cmd = commands.add_parser("inspect", help="inspect a recorded agent report from a run or ledger")
    inspect_cmd.add_argument("target", type=Path, help="run directory or paper.db path")
    inspect_cmd.add_argument("--agent", help="agent role name (e.g. bull, facilitator)")
    run = commands.add_parser("run", help="train, debate and verify the offline synthetic paper pipeline")
    run.add_argument("--output", type=Path, required=True, help="new directory for the complete run")
    run.add_argument("--run-id", default="synthetic-paper-v1")
    run.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    run.add_argument("--format", choices=("text", "json"), default="text")
    replay = commands.add_parser("replay", help="run the integrated synthetic SPY paper replay")
    replay.add_argument("--output", type=Path, required=True, help="new directory for replay evidence")
    replay.add_argument("--run-id", required=True)
    replay.add_argument("--tape", type=Path, help="existing response tape to replay")
    replay.add_argument("--tape-sha256", help="pinned SHA-256 of the supplied tape")
    replay.add_argument(
        "--quant-registry", type=Path, help="registry containing the trained synthetic bundle"
    )
    replay.add_argument("--quant-sha256", help="pinned SHA-256 of the trained synthetic bundle")
    replay.add_argument("--snapshot-sha256", help="pinned synthetic bars in the same registry")
    for target in (run, replay):
        target.add_argument(
            "--hosted-provider",
            choices=("groq", "openrouter", "cloudflare"),
            help="opt-in free hosted provider for synthetic research",
        )
        target.add_argument("--hosted-model", help="allowlisted free model override")
        target.add_argument(
            "--confirm-billing-disabled",
            action="store_true",
            help="confirm the hosted account cannot incur billed spend",
        )
        target.add_argument(
            "--hosted-quota",
            type=int,
            default=32,
            help="maximum hosted calls reserved for this run (including retries)",
        )
    route = paper.add_parser("route", help="select a static offline research mode")
    route.add_argument("--coordination", choices=tuple(CoordinationMode), required=True)
    route.add_argument("--calendar-csv", type=Path, help="preview prefetch for a point-in-time calendar CSV")
    route.add_argument("--as-of", help="timezone-aware ISO timestamp for the calendar preview")
    route.add_argument("--lead-minutes", type=int, default=30, help="look ahead this far for known schedules")
    for command in ("halt", "resume"):
        control = paper.add_parser(command, help=f"{command} the persistent paper account")
        control.add_argument("--db", type=Path, required=True)
    ledger = commands.add_parser("ledger").add_subparsers(dest="ledger", required=True)
    verify = ledger.add_parser("verify", help="verify a SQLite audit chain without writing")
    verify.add_argument("path", type=Path)
    verify.add_argument("--expected-head")
    data_cmd = commands.add_parser("data").add_subparsers(dest="data", required=True)
    ingest_cmd = data_cmd.add_parser("ingest", help="ingest point-in-time market CSV bars into SQLite")
    ingest_cmd.add_argument("csv_path", type=Path)
    ingest_cmd.add_argument("--db", type=Path, required=True)
    ingest_cmd.add_argument("--as-of", required=True, help="timezone-aware ISO ingest cutoff")
    ingest_cmd.add_argument("--tz", default="UTC", help="default timezone for naive CSV timestamps")
    massive_cmd = data_cmd.add_parser(
        "ingest-massive", help="ingest a private Massive aggregate bars.json into SQLite"
    )
    massive_cmd.add_argument("json_path", type=Path)
    massive_cmd.add_argument("--db", type=Path, required=True)
    massive_cmd.add_argument("--as-of", required=True, help="timezone-aware ISO ingest cutoff")
    system1 = commands.add_parser("system1").add_subparsers(dest="system1", required=True)
    dataset = system1.add_parser("dataset", help="export a point-in-time dataset from a pinned audit ledger")
    dataset.add_argument("path", type=Path)
    dataset.add_argument("--expected-head", required=True)
    dataset.add_argument("--code-version", required=True)
    dataset.add_argument("--validation-start", required=True)
    dataset.add_argument("--test-start", required=True)
    dataset.add_argument("--embargo-seconds", type=int, required=True)
    dataset.add_argument("--output", type=Path, required=True)
    train = system1.add_parser("train", help="fine-tune a verified local System 1 checkpoint on CUDA")
    train.add_argument("dataset", type=Path)
    train.add_argument("--dataset-sha256", required=True)
    train.add_argument("--base", type=Path, required=True)
    train.add_argument("--run-dir", type=Path, required=True)
    train.add_argument(
        "--task",
        choices=("router_escalation", "event_severity", "verifier_grounding", "compliance_check"),
        required=True,
    )
    train.add_argument("--seed", type=int, required=True)
    train.add_argument("--epochs", type=int, default=4)
    train.add_argument("--cpu-optimizer", action="store_true", help="offload AdamW state to host memory")
    server = system1.add_parser("serve", help="serve a verified System 1 advisory on loopback")
    server.add_argument("run_dir", type=Path)
    server.add_argument("--manifest-sha256", required=True)
    server.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    server.add_argument("--port", type=int, default=8091)
    evaluate = system1.add_parser("evaluate", help="evaluate a verified checkpoint on its held-out split")
    evaluate.add_argument("run_dir", type=Path)
    evaluate.add_argument("--dataset", type=Path, required=True)
    evaluate.add_argument("--manifest-sha256", required=True)
    evaluate.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    evaluate.add_argument("--output", type=Path, required=True)
    reports = commands.add_parser("report").add_subparsers(dest="report", required=True)
    market_sample = reports.add_parser("market-sample", help="capture an ignored private SPY data sample")
    from datetime import date

    market_sample.add_argument("--start", type=date.fromisoformat, required=True)
    market_sample.add_argument("--end", type=date.fromisoformat, required=True)
    market_sample.add_argument("--output", type=Path, required=True)
    reports.add_parser("assurance", help="compare offline abstention and forced calls")
    drift = reports.add_parser("drift", help="compare two windows of settled observations")
    drift.add_argument("path", type=Path)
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
    if args.command == "run":
        import json
        from sqlite3 import Error as DatabaseError
        from sys import stderr
        from typing import cast

        from apps.cli.run import run_sample, terminal_summary
        from services.llm_research.provider import Provider

        try:
            provider = cast(Provider | None, _build_hosted_provider(args))
            if args.format == "text":
                print(
                    "AMLIS | Training the synthetic ensemble and replaying the research graph...",
                    file=stderr,
                )
            run_evidence = run_sample(args.output, args.run_id, args.device, provider=provider)
            if args.format == "json":
                print(json.dumps(run_evidence, sort_keys=True))
            else:
                print(terminal_summary(args.output, args.run_id, str(run_evidence["ledger_head"])))
            return 0
        except ImportError:
            parser.exit(
                2,
                'Install the research and quant extras with pip install ".[research,quant]".\n',
            )
        except (OSError, ValueError, RuntimeError, DatabaseError) as error:
            parser.exit(2, f"synthetic run halted: {error}\n")
    if args.command == "replay":
        import json
        from sqlite3 import Error as DatabaseError
        from typing import cast

        from apps.cli.replay import run_replay
        from services.llm_research.provider import Provider

        try:
            provider = cast(Provider | None, _build_hosted_provider(args))
            print(
                json.dumps(
                    run_replay(
                        args.output,
                        args.run_id,
                        tape=args.tape,
                        tape_hash=args.tape_sha256,
                        quant_registry=args.quant_registry,
                        quant_hash=args.quant_sha256,
                        snapshot_hash=args.snapshot_sha256,
                        provider=provider,
                    )
                )
            )
            return 0
        except (OSError, ValueError, RuntimeError, DatabaseError) as error:
            parser.exit(2, f"synthetic replay halted: {error}\n")
    if args.command == "data":
        import json
        from datetime import datetime
        from sqlite3 import Error as DatabaseError

        from services.data_plane import PointInTimeStore
        from services.data_plane.ingest import ingest_market_csv, ingest_massive_json

        try:
            store = PointInTimeStore(args.db)
            if args.data == "ingest-massive":
                from apps.cli.market_sample import verified_snapshot

                snapshot, observed = verified_snapshot(args.json_path)
                cutoff = datetime.fromisoformat(args.as_of)
                if cutoff.utcoffset() is None or observed > cutoff:
                    raise ValueError("Snapshot unavailable at the requested cutoff")
                bars = ingest_massive_json(store, snapshot, as_of=cutoff, observed_at=observed)
            else:
                with args.csv_path.open(encoding="utf-8", newline="") as source:
                    bars = ingest_market_csv(
                        store,
                        source,
                        as_of=datetime.fromisoformat(args.as_of),
                        default_timezone=args.tz,
                    )
            print(
                json.dumps(
                    {
                        "ingested": len(bars),
                        "symbols": sorted({bar.symbol for bar in bars}),
                        "db": str(args.db.resolve()),
                    }
                )
            )
            return 0
        except (OSError, ValueError, DatabaseError) as error:
            parser.exit(2, f"data ingest: {error}\n")
    if args.command == "inspect":
        from sqlite3 import Error as DatabaseError

        from apps.cli.run import inspect_agent_view
        from apps.cli.tui import supports_color

        try:
            print(inspect_agent_view(args.target, args.agent, color=supports_color()))
            return 0
        except (OSError, ValueError, DatabaseError) as error:
            parser.exit(2, f"inspect: {error}\n")
    if args.command == "desk":
        from sqlite3 import Error as DatabaseError

        from apps.cli.desk import run_desk_session

        try:
            return run_desk_session(args.workspace, user_id=args.user)
        except (OSError, ValueError, DatabaseError) as error:
            parser.exit(2, f"desk: {error}\n")
    if args.command == "demo":
        import json
        from sqlite3 import Error as DatabaseError

        from apps.cli.paper import full_demo

        try:
            print(json.dumps(full_demo(args.db, CoordinationMode(args.coordination))))
            return 0
        except (OSError, ValueError, DatabaseError) as error:
            parser.exit(2, f"demo: {error}\n")
    if args.command == "health":
        from apps.cli.operations import health as probe_health

        try:
            payload, healthy = probe_health(
                args.paper_db,
                args.expected_head,
                args.model_port,
                args.model_sha256,
                args.research_db,
                args.research_head,
            )
            print(payload)
            return 0 if healthy else 2
        except (OSError, ValueError) as error:
            parser.exit(2, f"health: {error}\n")
    if args.command == "paper":
        import json
        from csv import Error as CalendarCSVError
        from datetime import UTC, datetime, timedelta
        from sqlite3 import Error as DatabaseError

        from apps.cli.paper import demo, demo_route, open_desk, preview_calendar_route

        try:
            if args.paper == "route":
                route_mode = CoordinationMode(args.coordination)
                if (args.calendar_csv is None) != (args.as_of is None):
                    raise ValueError("Calendar preview requires both --calendar-csv and --as-of")
                if args.calendar_csv is None:
                    print(demo_route(route_mode).model_dump_json())
                    return 0
                routing_action, targets = preview_calendar_route(
                    route_mode,
                    args.calendar_csv,
                    datetime.fromisoformat(args.as_of),
                    timedelta(minutes=args.lead_minutes),
                )
                print(
                    json.dumps(
                        {
                            "routing": routing_action.model_dump(mode="json"),
                            "scheduled_prefetch": [target.model_dump(mode="json") for target in targets],
                        }
                    )
                )
                return 0
            if args.paper == "demo":
                outcome = demo(args.db, args.id, args.mode, args.scenario)
                print(outcome.model_dump_json())
                return 0 if outcome.fill_id is not None else 2
            if not args.db.is_file():
                raise ValueError("Paper account database does not exist")
            desk = open_desk(args.db, lambda: datetime.now(UTC))
            print(f"Paper account {args.paper}, audit head {desk.set_halt(args.paper == 'halt')}")
        except (OSError, ValueError, OverflowError, DatabaseError, CalendarCSVError) as error:
            parser.exit(2, f"paper: {error}\n")
        return 0
    if args.command == "ledger":
        from sqlite3 import Error as DatabaseError

        from services.ledger.audit import verify_existing

        try:
            print(f"Verified audit head {verify_existing(args.path, args.expected_head)}")
        except (OSError, ValueError, DatabaseError) as error:
            parser.exit(2, f"ledger verify: {error}\n")
        return 0
    if args.command == "system1" and args.system1 == "evaluate":
        import json
        from time import perf_counter_ns

        from apps.cli.system1_eval import evaluate as evaluate_system1
        from libs.common.pit import LookAheadError
        from services.system1.serving import load_advisory

        try:
            before = perf_counter_ns()
            model = load_advisory(args.run_dir, args.manifest_sha256, args.device)
            load_ms = (perf_counter_ns() - before) / 1_000_000
            evaluation = evaluate_system1(model, args.dataset.read_bytes())
            evaluation.update(model_load_ms=load_ms, device=args.device)
            with args.output.open("x", encoding="utf-8") as output:
                json.dump(evaluation, output, indent=2)
            print(f"System 1 holdout results written to {args.output}")
        except (OSError, ValueError, ImportError, RuntimeError, LookAheadError) as error:
            parser.exit(2, f"system1 evaluate: {error}\n")
        return 0
    if args.command == "system1" and args.system1 == "serve":
        from apps.cli.system1_serve import advisory_server
        from services.system1.serving import load_advisory

        try:
            model = load_advisory(args.run_dir, args.manifest_sha256, args.device)
            with advisory_server(model, args.port) as service:
                print(f"System 1 ready on http://127.0.0.1:{service.server_port}", flush=True)
                service.serve_forever()
        except (OSError, ValueError, ImportError, RuntimeError) as error:
            parser.exit(2, f"system1 serve: {error}\n")
        except KeyboardInterrupt:
            return 0
        return 0
    if args.command == "system1" and args.system1 == "train":
        from libs.common.pit import LookAheadError
        from services.system1.training import run_training

        try:
            digest = run_training(
                args.dataset,
                args.dataset_sha256,
                args.base,
                args.run_dir,
                args.task,
                seed=args.seed,
                epochs=args.epochs,
                cpu_optimizer=args.cpu_optimizer,
            )
            print(f"System 1 run manifest SHA-256 {digest}")
        except (OSError, ValueError, LookAheadError) as error:
            parser.exit(2, f"system1 train: {error}\n")
        return 0
    if args.command == "system1":
        from sqlite3 import Error as DatabaseError
        from tempfile import NamedTemporaryFile

        from libs.common.pit import LookAheadError
        from services.system1.dataset import SplitPlan, build_dataset

        try:
            plan = SplitPlan.model_validate(
                {
                    "validation_start": args.validation_start,
                    "test_start": args.test_start,
                    "embargo_seconds": args.embargo_seconds,
                }
            )
            result = build_dataset(args.path, args.expected_head, plan, args.code_version)
            output = args.output.resolve()
            if output == args.path.resolve() or output.exists():
                raise ValueError("Dataset output must be a new file")
            temporary = None
            try:
                with NamedTemporaryFile(dir=output.parent, delete=False) as handle:
                    temporary = Path(handle.name)
                    handle.write(result.canonical_bytes())
                output.hardlink_to(temporary)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
            print(f"Dataset SHA-256 {result.digest()}")
        except (OSError, ValueError, DatabaseError, LookAheadError) as error:
            parser.exit(2, f"system1 dataset: {error}\n")
        return 0
    if args.command == "report" and args.report == "market-sample":
        import json
        from datetime import UTC, datetime

        from apps.cli.market_sample import capture

        try:
            print(json.dumps(capture(args.start, args.end, args.output, clock=lambda: datetime.now(UTC))))
        except (OSError, ValueError) as error:
            parser.exit(2, f"market sample: {error}\n")
        return 0
    if args.command == "report" and args.report == "assurance":
        from apps.cli.assurance_report import main as show_assurance

        show_assurance()
        return 0
    if args.command == "report" and args.report == "drift":
        from libs.common.pit import LookAheadError
        from services.observability.drift import DriftWindows, compare_drift

        try:
            windows = DriftWindows.model_validate_json(args.path.read_bytes())
            print(compare_drift(windows.reference, windows.current, windows.cutoff).model_dump_json())
        except (OSError, ValueError, LookAheadError) as error:
            parser.exit(2, f"drift: {error}\n")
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
        from apps.cli.quant import SYNTHETIC_SOURCE, benchmark, read_bars, synthetic_bars
        from libs.common.model_registry import ModelRegistry

        try:
            bars = read_bars(args.bars) if args.bars else synthetic_bars()
            print(
                benchmark(
                    bars,
                    ModelRegistry(args.registry),
                    args.device,
                    str(args.bars) if args.bars else SYNTHETIC_SOURCE,
                )
            )
        except (ValueError, OSError, ImportError) as error:
            parser.exit(2, f"quant benchmark: {error}\n")
        return 0
    if args.version:
        print(f"amlis 0.1.0 [{MODE}]")
        return 0
    if args.command is None:
        from sqlite3 import Error as DatabaseError

        from apps.cli.desk import run_desk_session

        try:
            return run_desk_session(Path("artifacts/users"))
        except (OSError, ValueError, DatabaseError) as error:
            parser.exit(2, f"desk: {error}\n")
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
