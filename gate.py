from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional
from models import GateDecision, SignalEvent

RULE_VERSION = "v1.0.0"
MAX_SIGNAL_AGE_DAYS = 14


@dataclass(frozen=True)
class EvaluationResult:
    rule_version: str
    decision: GateDecision
    score: float
    reason: str


SIGNAL_WEIGHTS: dict[str, float] = {
    "hiring_gtm_ai": 0.40,
    "funding_round": 0.35,
    "product_launch": 0.25,
    "tech_stack_shift": 0.20,
}


def evaluate_signal(
    event: SignalEvent,
    now: Optional[datetime] = None,
    min_pass_score: float = 0.50,
    min_hold_score: float = 0.25,
) -> EvaluationResult:
    reference_time = now or datetime.now(timezone.utc)

    if not event.company_domain or "." not in event.company_domain:
        return EvaluationResult(
            rule_version=RULE_VERSION,
            decision=GateDecision.REJECT,
            score=0.0,
            reason="missing_or_invalid_company_domain",
        )

    if event.occurred_at is not None:
        occurred = (
            event.occurred_at.replace(tzinfo=timezone.utc)
            if event.occurred_at.tzinfo is None
            else event.occurred_at.astimezone(timezone.utc)
        )
        if reference_time - occurred > timedelta(days=MAX_SIGNAL_AGE_DAYS):
            return EvaluationResult(
                rule_version=RULE_VERSION,
                decision=GateDecision.REJECT,
                score=0.0,
                reason=f"stale_signal_older_than_{MAX_SIGNAL_AGE_DAYS}d",
            )

    base_score = SIGNAL_WEIGHTS.get(event.signal_type, 0.10)
    recency_bonus = 0.15 if event.occurred_at is not None else 0.0
    score = round(min(1.0, base_score + recency_bonus), 2)

    if score >= min_pass_score:
        return EvaluationResult(
            rule_version=RULE_VERSION,
            decision=GateDecision.PASS,
            score=score,
            reason=f"passed_threshold_via_{event.signal_type}",
        )

    if score >= min_hold_score:
        return EvaluationResult(
            rule_version=RULE_VERSION,
            decision=GateDecision.HOLD,
            score=score,
            reason=f"partial_signal_strength_{event.signal_type}",
        )

    return EvaluationResult(
        rule_version=RULE_VERSION,
        decision=GateDecision.REJECT,
        score=score,
        reason=f"low_signal_score_{event.signal_type}",
    )
