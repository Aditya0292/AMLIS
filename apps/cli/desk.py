"""Interactive user-logged-in hedge-fund paper desk, multi-market study, and 8-analyst roundtable."""

import json
import re
import sqlite3
import sys
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO, cast

from apps.cli.auth import AuthSession, SupabaseAuthClient, load_supabase_config, sanitize_user_id
from apps.cli.paper import demo, open_desk
from apps.cli.run import inspect_agent_view, run_sample, terminal_summary
from apps.cli.tui import banner, format_halt_panel, panel, supports_color
from libs.contracts.models import AnalystReport, LLMCallRecord, ResearchEvidence
from libs.contracts.paper import PaperOutcome, PaperPortfolio
from services.data_plane.live_free import fetch_crypto_spot, fetch_fx_spot
from services.ledger.audit import verify_existing
from services.llm_research.analysts import EVENT_ANALYSTS, ISSUER_ANALYSTS, TECHNICAL_FUNDAMENTAL, for_analyst
from services.llm_research.config import load_research_config
from services.llm_research.debate import ADVISORY_ROLES, DEBATE_ROLES, build_role_prompt, debate_evidence
from services.llm_research.free_hosted import FreeHostedProvider, QuotaGuard, http_hosted_transport
from services.llm_research.graph import compile_research
from services.llm_research.mock import MockProvider
from services.llm_research.provider import Limits, Meter, Provider
from services.llm_research.query_cache import CachedAnswer, QueryCache, check_query_guardrails

_USER_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,32}$")

MARKET_CATEGORIES: dict[str, tuple[str, ...]] = {
    "US Market": ("SPY", "QQQ"),
    "Indian Market (NSE)": ("NIFTYBEES", "RELIANCE.NS"),
    "Commodities & Energy": ("GLD", "USO", "XLE"),
    "Forex Pairs": ("EURUSD", "USDINR", "GBPUSD"),
    "Crypto": ("BTCUSD", "ETHUSD"),
}


@dataclass(frozen=True)
class UserProfile:
    user_id: str
    workspace: Path
    paper_db: Path
    auth_provider: str = "local"


@dataclass(frozen=True)
class PnLStudy:
    user_id: str
    cash_cents: int
    initial_cash_cents: int
    position_qty: int
    fills_count: int
    halted: bool
    ledger_head: str
    recent_outcomes: tuple[PaperOutcome, ...]


def login_profile(
    user_id: str,
    workspace_root: Path,
    clock: Callable[[], datetime],
    *,
    session: AuthSession | None = None,
) -> UserProfile:
    cleaned = sanitize_user_id(user_id) if session is not None else user_id.strip()
    if not _USER_PATTERN.fullmatch(cleaned):
        raise ValueError("User ID must be 1-32 alphanumeric, '-' or '_' characters")
    workspace = workspace_root / cleaned
    workspace.mkdir(parents=True, exist_ok=True)
    profile_file = workspace / "profile.json"
    if not profile_file.exists():
        meta = {
            "user_id": cleaned,
            "created_at": clock().isoformat(),
            "auth_provider": session.provider if session else "local",
            "contact": session.contact if session else "",
        }
        profile_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    paper_db = workspace / "paper.db"
    if not paper_db.exists():
        desk = open_desk(paper_db, clock)
        desk.set_halt(False)
    return UserProfile(
        user_id=cleaned,
        workspace=workspace,
        paper_db=paper_db,
        auth_provider=session.provider if session else "local",
    )


