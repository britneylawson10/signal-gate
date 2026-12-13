import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session
from gate import EvaluationResult, evaluate_signal
from models import GateEvaluation, SignalEvent


@dataclass(frozen=True)
class IngestOutcome:
    event: SignalEvent
    evaluation: Optional[EvaluationResult]
    inserted: bool


def _parse_occurred_at(raw_value: Any) -> Optional[datetime]:
    if raw_value is None:
        return None
    if isinstance(raw_value, datetime):
        dt = raw_value
    elif isinstance(raw_value, str):
        dt = datetime.fromisoformat(raw_value.replace("Z", "+00:00"))
    else:
        raise ValueError(f"Unsupported occurred_at value: {raw_value!r}")

    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def ingest_and_evaluate(
    session: Session,
    payload: dict[str, Any],
    now: Optional[datetime] = None,
) -> IngestOutcome:
    source = str(payload["source"]).strip()
    external_id = str(payload["external_id"]).strip()

    existing = session.execute(
        select(SignalEvent).where(
            SignalEvent.source == source,
            SignalEvent.external_id == external_id,
        )
    ).scalar_one_or_none()

    if existing is not None:
        return IngestOutcome(event=existing, evaluation=None, inserted=False)

    domain_raw = payload.get("company_domain")
    company_domain = (
        domain_raw.strip().lower()
        if isinstance(domain_raw, str) and domain_raw.strip()
        else None
    )

    name_raw = payload.get("company_name")
    company_name = (
        name_raw.strip()
        if isinstance(name_raw, str) and name_raw.strip()
        else None
    )

    event = SignalEvent(
        source=source,
        external_id=external_id,
        company_domain=company_domain,
        company_name=company_name,
        signal_type=str(payload.get("signal_type", "unknown")).strip(),
        raw_payload=json.dumps(payload, sort_keys=True),
        occurred_at=_parse_occurred_at(payload.get("occurred_at")),
    )
    session.add(event)
    session.flush()

    result = evaluate_signal(event, now=now)
    session.add(
        GateEvaluation(
            signal_id=event.id,
            rule_version=result.rule_version,
            decision=result.decision.value,
            score=result.score,
            reason=result.reason,
        )
    )

    return IngestOutcome(event=event, evaluation=result, inserted=True)
