# signal-gate

Deterministic GTM signal ingestion, scoring, and replay gate built with Python and SQLAlchemy. Designed to prevent duplicate processing, filter invalid or stale signals before expensive enrichment or outreach spend, and keep an auditable evaluation history across rule versions.

## Architecture

- `models.py` — SQLAlchemy ORM definitions for `SignalEvent` (with a unique constraint on `(source, external_id)`) and `GateEvaluation` (versioned by `rule_version` with `decision`, `score`, and `reason`).
- `db.py` — Database engine setup, `init_db()`, and the `get_session()` context manager for atomic commits and rollbacks.
- `gate.py` — Staged evaluation logic: hard rejection checks (valid `company_domain` and a 14-day freshness window) followed by weighted signal scoring (`PASS`, `HOLD`, `REJECT`).
- `ingest.py` — Idempotent `ingest_and_evaluate()` entry point that normalizes incoming payloads, skips existing `(source, external_id)` events, and persists new events and initial evaluations in a single transaction.
- `cli.py` — Command-line batch runner for JSON signal files, printing per-event outcomes and summary counts (`PASS`, `HOLD`, `REJECT`, `DUPLICATE`).
- `replay.py` — Back-testing and re-evaluation utility that runs stored `SignalEvent` records against updated `rule_version` tags and score thresholds without re-ingesting raw events.
- `smoke_test.py`, `test_ingest.py`, `test_gate_and_ingest.py` — Verification script and `pytest` suites covering ingestion idempotency, hard gates, scoring, and replay behavior.

## Data Model

### `SignalEvent`
Stores normalized raw GTM signals with deduplication enforced at the database layer:
- Unique key: `(source, external_id)` so repeated deliveries of the same external event are idempotent.
- Core fields: `id`, `source`, `external_id`, `company_name`, `company_domain`, signal attributes/timestamps, and ingestion metadata.

### `GateEvaluation`
Stores immutable, rule-versioned evaluation records linked to `SignalEvent`:
- Foreign key: `signal_id` referencing `SignalEvent.id`.
- Evaluation fields: `id`, `signal_id`, `rule_version` (for example `v1.0.0`, `v1.1.0`), `decision` (`PASS`, `HOLD`, `REJECT`), `score`, and `reason`.

## Gating & Scoring Thresholds

1. **Hard Rejection Gates (`gate.py`)**
   - **Company domain check:** Rejects events with missing or invalid `company_domain` (`score = 0.00`, `REJECT`).
   - **Recency check:** Rejects stale signals older than **14 days** (`score = 0.00`, `REJECT`).

2. **Weighted Scoring & Decisions**
   - Events passing hard gates are scored deterministically based on signal attributes and mapped to decisions using configurable thresholds (defaulting to `min_pass = 0.50` / `0.60` in replay and `min_hold = 0.25`):
     - `PASS` — Meets or exceeds the pass score threshold.
     - `HOLD` — Falls between the hold threshold (default `0.25`) and the pass threshold.
     - `REJECT` — Below the hold threshold (or caught by a hard gate).

## Quickstart (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install sqlalchemy pytest
python smoke_test.py
python cli.py sample_signals.json
python replay.py --version v1.1.0 --min-pass 0.60
pytest -v
