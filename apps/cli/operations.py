"""Compose local operational health with a bounded System 1 readiness check."""

import json
from http.client import HTTPConnection, HTTPException
from pathlib import Path

from services.observability.status import ComponentHealth, observe_audit


def health(
    path: Path,
    head: str,
    model_port: int | None,
    model_digest: str | None,
    cost_path: Path | None,
    cost_head: str | None,
) -> tuple[str, bool]:
    if (model_port is None) != (model_digest is None):
        raise ValueError("System 1 readiness requires both a port and an expected manifest hash")
    if (cost_path is None) != (cost_head is None):
        raise ValueError("A research ledger requires a path and its pinned audit head")
    audit = observe_audit(path, head)
    components = [audit.ledger, audit.desk]
    if model_port is not None:
        client = HTTPConnection("127.0.0.1", model_port, timeout=2)
        try:
            client.request("GET", "/health")
            reply = client.getresponse()
            body = json.loads(reply.read(4096))
            ready = (
                reply.status == 200
                and isinstance(body, dict)
                and body.get("status") == "ready"
                and body.get("version") == model_digest
            )
        except (OSError, ValueError, HTTPException):
            ready = False
        finally:
            client.close()
        components.append(
            ComponentHealth(
                component="system1",
                status="healthy" if ready else "down",
                detail="pinned_version_ready" if ready else "unavailable_or_version_mismatch",
            )
        )
    result: dict[str, object] = {}
    if cost_path is not None and cost_head is not None:
        research = observe_audit(cost_path, cost_head)
        components.append(research.ledger.model_copy(update={"component": "research_audit"}))
        result["recorded_decision_costs"] = [cost.model_dump(mode="json") for cost in research.costs]
    result["components"] = [component.model_dump(mode="json") for component in components]
    return json.dumps(result), all(component.status == "healthy" for component in components)
