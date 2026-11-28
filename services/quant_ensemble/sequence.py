"""Temporal convolution over the last eight observed daily log returns, in percent."""

from importlib import import_module
from math import fsum, isfinite, tanh
from typing import Self

from pydantic import model_validator

from services.quant_ensemble.trees import Artifact, sigmoid


class TemporalModel(Artifact):
    kernels: tuple[tuple[float, float, float], ...]
    biases: tuple[float, ...]
    weights: tuple[float, ...]
    intercept: float

    @model_validator(mode="after")
    def validate_dimensions(self) -> Self:
        if len(self.kernels) != 4 or len(self.biases) != 4 or len(self.weights) != 24:
            raise ValueError("Expected four filters and a 24-weight output layer")
        return self

    def probability(self, history: tuple[float, ...]) -> float:
        if len(history) != 8 or not all(isfinite(value) for value in history):
            raise ValueError("Expected eight finite trailing returns")
        hidden = [
            tanh(bias + fsum(k * r for k, r in zip(kernel, history[i : i + 3], strict=True)))
            for kernel, bias in zip(self.kernels, self.biases, strict=True)
            for i in range(6)
        ]
        return sigmoid(self.intercept + fsum(w * h for w, h in zip(self.weights, hidden, strict=True)))


def fit_temporal(history: list[tuple[float, ...]], labels: list[int], device: str) -> TemporalModel:
    if len(history) != len(labels) or set(labels) != {0, 1}:
        raise ValueError("Temporal training requires aligned examples from both classes")
    if any(len(row) != 8 or not all(isfinite(value) for value in row) for row in history):
        raise ValueError("Expected eight finite trailing returns per example")
    torch = import_module("torch")
    if device not in ("cpu", "cuda") or (device == "cuda" and not torch.cuda.is_available()):
        raise ValueError(f"Requested training device unavailable: {device}")
    torch.manual_seed(17)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cuda.matmul.allow_tf32 = False
    x = torch.tensor(history, dtype=torch.float32, device=device).unsqueeze(1)
    y = torch.tensor(labels, dtype=torch.float32, device=device)
    conv = torch.nn.Conv1d(1, 4, 3)
    head = torch.nn.Linear(24, 1)
    network = torch.nn.Sequential(conv, torch.nn.Tanh(), torch.nn.Flatten(), head).to(device)
    optimizer = torch.optim.Adam(network.parameters(), lr=0.01)
    for _ in range(40):
        optimizer.zero_grad()
        loss = torch.nn.functional.binary_cross_entropy_with_logits(network(x).flatten(), y)
        loss.backward()
        optimizer.step()
    model = TemporalModel(
        kernels=conv.weight.detach().cpu()[:, 0, :].tolist(),
        biases=conv.bias.detach().cpu().tolist(),
        weights=head.weight.detach().cpu()[0].tolist(),
        intercept=float(head.bias.detach().cpu().item()),
    )
    with torch.no_grad():
        reference = torch.sigmoid(network(x)).flatten().cpu().tolist()
    if any(abs(model.probability(h) - p) > 1e-5 for h, p in zip(history, reference, strict=True)):
        raise RuntimeError("Temporal model export failed inference parity")
    return model
