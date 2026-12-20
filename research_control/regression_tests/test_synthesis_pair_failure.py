#!/usr/bin/env python3
"""Diagnostic regression: a second-ledger publication failure must be visible."""

import importlib.util
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "tools/synthesis_workflow/synthesize_legacy_pages.py"

spec = importlib.util.spec_from_file_location("synthesis_pair_failure_test", SCRIPT)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Cannot load synthesis script: {SCRIPT}")

synthesis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(synthesis)


def main() -> None:
    old_paths = (
        synthesis.ROOT,
        synthesis.PEOPLE_DIR,
        synthesis.OBSERVATIONS,
        synthesis.PROPOSALS,
    )

    try:
        with tempfile.TemporaryDirectory(prefix="synthesis-pair-failure-") as temp:
            root = Path(temp)
            people = root / "people"
            people.mkdir()
            (people / "sample.md").write_text(
                "# Synthetic page\n", encoding="utf-8"
            )

            observations_path = root / "data/research/legacy_observations.jsonl"
            proposals_path = root / "data/research/synthesis_proposals.jsonl"
            observations_path.parent.mkdir(parents=True)

            old_observations = (
                b'{"observation_id":"OLD-OBS","value":"preserve"}\n'
            )
            old_proposals = (
                b'{"proposal_id":"OLD-PROP","human_disposition":"KEEP"}\n'
            )
            observations_path.write_bytes(old_observations)
            proposals_path.write_bytes(old_proposals)

            synthesis.ROOT = root
            synthesis.PEOPLE_DIR = people
            synthesis.OBSERVATIONS = observations_path
            synthesis.PROPOSALS = proposals_path

            real_replace = os.replace
            def fail_second_replace(source, destination):
                if Path(destination) == proposals_path:
                    raise OSError("simulated second-ledger publication failure")
                return real_replace(source, destination)

            with patch.object(os, "replace", side_effect=fail_second_replace):
                try:
                    synthesis.build(check=False)
                except OSError as error:
                    if "second-ledger" not in str(error):
                        raise
                else:
                    raise AssertionError("Expected simulated publication failure")

            observations_after = observations_path.read_bytes()
            proposals_after = proposals_path.read_bytes()
            journal = synthesis.transaction_journal_path()

            print("Failure injected at proposals-ledger publication.")
            if proposals_after != old_proposals:
                raise AssertionError(
                    "Proposals ledger changed despite injected second-replace failure"
                )

            # The first ledger may have been published, but the transaction
            # journal must preserve both originals until recovery is verified.
            if observations_after != old_observations:
                if not journal.exists():
                    raise AssertionError(
                        "Partial publication occurred without a recovery journal"
                    )
                print("Partial publication detected; recovery journal preserved.")
            else:
                print("Original observations ledger remained intact.")

            if not journal.exists():
                raise AssertionError(
                    "Failed publication did not preserve its recovery journal"
                )

            synthesis._recover_transaction()

            if observations_path.read_bytes() != old_observations:
                raise AssertionError(
                    "Recovery did not restore original observations bytes"
                )
            if proposals_path.read_bytes() != old_proposals:
                raise AssertionError(
                    "Recovery did not restore original proposals bytes"
                )
            if journal.exists():
                raise AssertionError(
                    "Recovery journal remained after verified recovery"
                )

            print("Both original ledgers restored and verified.")
            print("Recovery journal cleared after verification.")

    finally:
        (
            synthesis.ROOT,
            synthesis.PEOPLE_DIR,
            synthesis.OBSERVATIONS,
            synthesis.PROPOSALS,
        ) = old_paths

    print("SYNTHESIS PAIR FAILURE DIAGNOSTIC: COMPLETE")


if __name__ == "__main__":
    main()
