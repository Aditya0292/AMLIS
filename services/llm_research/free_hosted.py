"""Zero-spend policy for hosted research completions."""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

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


@dataclass(frozen=True)
class HostedReply:
    model: str
    completion: Completion
    reported_usd: Decimal | None


class FreeHostedProvider:
    """Apply the policy before dispatch and before accepting each response."""

    def __init__(
        self,
        name: str,
        model: str,
        transport: Callable[[str, str, int], HostedReply],
        *,
        billing_disabled_confirmed: bool,
    ) -> None:
        if (name, model) not in FREE_MODELS:
            raise ValueError("Hosted provider and model are outside the free allowlist")
        if not billing_disabled_confirmed:
            raise ValueError("Confirm the hosted account cannot bill before sending requests")
        self._identity = (name, model)
        self._transport = transport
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
