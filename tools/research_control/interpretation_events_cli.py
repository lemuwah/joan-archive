#!/usr/bin/env python3
"""Read and append working interpretation histories."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.research_control.interpretation_events import (
    DEFAULT_LEDGER,
    append_event,
    current_state,
    load_history,
)


def display_ledger(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def command_list(ledger: Path) -> int:
    state = current_state(ledger)

    print("WORKING INTERPRETATIONS ΓÇö NOT VERIFIED FACTS")
    print(f"Ledger: {display_ledger(ledger)}")

    if not state:
        print("No interpretation history recorded.")
        return 0

    for interpretation_id, record in sorted(state.items()):
        print()
        print(f"ID: {interpretation_id}")
        print(f"Status: {record['new_status']}")
        print(f"Latest event: {record['event_id']}")
        print(f"Updated: {record['timestamp']}")
        print(f"Interpretation: {record['interpretation']}")

    return 0


def command_history(ledger: Path, interpretation_id: str) -> int:
    history = load_history(ledger)
    matches = [
        record for record in history
        if record["interpretation_id"] == interpretation_id
    ]

    print(f"HISTORY: {interpretation_id}")
    print("Working assessments only ΓÇö not verified facts.")

    if not matches:
        print("No history found for this interpretation.")
        return 0

    for index, record in enumerate(matches, 1):
        print()
        print(f"Revision {index}: {record['event_id']}")
        print(f"Action: {record['action']}")
        print(
            f"Status: {record['previous_status']} "
            f"-> {record['new_status']}"
        )
        print(f"Timestamp: {record['timestamp']}")
        print(f"Interpretation: {record['interpretation']}")
        print(f"Reason: {record['reason']}")
        print("Supporting basis:")
        for item in record["supporting_basis"]:
            print(f"  - {item}")
        print("Contradicting basis:")
        for item in record["contradicting_basis"]:
            print(f"  - {item}")
        print("Alternatives:")
        for item in record["alternative_interpretations"]:
            print(f"  - {item}")
        print("Uncertainty:")
        for item in record["uncertainty"]:
            print(f"  - {item}")

        for label, field in (
            ("Claim references", "claim_refs"),
            ("Evidence references", "evidence_refs"),
            ("Source references", "source_refs"),
        ):
            print(f"{label}:")
            for item in record[field]:
                print(f"  - {item}")
            if not record[field]:
                print("  - None recorded")

        print(f"Next test: {record['next_test']}")
        provenance = record["provenance"]
        print(
            "Provenance: "
            f"{provenance['actor_type']} / "
            f"{provenance['actor']} / "
            f"{provenance['platform']}"
        )
        if provenance.get("session"):
            print(f"Session: {provenance['session']}")

    return 0


def read_event(path: Path) -> dict:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Input file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Input JSON is invalid: {exc}") from exc

    if not isinstance(record, dict):
        raise ValueError("Input JSON must contain one event object.")

    return record


def command_append(
    ledger: Path,
    json_file: Path,
    dry_run: bool,
) -> int:
    record = read_event(json_file)

    if dry_run:
        with tempfile.TemporaryDirectory(
            prefix="joan-interpretation-dry-run-"
        ) as temporary:
            test_ledger = Path(temporary) / "interpretations.jsonl"

            if ledger.exists():
                shutil.copyfile(ledger, test_ledger)

            append_event(record, test_ledger)

        print(
            f"DRY-RUN OK: {record['event_id']} would append -> "
            f"{display_ledger(ledger)}"
        )
        print("No production ledger was modified.")
        return 0

    append_event(record, ledger)
    print(
        f"APPENDED {record['event_id']} -> {display_ledger(ledger)}"
    )
    print("Status is a working interpretation, not proof or verification.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Read and append Joan Archive working interpretation histories. "
            "These statuses are not evidence verification or proof."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser(
        "list",
        help="list the latest status of each interpretation",
    )
    list_parser.add_argument(
        "--ledger-path", type=Path, default=DEFAULT_LEDGER
    )

    history_parser = subparsers.add_parser(
        "history",
        help="show every revision of one interpretation",
    )
    history_parser.add_argument("interpretation_id")
    history_parser.add_argument(
        "--ledger-path", type=Path, default=DEFAULT_LEDGER
    )

    append_parser = subparsers.add_parser(
        "append",
        help="append one validated interpretation event from JSON",
    )
    append_parser.add_argument("json_file", type=Path)
    append_parser.add_argument(
        "--ledger-path", type=Path, default=DEFAULT_LEDGER
    )
    append_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate against a temporary copy without changing the ledger",
    )

    args = parser.parse_args()

    try:
        if args.command == "list":
            return command_list(args.ledger_path)

        if args.command == "history":
            return command_history(
                args.ledger_path, args.interpretation_id
            )

        if args.command == "append":
            return command_append(
                args.ledger_path, args.json_file, args.dry_run
            )

    except (ValueError, OSError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
