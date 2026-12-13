import argparse
from collections import Counter
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select
from db import get_session, init_db
from gate import evaluate_signal
from models import GateEvaluation, SignalEvent


def run_replay(
    rule_version: str = "v1.1.0",
    min_pass_score: float = 0.60,
    min_hold_score: float = 0.25,
    reference_time: Optional[datetime] = None,
) -> None:
    init_db()
    now = reference_time or datetime.now(timezone.utc)
    counts: Counter[str] = Counter()

    with get_session() as session:
        events = session.scalars(select(SignalEvent).order_by(SignalEvent.id)).all()

        for ev in events:
            result = evaluate_signal(
                ev,
                now=now,
                min_pass_score=min_pass_score,
                min_hold_score=min_hold_score,
            )
            session.add(
                GateEvaluation(
                    signal_id=ev.id,
                    rule_version=rule_version,
                    decision=result.decision.value,
                    score=result.score,
                    reason=result.reason,
                )
            )
            counts[result.decision.value] += 1
            company = ev.company_name or ev.company_domain or f"signal_{ev.id}"
            print(f"[{rule_version}] {company} -> {result.decision.value} (score={result.score:.2f}, {result.reason})")

    print(f"\n--- Replay Summary ({rule_version}, min_pass={min_pass_score:.2f}) ---")
    print(f"Events replayed : {len(events)}")
    print(f"PASS            : {counts['PASS']}")
    print(f"HOLD            : {counts['HOLD']}")
    print(f"REJECT          : {counts['REJECT']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay stored SignalEvent records under updated gate thresholds.")
    parser.add_argument("--version", default="v1.1.0", help="Rule version tag for new GateEvaluation rows.")
    parser.add_argument("--min-pass", type=float, default=0.60, help="Minimum score required for PASS.")
    parser.add_argument("--min-hold", type=float, default=0.25, help="Minimum score required for HOLD.")
    args = parser.parse_args()
    run_replay(rule_version=args.version, min_pass_score=args.min_pass, min_hold_score=args.min_hold)


if __name__ == "__main__":
    main()
