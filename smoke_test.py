from datetime import datetime, timedelta, timezone
from db import get_session, init_db
from gate import evaluate_signal
from models import GateEvaluation, SignalEvent


def run_smoke() -> None:
    init_db()
    now = datetime.now(timezone.utc)

    sample_events = [
        SignalEvent(
            source="apollo_webhook",
            external_id="sig_001",
            company_domain="acmeai.com",
            company_name="Acme AI",
            signal_type="hiring_gtm_ai",
            raw_payload='{"role":"Founding GTM Engineer","location":"New York, NY"}',
            occurred_at=now - timedelta(days=2),
        ),
        SignalEvent(
            source="apollo_webhook",
            external_id="sig_002",
            company_domain=None,
            company_name="No Domain Labs",
            signal_type="funding_round",
            raw_payload='{"round":"Series A"}',
            occurred_at=now - timedelta(days=1),
        ),
    ]

    with get_session() as session:
        for ev in sample_events:
            session.add(ev)
            session.flush()
            result = evaluate_signal(ev, now=now)
            session.add(
                GateEvaluation(
                    signal_id=ev.id,
                    rule_version=result.rule_version,
                    decision=result.decision.value,
                    score=result.score,
                    reason=result.reason,
                )
            )
            print(ev.company_name, "->", result.decision.value, result.score, result.reason)


if __name__ == "__main__":
    run_smoke()
