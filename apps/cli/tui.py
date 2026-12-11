"""Box-drawn terminal UI components inspired by the AMLIS CLI specification."""

import os
import sys
import textwrap
from collections.abc import Sequence

from libs.contracts.models import AnalystReport

_WIDTH = 92


def supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


def _paint(text: str, code: str, *, color: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if color else text


def badge(tag: str, *, color: bool = False) -> str:
    codes = {
        "PASS": "32;1",
        "FILL": "32;1",
        "BULL": "32;1",
        "RUN": "36;1",
        "AGNT": "36",
        "BEAR": "31;1",
        "HALT": "31;1",
        "!HALT!": "31;1",
        "ABST": "33;1",
        "SKIP": "33",
        "PEND": "33",
        "NEUTRAL": "33",
        "BASE": "33",
    }
    return _paint(f"[{tag}]", codes.get(tag, "37"), color=color)


def banner(*, color: bool = False) -> str:
    rows = (
        (" █████╗ ███╗   ███╗██╗     ██╗███████╗", "       ▄▄██▄▄"),
        ("██╔══██╗████╗ ████║██║     ██║██╔════╝", "      ██▀  ▀██"),
        ("███████║██╔████╔██║██║     ██║███████╗", "     ██  ✦   ██"),
        ("██╔══██╗██║╚██╔╝██║██║     ██║╚════██║", "     ██  ▀▄  ██"),
        ("██║  ██║██║ ╚═╝ ██║███████╗██║███████║", "    ██▀    ▀███"),
        ("╚═╝  ╚═╝╚═╝     ╚═╝╚══════╝╚═╝╚══════╝", "   ▀▀        ▀▀"),
    )
    art = "\n".join(
        f"{_paint(left, '36;1', color=color)}{_paint(right, '38;5;166', color=color)}" for left, right in rows
    )
    subtitle = "[ ADAPTIVE MULTI-LLM INTELLIGENCE SYSTEM ]  v0.1.0  [PAPER ONLY]"
    return f"{art}\n{_paint(subtitle, '90', color=color)}"


def panel(title: str, lines: Sequence[str], *, border_code: str = "37", color: bool = False) -> str:
    inner = _WIDTH - 4
    head = f"┌── {title} "
    top = head + "─" * max(1, _WIDTH - len(head) - 1) + "┐"
    bot = "└" + "─" * (_WIDTH - 2) + "┘"
    body: list[str] = [_paint(top, border_code, color=color)]
    for raw in lines:
        wrapped = textwrap.wrap(raw, width=inner, break_long_words=False, break_on_hyphens=False) or [""]
        for line in wrapped:
            body.append(
                f"{_paint('│', border_code, color=color)} "
                f"{line:<{inner}} "
                f"{_paint('│', border_code, color=color)}"
            )
    body.append(_paint(bot, border_code, color=color))
    return "\n".join(body)


def format_agent_inspector(
    report: AnalystReport,
    *,
    run_id: str,
    decision_at: str,
    agent_index: int,
    total_agents: int,
    color: bool = False,
) -> str:
    """Render the detailed Agent Audit Inspector screen for a single role."""
    role_line = f"Agent Role : {report.role} (LangGraph Node #{agent_index + 1}/{total_agents})"
    header = (
        f"AMLIS // AUDIT INSPECTOR // RUN {run_id} // {decision_at} // AGENT: {report.role}\n"
        + "─" * _WIDTH
        + f"\n{role_line} | Status: ACTIVE\n"
        + f"Stance     : {badge(report.stance.upper(), color=color)} | Cost: $0.00 (PAPER ONLY)\n"
        + "─" * _WIDTH
    )
    summary = panel("ARGUMENT SUMMARY", [f'"{report.rationale}"'], color=color)
    cites = [f"{i + 1}. [EVID#{i + 1:02d}] {cite}" for i, cite in enumerate(report.citations)] or [
        "1. [NONE] No external citation attached"
    ]
    evidence_box = panel("EVIDENCE SOURCE DOCUMENTS", cites, color=color)
    matrix = panel(
        "DECISION MATRIX",
        [f"STANCE: {report.stance.upper()} ──▶ VOTE: PASS TO NEXT STAGE / LEDGER"],
        color=color,
    )
    nav = "NAVIGATION: [q] Back | [n] Next Agent | [p] Prev Agent | [l] Ledger"
    return "\n".join((header, summary, evidence_box, matrix, "─" * _WIDTH, nav))


def format_halt_panel(reason: str, ledger_path: str, *, color: bool = False) -> str:
    """Render the red-bordered critical halt protocol panel."""
    alert = panel(
        "CRITICAL EVENT: EXECUTION HALTED",
        [
            f"{badge('!HALT!', color=color)} {reason}",
            "Execution halted by deterministic safety / quota protocol.",
        ],
        border_code="31;1",
        color=color,
    )
    protocol = panel(
        "HALT STATE PROTOCOL",
        [
            "• Research Agent Execution : SUSPENDED",
            f"• Local SQLite Paper Ledger: {ledger_path}",
            "• Decision State           : HALTED (LIVE blocked)",
        ],
        color=color,
    )
    return f"{alert}\n{protocol}"
