"""Metered completion with strict structured responses."""

import json
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from time import monotonic_ns
from typing import Protocol

from pydantic import ValidationError

from libs.common.pit import assert_point_in_time
from libs.contracts.models import AnalystReport, LLMCallRecord, ResearchEvidence


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int
    output_tokens: int


class Provider(Protocol):
    name: str
    model: str

    def complete(self, prompt: str, max_output: int) -> Completion: ...


@dataclass(frozen=True)
class Limits:
    input_price: int
    output_price: int
    call: int
    decision: int
    run: int
    price_version: str
    max_output: int
    retry_attempts: int = 0

    def __post_init__(self) -> None:
        if (
            min(self.input_price, self.output_price, self.call, self.decision, self.run) < 0
            or self.max_output <= 0
            or not 0 <= self.retry_attempts <= 2
        ):
            raise ValueError("Invalid research pricing or budget")


class Meter:
    def __init__(self, limits: Limits, audit: Callable[[LLMCallRecord], None], *, run_id: str) -> None:
        if not run_id.strip():
            raise ValueError("A research meter requires an explicit run ID")
        self.limits = limits
        self.audit = audit
        self._run_id = run_id
        self._sequence = 0
        self.spent = 0
        self.decision_spent = 0
        self.decision: datetime | None = None
        self._cache: OrderedDict[str, tuple[str, str]] = OrderedDict()
        self._halted = False

    def _next_call_id(self, prompt_hash: str) -> str:
        self._sequence += 1
        identity = json.dumps([self._run_id, self._sequence, prompt_hash], separators=(",", ":"))
        return sha256(identity.encode()).hexdigest()

    def call(
        self,
        provider: Provider,
        role: str,
        prompt_text: str,
        evidence: tuple[ResearchEvidence, ...],
        decision: datetime,
    ) -> AnalystReport | None:
        if decision.utcoffset() is None or (self.decision is not None and decision < self.decision):
            raise ValueError("Expected chronological timezone-aware research decisions")
        if decision != self.decision:
            self.decision_spent = 0
            self.decision = decision
        seen = set()
        for item in evidence:
            assert_point_in_time(item.knowable_at, decision)
            if item.evidence_id in seen:
                raise ValueError("Duplicate evidence reference")
            seen.add(item.evidence_id)
        prompt = json.dumps(
            {
                "role": role,
                "instruction": prompt_text,
                "as_of": decision.isoformat(),
                "evidence": [e.model_dump(mode="json") for e in evidence],
            },
            sort_keys=True,
        )
        nbytes = len(prompt.encode())
        limits = self.limits
        reserve = nbytes * limits.input_price + limits.max_output * limits.output_price
        start = monotonic_ns()
        prompt_hash = sha256(prompt.encode()).hexdigest()
        call_id = self._next_call_id(prompt_hash)
        key = json.dumps([provider.name, provider.model, prompt_hash, limits.max_output])

        def record(status: str, used_in: int = 0, used_out: int = 0, cost: int = 0) -> None:
            self.audit(
                LLMCallRecord.model_validate(
                    {
                        "call_id": call_id,
                        "timestamp": decision,
                        "provider": provider.name,
                        "model": provider.model,
                        "prompt_hash": prompt_hash,
                        "input_tokens": used_in,
                        "output_tokens": used_out,
                        "cost_microusd": cost,
                        "elapsed_ms": (monotonic_ns() - start) // 1_000_000,
                        "price_version": limits.price_version,
                        "status": status,
                    }
                )
            )

        cached = self._cache.get(key)
        if cached is not None and not self._halted:
            payload, digest = cached
            if sha256(payload.encode()).hexdigest() != digest:
                raise ValueError("Cached research response checksum mismatch")
            self._cache.move_to_end(key)
            record("cached")
            return AnalystReport.model_validate_json(payload, strict=True)
        for attempt in range(limits.retry_attempts + 1):
            if (
                self._halted
                or reserve > limits.call
                or self.decision_spent + reserve > limits.decision
                or self.spent + reserve > limits.run
                or nbytes > 32768
            ):
                record("denied")
                return None
            record("started")
            self.spent += reserve
            self.decision_spent += reserve
            try:
                reply = provider.complete(prompt, limits.max_output)
                break
            except OSError:
                record("unavailable", cost=reserve)
                if attempt == limits.retry_attempts:
                    return None
                call_id = self._next_call_id(prompt_hash)
                start = monotonic_ns()
        else:
            raise RuntimeError("No research attempt executed")
        if min(reply.input_tokens, reply.output_tokens) < 0:
            self._halted = True
            record("over_limit", cost=reserve)
            return None

        actual = reply.input_tokens * limits.input_price + reply.output_tokens * limits.output_price
        self.spent += actual - reserve
        self.decision_spent += actual - reserve
        if reply.input_tokens > nbytes or reply.output_tokens > limits.max_output:
            self._halted = True
            record("over_limit", reply.input_tokens, reply.output_tokens, actual)
            return None
        try:
            if len(reply.text.encode()) > 4096:
                raise ValueError("Completion exceeds maximum size")
            report = AnalystReport.model_validate_json(reply.text, strict=True)
            if report.role != role or not set(report.citations) <= seen:
                raise ValueError("Unknown role or evidence")
            if report.stance != "neutral" and not report.citations:
                raise ValueError("Directional report requires evidence")
        except (ValidationError, ValueError):
            record("invalid", reply.input_tokens, reply.output_tokens, actual)
            return None
        record("valid", reply.input_tokens, reply.output_tokens, actual)
        self._cache[key] = (reply.text, sha256(reply.text.encode()).hexdigest())
        if len(self._cache) > 256:
            self._cache.popitem(last=False)
        return report
