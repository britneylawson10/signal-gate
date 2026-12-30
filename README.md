# signal-gate

A deterministic GTM signal ingestion, scoring, and replay gate in Python and SQLAlchemy. I built it to stop duplicate webhook runs, drop bad or stale signals before paying for enrichment or outreach, and keep a clear history of how decisions change across rule versions.

## How it's wired

- `models.py`: SQLAlchemy models for `SignalEvent` (unique on `(source, external_id)`) and `GateEvaluation` (tagged with `rule_version`, `decision`, `score`, and `reason`).
- `db.py`: Engine setup, `init_db()`, and `get_session()` for atomic commits and rollbacks.
- `gate.py`: Hard checks first (valid `company_domain` and a 14-day freshness window), then weighted scoring into `PASS`, `HOLD`, or `REJECT`.
- `ingest.py`: `ingest_and_evaluate()` normalizes payloads, skips duplicates by `(source, external_id)`, and writes the event plus its first evaluation in one transaction.
- `cli.py`: Batch runner for JSON signal files that prints each outcome and totals for `PASS`, `HOLD`, `REJECT`, and `DUPLICATE`.
- `replay.py`: Re-runs stored `SignalEvent` rows against new `rule_version` tags and score cutoffs without re-pulling raw feeds.
- `smoke_test.py`, `test_ingest.py`, `test_gate_and_ingest.py`: Smoke check and `pytest` suites for idempotency, hard gates, scoring, and replays.

## Data model

### `SignalEvent`
Stores normalized incoming signals with deduplication enforced in the database:
- Unique key: `(source, external_id)` so retries stay idempotent.
- Fields: `id`, `source`, `external_id`, `company_name`, `company_domain`, signal attributes and timestamps, and ingestion metadata.

### `GateEvaluation`
Stores append-only evaluation history tied to a signal:
- Foreign key: `signal_id` pointing to `SignalEvent.id`.
- Fields: `id`, `signal_id`, `rule_version` (such as `v1.0.0` or `v1.1.0`), `decision` (`PASS`, `HOLD`, `REJECT`), `score`, and `reason`.

## Gating and scoring rules

1. **Hard rejects (`gate.py`)**
   - Missing or bad `company_domain`: `score = 0.00`, `REJECT`.
   - Older than **14 days**: `score = 0.00`, `REJECT`.

2. **Weights and buckets**
   - `SIGNAL_WEIGHTS` uses unnormalized weights that add up to `1.20` (`hiring_gtm_ai: 0.40`, `funding_round: 0.35`, `product_launch: 0.25`, `tech_stack_shift: 0.20`), so scores are additive weights rather than a `0.0-1.0` probability.
   - Events that clear the hard gates map to configurable cutoffs (defaults to `min_pass = 0.50` or `0.60` in replay, and `min_hold = 0.25`):
     - `PASS`: hits or clears the pass threshold.
     - `HOLD`: lands between `min_hold` (default `0.25`) and the pass threshold.
     - `REJECT`: falls under `min_hold`, or fails a hard gate.

## Run it locally (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install sqlalchemy pytest
python smoke_test.py
python cli.py sample_signals.json
python replay.py --version v1.1.0 --min-pass 0.60
pytest -v