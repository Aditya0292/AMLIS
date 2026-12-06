"""Record one synthetic hosted completion and verify its offline ledger replay."""

import argparse
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from re import fullmatch
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from apps.cli.research import append_research_call
from services.ledger.audit import AuditLedger
from services.llm_research.free_hosted import (
    FREE_MODELS,
    GROQ_EXPLORATORY_MODEL,
    FreeHostedProvider,
    HostedReply,
)
from services.llm_research.provider import Completion, Limits, Meter, Provider
from services.llm_research.recording import RecordingProvider, ReplayProvider

ENDPOINTS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "cloudflare": "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}
MODELS = {provider: model for provider, model in FREE_MODELS if model != GROQ_EXPLORATORY_MODEL}


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_setting(path: Path, expected: str) -> str:
    values = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, _, value = line.partition("=")
        if name.strip() == expected:
            values.append(value.strip().strip("\"'"))
    if len(values) != 1 or not values[0] or any(ch.isspace() for ch in values[0]):
        raise SystemExit(f"Set exactly one {expected} in the local .env file")
    return values[0]


def complete(args: argparse.Namespace, key: str, model: str, prompt: str, limit: int) -> HostedReply:
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens" if args.provider == "openrouter" else "max_completion_tokens": limit,
    }
    if args.provider != "openrouter":
        body["response_format"] = {"type": "json_object"}
    if args.provider == "groq":
        body["reasoning_effort"] = "none" if model == GROQ_EXPLORATORY_MODEL else "low"
    if args.provider == "cloudflare":
        body["store"] = False
    if args.provider == "openrouter":
        body["provider"] = {
            "only": [args.serving_endpoint],
            "allow_fallbacks": False,
            "max_price": {"prompt": 0, "completion": 0, "request": 0},
        }
    request = Request(
        args.endpoint,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "AMLIS/0.1 synthetic-smoke",
        },
    )
    try:
        with build_opener(RejectRedirects()).open(request, timeout=45) as response:
            payload = response.read(131_073)
    except HTTPError as exc:
        raise SystemExit(f"{args.provider} synthetic request returned HTTP {exc.code}") from None
    except (URLError, TimeoutError):
        raise SystemExit(f"{args.provider} synthetic request did not complete") from None
    if len(payload) > 131_072:
        raise ValueError("Hosted response exceeds the smoke response limit")
    try:
        result = json.loads(payload, parse_float=Decimal)
        usage = result["usage"]
        if args.provider == "openrouter" and result["provider"] != args.serving_name:
            raise ValueError("The response serving provider differs from the pinned provider")
        cost = usage.get("cost")
        if cost is not None and type(cost) not in (int, Decimal):
            raise ValueError("The returned usage cost is malformed")
        tokens_in, tokens_out = usage["prompt_tokens"], usage["completion_tokens"]
        content = result["choices"][0]["message"]["content"]
        if not isinstance(content, str) or type(tokens_in) is not int or type(tokens_out) is not int:
            raise ValueError("The returned content or usage is malformed")
        return HostedReply(
            result["model"],
            Completion(content, tokens_in, tokens_out),
            Decimal(cost) if cost is not None else None,
        )
    except (KeyError, TypeError, IndexError, ValueError):
        raise ValueError("The hosted provider returned unexpected response metadata") from None


def run(path: Path, provider: Provider, run_id: str) -> str:
    ledger = AuditLedger(path)
    limits = Limits(0, 0, 0, 0, 0, "hosted-free-smoke", 512)
    meter = Meter(limits, lambda record: append_research_call(ledger, record), run_id=run_id)
    report = meter.call(
        provider,
        "technical",
        'Synthetic fixture. Return JSON with role "technical", stance "neutral", '
        'rationale "No evidence supplied", and citations [].',
        (),
        datetime(2026, 1, 1, tzinfo=UTC),
    )
    if report is None or meter.spent:
        raise ValueError("The hosted smoke did not produce a valid zero-budget analyst report")
    return ledger.verify()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=ENDPOINTS)
    parser.add_argument("--env", type=Path, default=Path(".env"))
    parser.add_argument("--output", type=Path, required=True, help="New directory under ignored artifacts")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--billing-disabled-confirmed", action="store_true")
    parser.add_argument("--exploratory", action="store_true", help="Use the pinned exploratory Groq model")
    parser.add_argument("--serving-endpoint", help="Pinned OpenRouter routing slug")
    parser.add_argument("--serving-name", help="Exact OpenRouter response provider name")
    args = parser.parse_args()
    if not args.billing_disabled_confirmed:
        parser.error("Verify free-only account billing before running")
    if args.provider == "openrouter" and not (args.serving_endpoint and args.serving_name):
        parser.error("OpenRouter requires a pinned endpoint and response provider name")
    if args.exploratory and args.provider != "groq":
        parser.error("--exploratory is only supported with Groq")
    if not args.run_id.strip():
        parser.error("A nonempty run ID is required")
    if args.output.exists() or Path("artifacts").resolve() not in args.output.resolve().parents:
        parser.error("Select a new directory under the repository's ignored artifacts directory")
    args.endpoint = ENDPOINTS[args.provider]
    model = MODELS[args.provider]
    if args.exploratory:
        model = read_setting(args.env, "GROQ_EXPLORATORY_MODEL")
        if model != GROQ_EXPLORATORY_MODEL:
            parser.error(f"GROQ_EXPLORATORY_MODEL must be {GROQ_EXPLORATORY_MODEL}")
    key = read_setting(args.env, f"{args.provider.upper()}_API_KEY")
    if args.provider == "cloudflare":
        account_id = read_setting(args.env, "CLOUDFLARE_ACCOUNT_ID")
        if not fullmatch(r"[0-9a-fA-F]{32}", account_id):
            parser.error("CLOUDFLARE_ACCOUNT_ID must be a 32-character hexadecimal identifier")
        args.endpoint = args.endpoint.format(account_id=account_id)
    provider = FreeHostedProvider(
        args.provider,
        model,
        lambda *request: complete(args, key, *request),
        billing_disabled_confirmed=True,
    )
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        capture = RecordingProvider(provider, run_id=args.run_id)
        head = run(root / "captured.db", capture, args.run_id)
        args.output.mkdir()
        tape = args.output / "responses.json"
        digest = capture.save(tape)
        replay = ReplayProvider(tape, expected_hash=digest, run_id=args.run_id)
        if run(root / "replayed.db", replay, args.run_id) != head:
            raise ValueError("Hosted replay ledger head mismatch")
        replay.assert_consumed()
        (args.output / "evidence.json").write_text(
            json.dumps({"run_id": args.run_id, "ledger_head": head, "tape_sha256": digest}),
            encoding="utf-8",
        )
        print(f"Captured and replayed one synthetic response with ledger head {head}")


if __name__ == "__main__":
    main()
