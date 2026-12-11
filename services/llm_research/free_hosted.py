"""Zero-spend policy for hosted research completions."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Final
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from services.llm_research.provider import Completion

GROQ_EXPLORATORY_MODEL: Final = "qwen/qwen3.8-27b"
FREE_MODELS: Final = frozenset(
    {
        ("groq", "openai/gpt-oss-120b"),
        ("groq", GROQ_EXPLORATORY_MODEL),
        ("cloudflare", "@cf/zai-org/glm-4.7-flash"),
        ("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free"),
    }
)
DEFAULT_FREE_MODELS: Final = {
    "groq": "openai/gpt-oss-120b",
    "cloudflare": "@cf/zai-org/glm-4.7-flash",
    "openrouter": "nvidia/nemotron-3-ultra-550b-a55b:free",
}
HOSTED_ENDPOINTS: Final = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "cloudflare": "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(
        self, req: object, fp: object, code: int, msg: str, headers: object, newurl: str
    ) -> None:
        return None


@dataclass(frozen=True)
class HostedReply:
    model: str
    completion: Completion
    reported_usd: Decimal | None


class QuotaGuard:
    """Bounded call reservation so retries and fan-out cannot exceed free-tier quota."""

    def __init__(self, max_calls: int) -> None:
        if max_calls <= 0:
            raise ValueError("QuotaGuard requires a positive call budget")
        self.max_calls = max_calls
        self.used = 0

    @property
    def remaining(self) -> int:
        return self.max_calls - self.used

    def reserve(self) -> None:
        if self.used >= self.max_calls:
            raise ValueError("Free-tier quota reservation exhausted")
        self.used += 1


class FreeHostedProvider:
    """Apply the policy before dispatch and before accepting each response."""

    def __init__(
        self,
        name: str,
        model: str,
        transport: Callable[[str, str, int], HostedReply],
        *,
        billing_disabled_confirmed: bool,
        quota: QuotaGuard | None = None,
    ) -> None:
        if (name, model) not in FREE_MODELS:
            raise ValueError("Hosted provider and model are outside the free allowlist")
        if not billing_disabled_confirmed:
            raise ValueError("Confirm the hosted account cannot bill before sending requests")
        self._identity = (name, model)
        self._transport = transport
        self._quota = quota
        self._halted = False

    @property
    def name(self) -> str:
        return self._identity[0]

    @property
    def model(self) -> str:
        return self._identity[1]

    def complete(self, prompt: str, max_output: int) -> Completion:
        if self._halted:
            raise ValueError("Hosted provider halted after a policy violation")
        if self._quota is not None:
            self._quota.reserve()
        reply = self._transport(self.model, prompt, max_output)
        reported = reply.reported_usd
        if (
            reply.model != self.model
            or (reported is None and self.name == "openrouter")
            or (reported is not None and (not reported.is_finite() or reported != 0))
        ):
            self._halted = True
            raise ValueError("Hosted response failed model identity or zero-cost verification")
        return reply.completion


def http_hosted_transport(
    provider_name: str,
    api_key: str,
    *,
    account_id: str = "",
    serving_endpoint: str = "nvidia",
    serving_name: str = "NVIDIA",
    timeout_seconds: int = 45,
) -> Callable[[str, str, int], HostedReply]:
    """Create a zero-spend, redirect-free HTTPS transport for an allowlisted free provider."""
    if provider_name not in HOSTED_ENDPOINTS:
        raise ValueError("Unsupported hosted provider")
    if not api_key.strip():
        raise ValueError(f"Missing API key for {provider_name}")
    endpoint = HOSTED_ENDPOINTS[provider_name]
    if provider_name == "cloudflare":
        if not account_id.strip():
            raise ValueError("Cloudflare Workers AI requires an account_id")
        endpoint = endpoint.format(account_id=account_id.strip())

    def send(model: str, prompt: str, max_output: int) -> HostedReply:
        effective_max = max(max_output, 512) if provider_name == "groq" else max_output
        messages = [
            {
                "role": "system",
                "content": (
                    "Return only valid JSON matching "
                    '{"role": string, "stance": "bull"|"bear"|"neutral", '
                    '"rationale": string, "citations": [string]}. '
                    "Cite only evidence_id values present in the input evidence."
                ),
            },
            {"role": "user", "content": prompt},
        ]
        body: dict[str, object] = {
            "model": model,
            "messages": messages,
            "max_tokens" if provider_name == "openrouter" else "max_completion_tokens": effective_max,
        }
        if provider_name != "openrouter":
            body["response_format"] = {"type": "json_object"}
        if provider_name == "groq":
            body["reasoning_effort"] = "none" if model == GROQ_EXPLORATORY_MODEL else "low"
        if provider_name == "cloudflare":
            body["store"] = False
        if provider_name == "openrouter":
            body["provider"] = {
                "only": [serving_endpoint],
                "allow_fallbacks": False,
                "max_price": {"prompt": 0, "completion": 0, "request": 0},
            }
        request = Request(
            endpoint,
            data=json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {api_key.strip()}",
                "Content-Type": "application/json",
                "User-Agent": "AMLIS/0.1 synthetic-research",
            },
        )
        try:
            with build_opener(_RejectRedirects()).open(request, timeout=timeout_seconds) as response:
                payload = response.read(131_073)
        except HTTPError as exc:
            raise OSError(f"{provider_name} hosted request returned HTTP {exc.code}") from None
        except (URLError, TimeoutError) as exc:
            raise OSError(f"{provider_name} hosted request failed: {exc}") from None
        if len(payload) > 131_072:
            raise ValueError("Hosted response exceeds response size limit")
        try:
            result = json.loads(payload, parse_float=Decimal)
            usage = result["usage"]
            if provider_name == "openrouter" and result.get("provider") != serving_name:
                raise ValueError("Serving provider differs from pinned free provider")
            cost = usage.get("cost")
            if cost is not None and type(cost) not in (int, Decimal):
                raise ValueError("Malformed usage cost")
            tokens_in, tokens_out = usage["prompt_tokens"], usage["completion_tokens"]
            content = result["choices"][0]["message"]["content"]
            if not isinstance(content, str) or type(tokens_in) is not int or type(tokens_out) is not int:
                raise ValueError("Malformed hosted completion payload")
            return HostedReply(
                str(result["model"]),
                Completion(content, tokens_in, tokens_out),
                Decimal(cost) if cost is not None else None,
            )
        except (KeyError, TypeError, IndexError, ValueError) as exc:
            raise ValueError("Hosted provider returned unexpected response metadata") from exc

    return send
