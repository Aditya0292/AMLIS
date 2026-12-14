"""Advisory grounding requires trusted receipt metadata before inference."""

from collections.abc import Callable
from datetime import datetime, timedelta

from libs.common.pit import assert_point_in_time
from libs.contracts.models import ResearchEvidence
from services.system1.serving import AdvisoryRequest, AdvisoryResult


def check_grounding(
    evidence: ResearchEvidence, decision: datetime, predict: Callable[[AdvisoryRequest], AdvisoryResult]
) -> AdvisoryResult:
    if decision.utcoffset() != timedelta(0) or evidence.knowable_at.utcoffset() != timedelta(0):
        raise ValueError("UTC required")
    assert_point_in_time(evidence.knowable_at, decision)
    answer = predict(AdvisoryRequest(state=evidence.text))
    if answer.task != "verifier_grounding":
        raise ValueError("Unexpected advisory task")
    return answer
