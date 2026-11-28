"""Offline provider used to verify graph behaviour and metering."""

import json

from services.llm_research.provider import Completion


class MockProvider:
    name = "fixture"

    def __init__(self, model: str = "mock-v1") -> None:
        self.model = model

    def complete(self, prompt: str, max_output: int) -> Completion:
        payload = json.loads(prompt)
        role = payload["role"]
        inputs = payload["evidence"]
        # Fixture stances derive from trusted typed fixture values, not arbitrary instructions.
        stance = "neutral"
        citations = []
        if inputs:
            citations = [inputs[0]["evidence_id"]]
            signal = inputs[0]["text"]
            if signal == "signal=positive" or role == "bull":
                stance = "bull"
            if signal == "signal=negative" or role == "bear":
                stance = "bear"
        if role == "facilitator":
            votes = [item for item in inputs if item["source"] == "debate"]
            bulls = [item for item in votes if item["text"] == "stance=bull"]
            bears = [item for item in votes if item["text"] == "stance=bear"]
            if len(bulls) > len(votes) / 2 and len(votes) == 3:
                stance, citations = "bull", [item["evidence_id"] for item in bulls]
            elif len(bears) > len(votes) / 2 and len(votes) == 3:
                stance, citations = "bear", [item["evidence_id"] for item in bears]
            else:
                stance, citations = "neutral", []
        text = json.dumps(
            {"role": role, "stance": stance, "rationale": "Offline fixture analysis", "citations": citations}
        )
        output = len(text.split())
        if output > max_output:
            raise OSError("Fixture completion budget too small")
        return Completion(text, len(prompt.split()), output)
