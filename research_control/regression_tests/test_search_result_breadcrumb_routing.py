#!/usr/bin/env python3
"""
Regression test for automatic search-result breadcrumb routing.

The router must preserve ancestry, source identity, and research-only
status. It must not turn search output into proof.
"""

import hashlib
import json
import tempfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "research_control"))

import event_spine

from route_search_results import route_search_result


LAWS = [
    "No Narrative Smoothing",
    "La Mance Law / Follow the Rivers",
    "No Premature Elimination",
    "No Algorithmic Contamination",
    "No Jurisdictional Assumption",
    "No Centering",
    "No Trust Without Evidence",
]


def write_artifact(path, event_file, source_target, result_status, source_results):
    event = event_spine.record_event(
        agent="SEARCH_EXECUTOR",
        action="SEARCH_TARGET_EXECUTED",
        target=source_target["target_id"],
        laws=LAWS,
        search_scope={"query": '"Joan Unknown Greene" "synthetic breadcrumb"'},
        evidence=str(path),
        result=result_status,
        status="EXECUTED",
        contradiction="Synthetic regression test only.",
        next_action="Route captured search leads.",
        parent_event=source_target["origin_event"],
        event_class="RESEARCH",
        event_file=event_file,
    )

    artifact = {
        "target_id": source_target["target_id"],
        "question": source_target["question"],
        "target_status": "READY",
        "execution_status": "EXECUTED",
        "query": '"Joan Unknown Greene" "synthetic breadcrumb"',
        "results": [
            record
            for source in source_results.values()
            for record in source["results"]
        ],
        "source_results": source_results,
        "errors": [],
        "result_status": result_status,
        "event_id": event["event_id"],
        "note": (
            "Search output is a source lead only. It does not establish "
            "historical proof, identity, or certainty."
        ),
    }

    path.write_text(
        json.dumps(artifact, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )

    reference = {
        "source_kind": "EXECUTOR_RESULT_ARTIFACT",
        "artifact_path": str(path),
        "artifact_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "execution_event_id": event["event_id"],
    }

    return artifact, reference


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        event_file = tmp / "events.jsonl"
        target_file = tmp / "targets.yml"
        target_file.write_text("targets: []\n", encoding="utf-8")

        source_target = {
            "target_id": "ST-TARGET-A",
            "question": "Find records related to Joan Unknown Greene.",
            "reason": "Synthetic regression target.",
            "origin_event": "EVT-PARENT-A",
            "target_type": "DOCUMENT",
            "person_slots": ["Joan Unknown Greene"],
            "jurisdictions": ["Rhode Island"],
            "record_families": ["land"],
            "date_range": {},
            "name_variants": ["Joan Unknown Greene"],
            "laws": LAWS,
            "disproof_record": "Synthetic only.",
            "status": "READY",
        }

        record = {
            "source": "internet_archive",
            "record_id": "BREADCRUMB-001",
            "title": "Synthetic newly discovered record",
            "creator": "Synthetic Creator",
            "date": "1682",
            "url": "https://example.invalid/BREADCRUMB-001",
            "description": "Synthetic breadcrumb.",
        }

        artifact_path = tmp / "synthetic-result.json"
        result, reference = write_artifact(
            artifact_path,
            event_file,
            source_target,
            "FOUND",
            {
                "internet_archive": {
                    "results": [record],
                    "error": None,
                }
            },
        )

        routed = route_search_result(
            result=result,
            source_target=source_target,
            target_file=target_file,
            event_file=event_file,
            source_reference=reference,
        )

        generated = routed["generated"]
        assert len(generated) == 1, (
            f"Expected one child target; got {len(generated)}"
        )
        child = generated[0]
        execution_id = reference["execution_event_id"]

        assert child["origin_event"] == execution_id
        print("PASS: child target inherits execution event ancestry")

        assert child["source_identifier"] == record["url"]
        print("PASS: breadcrumb source identifier is preserved")

        assert child["person_slots"] == []
        assert child["name_variants"] == []
        assert child["record_families"] == []

        child_reason = child.get("reason", "").lower()
        assert "unverified" in child_reason
        assert "joan unknown greene" in child_reason
        assert "synthetic breadcrumb" in child_reason
        assert "for joan unknown greene" not in child["question"].lower()

        print("PASS: routed result does not inherit person identity")
        print("PASS: routed result does not inherit record-family attribution")
        print("PASS: originating search context remains unverified and traceable")

        assert child["status"] == "READY_SHADOW"
        print("PASS: breadcrumb child target remains READY_SHADOW")

        result_text = json.dumps(result, ensure_ascii=False)
        assert "PROOF" not in result_text
        assert "source lead only" in result["note"]
        print("PASS: search result remains source-lead-only")

        no_result_path = tmp / "synthetic-no-results.json"
        no_result, no_result_reference = write_artifact(
            no_result_path,
            event_file,
            source_target,
            "NO_RESULTS",
            {
                "internet_archive": {
                    "results": [],
                    "error": None,
                }
            },
        )

        no_result_routed = route_search_result(
            result=no_result,
            source_target=source_target,
            target_file=target_file,
            event_file=event_file,
            source_reference=no_result_reference,
        )

        assert no_result_routed["generated"] == []
        assert no_result_routed["routing_receipts"] == []
        print("PASS: NO_RESULTS produces no fabricated child target")

        print("SEARCH-RESULT BREADCRUMB ROUTING REGRESSION TEST: PASS")


if __name__ == "__main__":
    main()
