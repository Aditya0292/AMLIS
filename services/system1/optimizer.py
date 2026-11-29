"""CPU AdamW state for full fine-tuning when the CUDA device has limited memory."""

from collections.abc import Callable
from inspect import signature
from types import MethodType
from typing import Any


def offload_adamw(adamw: Callable[..., Any]) -> Callable[..., Any]:
    """Reuse PyTorch AdamW one parameter at a time, keeping its moments on CPU."""
    accepted = signature(adamw).parameters

    def construct(*args: Any, **kwargs: Any) -> Any:
        optimizer = adamw(*args, **kwargs)

        def step(current: Any, closure: Callable[[], Any] | None = None) -> None:
            if closure is not None:
                raise ValueError("CPU AdamW offload expects gradients computed before step")
            for group in current.param_groups:
                options = {
                    name: group[name] for name in current.defaults if name in group and name in accepted
                }
                options.update(foreach=False, capturable=False, fused=False)
                for parameter in group["params"]:
                    if parameter.grad is None:
                        continue
                    local = parameter.detach().to("cpu", copy=True)
                    local.grad = parameter.grad.detach().to("cpu")
                    delegate = adamw([local], **options)
                    if parameter in current.state:
                        delegate.state[local] = current.state[parameter]
                    delegate.step()
                    current.state[parameter] = delegate.state[local]
                    parameter.detach().copy_(local)

        optimizer.step = MethodType(step, optimizer)
        return optimizer

    return construct
