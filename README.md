# signal-gate

Deterministic GTM signal ingestion, scoring, and replay gate built with Python and SQLAlchemy. Designed to prevent duplicate processing, filter invalid or stale signals before expensive enrichment/outreach spend, and preserve an auditable evaluation history across rule versions.

## Architecture

- `models.py` — SQLAlchemy ORM schema (`SignalEvent` with `(source, external_id)` unique constraint, and `GateEvaluation` with `rule_version`, `decision`, `score`, and `reason`).
- `db.py` — Engine configuration, `init_db()`, and atomic `get_session()` context manager with automatic commit/rollback.
- `gate.py` — Hard rejection gates (valid `company_domain` and `14`-day signal freshness window) followed by weighted scoring (`PASS >= 0.50`, `HOLD 0.25-0.49`, `REJECT < 0.25`).
- `ingest.py` — Idempotent `ingest_and_evaluate()` entry point that normalizes payloads, skips existing `(source, external_id)` records, and writes new events + evaluations in one transaction.
- `cli.py` — JSON batch runner with per-event output and summary counts (`PASS`, `HOLD`, `REJECT`, `DUPLICATE`).
- `replay.py` — Re-evaluates stored `SignalEvent` rows under a new `rule_version` and threshold configuration without re-ingesting.

## Quickstart (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install sqlalchemy pytest
python smoke_test.py
python cli.py sample_signals.json
python replay.py --version v1.1.0 --min-pass 0.60
pytest -v
