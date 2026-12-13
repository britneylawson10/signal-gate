import argparse
import json
from collections import Counter
from pathlib import Path
from db import get_session, init_db
from ingest import ingest_and_evaluate


def run_batch(input_path: Path) -> None:
    init_db()
    payloads = json.loads(input_path.read_text(encoding="utf-8-sig"))
    if not isinstance(payloads, list):
        raise ValueError("Input JSON must be a list of signal event objects.")

    counts: Counter[str] = Counter()

    with get_session() as session:
        for item in payloads:
            outcome = ingest_and_evaluate(session, item)
            company = outcome.event.company_name or outcome.event.company_domain or "Unknown"

            if not outcome.inserted:
                counts["DUPLICATE"] += 1
                print(f"[DUPLICATE] {company} ({outcome.event.source}:{outcome.event.external_id}) -> skipped")
                continue

            assert outcome.evaluation is not None
            decision = outcome.evaluation.decision.value
            counts[decision] += 1
            print(
                f"[{decision}] {company} -> score={outcome.evaluation.score:.2f} "
                f"({outcome.evaluation.reason})"
            )

    print("\n--- Batch Summary ---")
    print(f"Total processed : {len(payloads)}")
    print(f"PASS            : {counts['PASS']}")
    print(f"HOLD            : {counts['HOLD']}")
    print(f"REJECT          : {counts['REJECT']}")
    print(f"DUPLICATE       : {counts['DUPLICATE']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run signal-gate batch ingestion and scoring.")
    parser.add_argument("input_file", type=Path, help="Path to JSON file containing signal events.")
    args = parser.parse_args()
    run_batch(args.input_file)


if __name__ == "__main__":
    main()
