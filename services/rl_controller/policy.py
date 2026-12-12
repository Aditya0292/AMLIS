"""Batched offline fitted Q iteration, with simple portable inference."""

from datetime import datetime
from importlib import import_module

from pydantic import FiniteFloat, model_validator

from libs.contracts import CoordinationMode, RoutingAction
from libs.contracts.models import Frozen
from services.rl_controller.replay import Replay, state_index


class Policy(Frozen):
    actions: tuple[CoordinationMode, ...]
    values: tuple[tuple[FiniteFloat, ...], ...]
    visited: tuple[bool, ...]
    training_hash: str
    seed: int
    device: str

    @model_validator(mode="after")
    def validate_table(self) -> "Policy":
        if (
            len(self.values) != 12
            or len(self.visited) != 12
            or not self.actions
            or len(set(self.actions)) != len(self.actions)
            or CoordinationMode.QUANT_ONLY not in self.actions
            or any(len(row) != len(self.actions) for row in self.values)
        ):
            raise ValueError("Invalid policy table")
        return self

    def route(self, state: int, regime_ref: str, version: str) -> RoutingAction:
        if not 0 <= state < 12:
            raise ValueError("Unknown regime state")
        mode = CoordinationMode.QUANT_ONLY
        if self.visited[state]:
            mode = self.actions[max(range(len(self.actions)), key=self.values[state].__getitem__)]
        return RoutingAction(
            regime_state_ref=regime_ref,
            coordination_mode=mode,
            signal_weights={},
            threshold_adjustments={},
            policy_version=version,
        )


def train(
    replay: Replay, validation_boundary: datetime, training_hash: str, seed: int, device: str
) -> Policy:
    replay.require_training_scope(validation_boundary)
    if device not in ("cpu", "cuda"):
        raise ValueError("Expected cpu or cuda")
    torch = import_module("torch")
    if device == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA is unavailable")
    generator = torch.Generator(device=device).manual_seed(seed)
    width = len(replay.actions)
    states, actions, rewards, next_states, continuation = [], [], [], [], []
    for i, frame in enumerate(replay.frames):
        for held in (False, True):
            for a, action in enumerate(replay.actions):
                result = replay.transition(i, held, action)
                has_next = i + 1 < len(replay.frames)
                states.append(state_index(frame, held))
                actions.append(a)
                rewards.append(result.reward)
                next_states.append(state_index(replay.frames[i + 1], result.long) if has_next else 0)
                continuation.append(0.9 if has_next else 0.0)
    codes = torch.tensor([s * width + a for s, a in zip(states, actions, strict=True)], device=device)
    membership = torch.nn.functional.one_hot(codes, 12 * width).T.to(torch.float64)
    counts = membership.sum(dim=1)
    visited = counts.reshape(12, width).any(dim=1)
    step_rewards = torch.tensor(rewards, dtype=torch.float64, device=device)
    discount = torch.tensor(continuation, dtype=torch.float64, device=device)
    successor = torch.tensor(next_states, device=device)
    table = 1e-6 * torch.rand((12, width), generator=generator, device=device, dtype=torch.float64)
    for _ in range(80):
        target = step_rewards + discount * table.max(dim=1).values[successor]
        table = ((membership @ target) / counts.clamp_min(1)).reshape(12, width)
    return Policy(
        actions=replay.actions,
        values=table.cpu().tolist(),
        visited=visited.cpu().tolist(),
        training_hash=training_hash,
        seed=seed,
        device=device,
    )
