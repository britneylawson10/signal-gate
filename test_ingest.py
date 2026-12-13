from datetime import datetime, timezone
from db import get_session, init_db
from ingest import ingest_and_evaluate


def main() -> None:
    init_db()
    payload = {
        "source": "apollo_webhook",
        "external_id": "dup_test_001",
        "company_domain": "linear.app",
        "company_name": "Linear",
        "signal_type": "funding_round",
        "occurred_at": datetime.now(timezone.utc).isoformat(),
    }

    with get_session() as session:
        first = ingest_and_evaluate(session, payload)
        second = ingest_and_evaluate(session, payload)

    print("First run  -> inserted:", first.inserted, "| decision:", first.evaluation.decision.value, "| score:", first.evaluation.score)
    print("Second run -> inserted:", second.inserted, "| evaluation:", second.evaluation, "| kept id:", second.event.id)


if __name__ == "__main__":
    main()