def study_pnl(profile: UserProfile, clock: Callable[[], datetime]) -> PnLStudy:
    open_desk(profile.paper_db, clock)
    outcomes: list[PaperOutcome] = []
    accounts: list[PaperPortfolio] = []
    fills = 0
    with closing(sqlite3.connect(profile.paper_db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        fills_row = db.execute("SELECT COUNT(*) FROM paper_fills").fetchone()
        fills = int(fills_row[0]) if fills_row else 0
        for (payload,) in db.execute("SELECT payload FROM audit ORDER BY sequence"):
            entry = json.loads(payload)
            if entry.get("kind") == "paper_account":
                accounts.append(PaperPortfolio.model_validate(entry["account"]))
            elif entry.get("kind") == "paper_outcome":
                outcomes.append(PaperOutcome.model_validate(entry["outcome"]))
    if not accounts:
        raise ValueError("Paper account state missing from audit ledger")
    current = accounts[-1]
    initial = accounts[0]
    return PnLStudy(
        user_id=profile.user_id,
        cash_cents=current.cash_cents,
        initial_cash_cents=initial.cash_cents,
        position_qty=current.quantity,
        fills_count=fills,
        halted=current.halted,
        ledger_head=verify_existing(profile.paper_db),
        recent_outcomes=tuple(outcomes[-5:]),
    )


def format_pnl_study(study: PnLStudy, *, color: bool = False) -> str:
    cash_diff = (study.cash_cents - study.initial_cash_cents) / 100.0
    telemetry = [
        f"USER PROFILE     : {study.user_id}",
        f"PAPER BALANCE    : ${study.cash_cents / 100:,.2f} USD (Net Change: ${cash_diff:+,.2f})",
        f"SPY POSITION     : {study.position_qty} shares | Total Fills: {study.fills_count}",
        f"KILL SWITCH      : {'HALTED' if study.halted else 'ACTIVE (DEMO only, LIVE blocked)'}",
        "ACTUAL HOSTED    : $0.0000 USD (Zero-spend guard active)",
        f"VERIFIED HEAD    : {study.ledger_head[:48]}...",
    ]
    telemetry = [
        f"USER PROFILE     : {study.user_id}",
        f"PAPER BALANCE    : ${study.cash_cents / 100:,.2f} USD (Net Change: ${cash_diff:+,.2f})",
        f"SPY POSITION     : {study.position_qty} shares | Total Fills: {study.fills_count}",
        f"KILL SWITCH      : {'HALTED' if study.halted else 'ACTIVE (DEMO only, LIVE blocked)'}",
        "ACTUAL HOSTED    : $0.0000 USD (Zero-spend guard active)",
        f"VERIFIED HEAD    : {study.ledger_head[:48]}...",
    ]
    lines = [
        f"=== PnL & Portfolio Study ({study.user_id}) ===",
        panel("SYSTEM TELEMETRY & BALANCES", telemetry, border_code="36", color=color),
        f"  Cash: ${study.cash_cents / 100:,.2f} (net cash change: ${cash_diff:+,.2f})",
        f"  SPY Position: {study.position_qty} shares | Total Fills: {study.fills_count}",
        f"  Kill Switch: {'HALTED' if study.halted else 'ACTIVE (DEMO only, LIVE blocked)'}",
        f"  Verified Ledger Head: {study.ledger_head}",
    ]
    if study.recent_outcomes:
        lines.append("  Recent Paper Decisions:")
        for outcome in study.recent_outcomes:
            tag = f"FILL {outcome.quantity}" if outcome.fill_id is not None else "NO FILL"
            lines.append(f"    - {outcome.request_id}: {tag} | {outcome.reason}")
    else:
        lines.append("  Recent Paper Decisions: none yet")
    return "\n".join(lines)


def _groq_key_optional(env_path: Path = Path(".env")) -> str | None:
    if not env_path.is_file():
        return None
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == "GROQ_API_KEY":
            cleaned = value.strip().strip("\"'")
            return cleaned or None
    return None


def _live_symbol_note(symbol: str, clock: Callable[[], datetime]) -> str:
    try:
        if symbol in ("BTCUSD", "ETHUSD"):
            bar = fetch_crypto_spot(symbol, clock=clock)
            return f"Live spot {symbol}={bar.close:,.2f} USD (Coinbase public)"
        if symbol in ("EURUSD", "USDINR", "GBPUSD"):
            bar = fetch_fx_spot(symbol, clock=clock)
            return f"Live FX {symbol}={bar.close:.4f} (Frankfurter ECB)"
    except OSError:
        return f"Live feed unavailable for {symbol}; using offline point-in-time fixture"
    return f"Offline point-in-time fixture active for {symbol}"


def run_eight_analyst_roundtable(
    symbol: str,
    clock: Callable[[], datetime],
    *,
    use_live_groq: bool = False,
    billing_disabled_confirmed: bool = False,
) -> tuple[str, tuple[AnalystReport, ...]]:
    """Run all 8 analysts + debate + trader synthesis and format a roundtable CLI view."""
    if use_live_groq and not billing_disabled_confirmed:
        raise ValueError("Confirm billing is disabled before hosted research")
    now = clock().astimezone(UTC)
    note = "Synthetic demo only" if use_live_groq else _live_symbol_note(symbol, clock)
    all_analysts = TECHNICAL_FUNDAMENTAL + EVENT_ANALYSTS + ISSUER_ANALYSTS
    evidence = tuple(
        ResearchEvidence(
            evidence_id=f"{symbol}:{role}:{now.date().isoformat()}",
            source=role,
            knowable_at=now,
            text="signal=positive" if role in ("technical", "fundamental") else note,
        )
        for role in all_analysts
    )
    config = load_research_config()
    records: list[LLMCallRecord] = []
    provider: Provider = MockProvider(f"desk-roundtable/{symbol}")
    limits = Limits(0, 0, 1000, 50000, 50000, "free", 256)
    groq_key = _groq_key_optional() if use_live_groq else None
    if use_live_groq and groq_key is None:
        raise ValueError("Hosted research requires a configured key")
    if groq_key is not None:
        provider = cast(
            Provider,
            FreeHostedProvider(
                "groq",
                "openai/gpt-oss-120b",
                http_hosted_transport("groq", groq_key),
                billing_disabled_confirmed=billing_disabled_confirmed,
                quota=QuotaGuard(20),
            ),
        )
        limits = Limits(0, 0, 0, 0, 0, "hosted-free-v1", 512, retry_attempts=1)
    meter = Meter(limits, records.append, run_id=f"desk-{symbol}")

    def stage(role: str) -> Callable[[tuple[AnalystReport, ...]], AnalystReport | None]:
        def run(history: tuple[AnalystReport, ...]) -> AnalystReport | None:
            if role == "facilitator":
                inputs = debate_evidence(tuple(r for r in history if r.role in DEBATE_ROLES[:3]), now)
            elif role == "trader":
                inputs = debate_evidence(
                    tuple(r for r in history if r.role in ("facilitator", *ADVISORY_ROLES[:3])), now
                )
            elif role in (*DEBATE_ROLES, *ADVISORY_ROLES):
                inputs = evidence + debate_evidence(history, now)
            else:
                inputs = for_analyst(evidence, role, now)
            return meter.call(provider, role, build_role_prompt(config.prompts[role]), inputs, now)

        return run

    roles = all_analysts + DEBATE_ROLES + ADVISORY_ROLES
    reports = compile_research(tuple((role, stage(role)) for role in roles))({"history": ()})["history"]
    return format_roundtable(symbol, note, reports), reports


def format_roundtable(symbol: str, market_note: str, reports: tuple[AnalystReport, ...]) -> str:
    """Render an 8-analyst roundtable table + debate & investment summary."""
    analyst_set = set(TECHNICAL_FUNDAMENTAL + EVENT_ANALYSTS + ISSUER_ANALYSTS)
    analysts = [r for r in reports if r.role in analyst_set]
    debate = [r for r in reports if r.role not in analyst_set]
    lines = [
        "+------------------------------------------------------------------------------+",
        f"| AMLIS 8-ANALYST ROUNDTABLE :: {symbol:<46} |",
        "| DEMO ONLY - technical and fundamental signals are synthetic.                  |",
        f"| Feed: {market_note:<70} |",
        "+------------------+----------+------------------------------------------------+",
        "| Analyst          | Stance   | Summary & Citation                             |",
        "+------------------+----------+------------------------------------------------+",
    ]
    for r in analysts:
        cite = r.citations[0] if r.citations else "none"
        summary = f"{r.rationale} [{cite}]"[:46]
        lines.append(f"| {r.role:<16} | {r.stance.upper():<8} | {summary:<46} |")
    lines.append("+------------------+----------+------------------------------------------------+")
    lines.append("| Debate & Trader Synthesis                                                    |")
    lines.append("+------------------+----------+------------------------------------------------+")
    for r in debate:
        summary = r.rationale[:46]
        lines.append(f"| {r.role:<16} | {r.stance.upper():<8} | {summary:<46} |")
    lines.append("+------------------+----------+------------------------------------------------+")
    final = debate[-1] if debate else None
    verdict = "CONSIDER LONG (PAPER ONLY)" if final and final.stance == "bull" else "DO NOT INVEST / ABSTAIN"
    lines.append(f"  Verdict for {symbol}: {verdict} (requires Risk & Compliance Gate approval)")
    return "\n".join(lines)


def _interactive_auth(stdin: TextIO, stdout: TextIO) -> tuple[str, AuthSession | None]:
    supa = load_supabase_config()
    if supa is None:
        stdout.write(
            "Login user ID (local profile; add SUPABASE_URL & SUPABASE_ANON_KEY in .env for cloud auth): "
        )
        stdout.flush()
        raw = stdin.readline()
        return (raw.strip() if raw else ""), None
    client = SupabaseAuthClient(*supa)
    stdout.write(
        "Choose Login Method:\n"
        "  [1] Local Profile\n"
        "  [2] Email & Password (Supabase)\n"
        "  [3] Phone & OTP (Supabase)\n"
        "  [4] Google OAuth (Supabase)\n"
        "> "
    )
    stdout.flush()
    mode = (stdin.readline() or "").strip()
    if mode == "2":
        stdout.write("Email: ")
        stdout.flush()
        email = stdin.readline().strip()
        stdout.write("Password: ")
        stdout.flush()
        password = stdin.readline().strip()
        stdout.write("Action ([1] Login, [2] Sign Up): ")
        stdout.flush()
        act = stdin.readline().strip()
        session = client.signup_email(email, password) if act == "2" else client.login_email(email, password)
        return session.user_id, session
    if mode == "3":
        stdout.write("Phone (+countrycode...): ")
        stdout.flush()
        phone = stdin.readline().strip()
        client.send_phone_otp(phone)
        stdout.write("Enter SMS OTP code: ")
        stdout.flush()
        otp = stdin.readline().strip()
        session = client.verify_phone_otp(phone, otp)
        return session.user_id, session
    if mode == "4":
        url = client.google_oauth_url()
        stdout.write(f"Open this Google login URL in your browser:\n  {url}\n")
        stdout.write("Enter your Google account email or user ID after login: ")
        stdout.flush()
        ident = stdin.readline().strip()
        session = AuthSession(sanitize_user_id(ident), ident, "supabase_google", ident)
        return session.user_id, session
    stdout.write("Login user ID: ")
    stdout.flush()
    return stdin.readline().strip(), None


def answer_desk_query(
    query: str,
    study: PnLStudy,
    cache: QueryCache,
    *,
    use_live_groq: bool = False,
    billing_disabled_confirmed: bool = False,
) -> CachedAnswer:
    """Answer an account PnL or global market query with guardrails and KV caching."""
    cleaned = check_query_guardrails(query)
    account_terms = ("pnl", "balance", "cash", "position", "fill", "account", "ledger", "halt", "my ")
    is_account = any(term in cleaned.casefold() for term in account_terms)
    scope = f"account:{study.user_id}" if is_account else "public:global"
    context_digest = study.ledger_head if is_account else "market-knowledge-v1"
    if use_live_groq and not is_account:
        if not billing_disabled_confirmed:
            raise ValueError("Confirm billing is disabled before hosted research")
        scope = f"hosted:{study.user_id}"
    key = cache.make_key(scope, cleaned, context_digest)
    cached = cache.get(key)
    if cached is not None:
        return cached

    cash_diff = (study.cash_cents - study.initial_cash_cents) / 100.0
    if is_account:
        answer = (
            f"Account [{study.user_id}] | Cash: ${study.cash_cents / 100:,.2f} "
            f"(net change: ${cash_diff:+,.2f}) | SPY Qty: {study.position_qty} | "
            f"Fills: {study.fills_count} | Kill Switch: {'HALTED' if study.halted else 'ACTIVE'} | "
            f"Ledger Head: {study.ledger_head[:16]}..."
        )
    else:
        groq_key = _groq_key_optional() if use_live_groq else None
        if groq_key is not None:
            try:
                transport = http_hosted_transport("groq", groq_key)
                prompt = json.dumps(
                    {
                        "role": "research_assistant",
                        "instruction": (
                            "Answer the financial/market question concisely as JSON with key 'rationale'. "
                            "Do not fabricate live prices not given in context."
                        ),
                        "question": cleaned,
                    }
                )
                provider = FreeHostedProvider(
                    "groq",
                    "openai/gpt-oss-120b",
                    transport,
                    billing_disabled_confirmed=billing_disabled_confirmed,
                    quota=QuotaGuard(1),
                )
                parsed = json.loads(provider.complete(prompt, 512).text)
                if not isinstance(parsed, dict) or not isinstance(parsed.get("rationale"), str):
                    raise ValueError("Invalid hosted answer")
                answer = parsed["rationale"]
            except OSError:
                answer = (
                    "Global market summary (offline fallback): evaluate macro regime, "
                    "fundamental earnings/rates, and deterministic risk limits before trading."
                )
        else:
            answer = (
                f"Market research note for '{cleaned}': combine technical trend, macro calendar, "
                "fundamental valuation, and deterministic risk/compliance gates (paper-only)."
            )
    tokens = max(1, len(cleaned.split()) + len(answer.split()))
    cache.put(key, answer, tokens)
    return CachedAnswer(answer=answer, estimated_tokens=tokens, cache_hit=False)


def _next_run_dir(runs_dir: Path) -> Path:
    runs_dir.mkdir(parents=True, exist_ok=True)
    index = 1
    while (runs_dir / f"run-{index:03d}").exists():
        index += 1
    return runs_dir / f"run-{index:03d}"


def run_desk_session(
    workspace_root: Path,
    *,
    user_id: str | None = None,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    clock: Callable[[], datetime] | None = None,
    color: bool | None = None,
) -> int:
    in_stream = sys.stdin if stdin is None else stdin
    out_stream = sys.stdout if stdout is None else stdout
    use_color = supports_color() if color is None else color
    now = clock or (lambda: datetime.now(UTC))
    out_stream.write(banner(color=use_color) + "\n")
    out_stream.write("AMLIS Interactive Hedge-Fund Desk (DEMO mode only | LIVE blocked)\n")
    session: AuthSession | None = None
    if user_id is None:
        user_id, session = _interactive_auth(in_stream, out_stream)
        if not user_id:
            return 0
    profile = login_profile(user_id, workspace_root, now, session=session)
    out_stream.write(format_pnl_study(study_pnl(profile, now), color=use_color) + "\n")
    last_run_dir: Path | None = None
    query_cache = QueryCache()

    while True:
        out_stream.write(
            "\nSelect action:\n"
            "  [1] Where to invest (Run Quant + Multi-LLM Debate on SPY)\n"
            "  [2] Study my PnL & Ledger\n"
            "  [3] Execute sample paper order (Risk & Compliance gated)\n"
            "  [4] Toggle Kill Switch (Halt / Resume)\n"
            "  [5] Exit\n"
            "  [6] Market Study & 8-Analyst Roundtable (US / NSE / Commodities / Energy / FX / Crypto)\n"
            "  [7] Inspect Last Run Agent (Audit Inspector)\n"
            "  [8] Ask AMLIS (Account PnL & Global Market Query with KV Cache)\n"
            "amlis> "
        )
        out_stream.flush()
        choice = in_stream.readline()
        if not choice:
            return 0
        selected = choice.strip()
        if selected == "1":
            run_dir = _next_run_dir(profile.workspace / "runs")
            run_id = f"{profile.user_id}-{run_dir.name}"
            ev = run_sample(run_dir, run_id, "cpu")
            last_run_dir = run_dir
            out_stream.write(
                terminal_summary(run_dir, run_id, str(ev["ledger_head"]), color=use_color) + "\n"
            )
        elif selected == "2":
            out_stream.write(format_pnl_study(study_pnl(profile, now), color=use_color) + "\n")
        elif selected == "3":
            req_id = f"{profile.user_id}-paper-{int(now().timestamp())}"
            outcome = demo(profile.paper_db, req_id, "DEMO", "pass")
            tag = f"FILL {outcome.quantity}" if outcome.fill_id is not None else "NO FILL"
            out_stream.write(f"Paper Result [{req_id}]: {tag} | {outcome.reason}\n")
        elif selected == "4":
            desk = open_desk(profile.paper_db, now)
            halted = study_pnl(profile, now).halted
            desk.set_halt(not halted)
            if not halted:
                out_stream.write(
                    format_halt_panel(
                        "Operator activated persistent paper kill switch.",
                        str(profile.paper_db),
                        color=use_color,
                    )
                    + "\n"
                )
            out_stream.write(f"Kill switch is now {'HALTED' if not halted else 'ACTIVE'}.\n")
        elif selected == "5":
            out_stream.write("Session closed.\n")
            return 0
        elif selected == "6":
            categories = list(MARKET_CATEGORIES)
            out_stream.write("\nChoose Market Category:\n")
            for idx, name in enumerate(categories, 1):
                out_stream.write(f"  [{idx}] {name}: {', '.join(MARKET_CATEGORIES[name])}\n")
            out_stream.write(
                f"  [{len(categories) + 1}] All Markets Scan (Where to Invest / Where NOT to Invest)\namlis> "
            )
            out_stream.flush()
            cat_raw = (in_stream.readline() or "").strip()
            if cat_raw == str(len(categories) + 1):
                for name, syms in MARKET_CATEGORIES.items():
                    table, _ = run_eight_analyst_roundtable(syms[0], now)
                    out_stream.write(f"\n[{name}]\n{table}\n")
            elif cat_raw.isdigit() and 1 <= int(cat_raw) <= len(categories):
                chosen = categories[int(cat_raw) - 1]
                sym = MARKET_CATEGORIES[chosen][0]
                table, _ = run_eight_analyst_roundtable(sym, now)
                out_stream.write(f"\n{table}\n")
            else:
                out_stream.write("Invalid market selection.\n")
        elif selected == "7":
            if last_run_dir is None:
                out_stream.write("Run option [1] first to generate an inspectable ledger.\n")
            else:
                out_stream.write("Agent role (blank for first): ")
                out_stream.flush()
                role = in_stream.readline().strip() or None
                try:
                    out_stream.write(inspect_agent_view(last_run_dir, role, color=use_color) + "\n")
                except ValueError as err:
                    out_stream.write(f"{err}\n")
        elif selected == "8":
            out_stream.write("Ask about your PnL, global markets, macro, or company news: ")
            out_stream.flush()
            raw_q = in_stream.readline()
            try:
                study = study_pnl(profile, now)
                res = answer_desk_query(raw_q, study, query_cache)
                tag = (
                    "CACHE HIT | 0 tokens | $0.00"
                    if res.cache_hit
                    else f"NEW | ~{res.estimated_tokens} tokens | $0.00"
                )
                stats = (
                    f"KV Cache Stats -> Hits: {query_cache.hits} | "
                    f"Misses: {query_cache.misses} | Saved Tokens: {query_cache.saved_tokens}"
                )
                out_stream.write(
                    panel(
                        f"AMLIS QUERY ASSISTANT ({tag})",
                        [res.answer, stats],
                        border_code="36",
                        color=use_color,
                    )
                    + "\n"
                )
            except ValueError as err:
                out_stream.write(f"{err}\n")
        else:
            out_stream.write("Invalid choice. Enter 1-8.\n")
