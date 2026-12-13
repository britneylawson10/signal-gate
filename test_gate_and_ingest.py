from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from gate import evaluate_signal
from ingest import ingest_and_evaluate
from models import Base, GateDecision, SignalEvent


def _make_session():
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return SessionLocal()


def test_pass_hiring_gtm_ai():
    now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
    ev = SignalEvent(
        source="apollo",
        external_id="1",
        company_domain="acmeai.com",
        signal_type="hiring_gtm_ai",
        raw_payload="{}",
        occurred_at=now - timedelta(days=2),
    )
    res = evaluate_signal(ev, now=now)
    assert res.decision == GateDecision.PASS
    assert res.score == 0.55


def test_hold_tech_stack_shift():
    now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
    ev = SignalEvent(
        source="apollo",
        external_id="2",
        company_domain="attio.com",
        signal_type="tech_stack_shift",
        raw_payload="{}",
        occurred_at=now - timedelta(days=1),
    )
    res = evaluate_signal(ev, now=now)
    assert res.decision == GateDecision.HOLD
    assert res.score == 0.35


def test_reject_missing_domain():
    now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
    ev = SignalEvent(
        source="apollo",
        external_id="3",
        company_domain=None,
        signal_type="funding_round",
        raw_payload="{}",
        occurred_at=now - timedelta(days=1),
    )
    res = evaluate_signal(ev, now=now)
    assert res.decision == GateDecision.REJECT
    assert res.score == 0.0
    assert res.reason == "missing_or_invalid_company_domain"


def test_reject_stale_signal():
    now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
    ev = SignalEvent(
        source="apollo",
        external_id="4",
        company_domain="oldcorp.io",
        signal_type="hiring_gtm_ai",
        raw_payload="{}",
        occurred_at=now - timedelta(days=20),
    )
    res = evaluate_signal(ev, now=now)
    assert res.decision == GateDecision.REJECT
    assert res.score == 0.0
    assert res.reason == "stale_signal_older_than_14d"


def test_ingest_idempotency():
    now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
    payload = {
        "source": "apollo_webhook",
        "external_id": "dup_100",
        "company_domain": "linear.app",
        "company_name": "Linear",
        "signal_type": "funding_round",
        "occurred_at": now.isoformat(),
    }
    with _make_session() as session:
        first = ingest_and_evaluate(session, payload, now=now)
        second = ingest_and_evaluate(session, payload, now=now)
        session.commit()

        assert first.inserted is True
        assert first.evaluation is not None
        assert first.evaluation.decision == GateDecision.PASS
        assert second.inserted is False
        assert second.evaluation is None
        assert second.event.id == first.event.id
