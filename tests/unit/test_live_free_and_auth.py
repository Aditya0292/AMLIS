"""Tests for zero-cost public market fetchers, Supabase auth client, and 8-analyst roundtable."""

import io
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from apps.cli.auth import SupabaseAuthClient
from apps.cli.desk import run_desk_session, run_eight_analyst_roundtable
from services.data_plane.live_free import fetch_crypto_spot, fetch_fx_spot


def test_free_crypto_and_fx_spot_adapters() -> None:
    clock = lambda: datetime(2026, 12, 11, 10, 0, tzinfo=UTC)  # noqa: E731
    btc = fetch_crypto_spot(
        "BTCUSD",
        clock=clock,
        transport=lambda _url: json.dumps({"data": {"amount": "98500.50"}}).encode(),
    )
    assert btc.symbol == "BTCUSD" and btc.close == 98500.50
    usdinr = fetch_fx_spot(
        "USDINR",
        clock=clock,
        transport=lambda _url: json.dumps({"rates": {"INR": 84.75}}).encode(),
    )
    assert usdinr.symbol == "USDINR" and usdinr.close == 84.75


def test_supabase_auth_email_phone_and_google() -> None:
    calls: list[str] = []

    def fake_post(url: str, headers: dict[str, str], body: dict[str, object]) -> dict[str, object]:
        calls.append(url)
        return {"user": {"id": "usr-aditya-01"}}

    client = SupabaseAuthClient("https://example.supabase.co", "anon-key", post=fake_post)
    s1 = client.signup_email("aditya@example.com", "secret")
    s2 = client.login_email("aditya@example.com", "secret")
    client.send_phone_otp("+919999999999")
    s3 = client.verify_phone_otp("+919999999999", "123456")
    url = client.google_oauth_url()

    assert s1.user_id == "usr-aditya-01" and s2.provider == "supabase_email"
    assert s3.provider == "supabase_phone"
    assert "provider=google" in url
    assert len(calls) == 4


def test_eight_analyst_roundtable_and_desk_market_menu(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    clock = lambda: datetime(2026, 12, 11, 10, 0, tzinfo=UTC)  # noqa: E731
    table, reports = run_eight_analyst_roundtable("SPY", clock)
    assert "AMLIS 8-ANALYST ROUNDTABLE :: SPY" in table
    assert len(reports) == 16
    assert "Verdict for SPY:" in table

    stdin = io.StringIO("aditya\n6\n1\n5\n")
    stdout = io.StringIO()
    code = run_desk_session(tmp_path / "users", stdin=stdin, stdout=stdout, clock=clock)
    assert code == 0
    assert "AMLIS 8-ANALYST ROUNDTABLE :: SPY" in stdout.getvalue()
