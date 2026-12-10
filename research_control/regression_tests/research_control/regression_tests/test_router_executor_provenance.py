from pathlib import Path
import hashlib
import json
import pytest
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "research_control"))

from event_spine import record_event
import quest_events
from quest_events import append_target_enrollment
from route_search_results import route_search_result


def test_deferred_router_lead_retains_executor_artifact_provenance(tmp_path):
    target_file = tmp_path / "targets.yml"
    event_file = tmp_path / "events.jsonl"
    artifact_path = tmp_path / "synthetic.json"
    target_file.write_text("targets: []\n", encoding="utf-8")

    records = [
        {
            "record_id": f"RECORD-{index:03d}",
            "title": f"Synthetic record {index}",
            "url": f"https://example.invalid/record-{index:03d}",
            "description": f"Synthetic description {index}",
        }
        for index in range(101)
    ]

    source_target = {
        "target_id": "ST-SYNTHETIC-SOURCE",
        "question": "Synthetic source question",
        "person_slots": ["Synthetic Person"],
        "record_families": ["synthetic"],
        "name_variants": [],
        "laws": ["Synthetic test law"],
    }

    # Record the execution event first. The artifact is then written with
    # that event ID, matching the executor's publication sequence.
    execution_event = record_event(
        agent="SEARCH_EXECUTOR",
        action="SEARCH_TARGET_EXECUTED",
        target=source_target["target_id"],
        evidence=str(artifact_path),
        result="FOUND",
        status="EXECUTED",
        event_file=event_file,
    )
    execution_event_id = execution_event["event_id"]

    artifact = {
        "target_id": source_target["target_id"],
        "query": "synthetic test query",
        "result_status": "FOUND",
        "execution_status": "EXECUTED",
        "event_id": execution_event_id,
        "results": records,
        "source_results": {
            "internet_archive": {
                "results": records,
                "error": None,
            },
            "library_of_congress": {
                "results": [],
                "error": None,
            },
        },
    }

    artifact_path.write_text(
        json.dumps(artifact, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    artifact_sha256 = hashlib.sha256(artifact_path.read_bytes()).hexdigest()

    source_reference = {
        "source_kind": "EXECUTOR_RESULT_ARTIFACT",
        "artifact_path": str(artifact_path),
        "artifact_sha256": artifact_sha256,
        "execution_event_id": execution_event_id,
    }

    routed = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=source_reference,
    )

    assert len(routed["generated"]) == 100
    assert len(routed["deferred"]) == 1
    assert len(routed["routing_receipts"]) == 100

    deferred = routed["deferred"][0]

    assert deferred["result"]["record_id"] == "RECORD-100"
    assert "description" not in deferred["result"]

    reference = deferred["source_reference"]

    assert reference == {
        **source_reference,
        "source_name": "internet_archive",
        "result_index": 100,
    }

    assert deferred["preservation_status"] == "DEFERRED"
    assert deferred["preservation_origin_event"] == execution_event_id

    # Every generated child has an independent receipt, even though target
    # creation and routing are separate events.
    assert all(
        receipt["action"] == "SEARCH_RESULT_ROUTED"
        and receipt["parent_event"] == execution_event_id
        and receipt["status"] == "READY_SHADOW"
        for receipt in routed["routing_receipts"]
    )


def _make_small_router_case(tmp_path, *, result_status, source_results):
    target_file = tmp_path / "targets.yml"
    event_file = tmp_path / "events.jsonl"
    artifact_path = tmp_path / "small-synthetic.json"
    target_file.write_text("targets: []\n", encoding="utf-8")

    source_target = {
        "target_id": "ST-SMALL-SYNTHETIC",
        "question": "Small synthetic source question",
        "person_slots": ["Synthetic Person"],
        "record_families": ["synthetic"],
        "name_variants": [],
        "laws": ["Synthetic test law"],
    }

    event = record_event(
        agent="SEARCH_EXECUTOR",
        action="SEARCH_TARGET_EXECUTED",
        target=source_target["target_id"],
        evidence=str(artifact_path),
        result=result_status,
        status="EXECUTED",
        event_file=event_file,
    )

    artifact = {
        "target_id": source_target["target_id"],
        "query": "small synthetic query",
        "result_status": result_status,
        "execution_status": "EXECUTED",
        "event_id": event["event_id"],
        "source_results": source_results,
        "results": [],
    }
    artifact_path.write_text(
        json.dumps(artifact, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )

    reference = {
        "source_kind": "EXECUTOR_RESULT_ARTIFACT",
        "artifact_path": str(artifact_path),
        "artifact_sha256": hashlib.sha256(
            artifact_path.read_bytes()
        ).hexdigest(),
        "execution_event_id": event["event_id"],
    }

    return target_file, event_file, artifact_path, source_target, artifact, reference


def test_partial_execution_routes_successful_source_and_skips_failed_source(tmp_path):
    hit = {
        "record_id": "REC-IA-1",
        "title": "Successful archive result",
        "url": "https://example.invalid/ia-1",
    }

    case = _make_small_router_case(
        tmp_path,
        result_status="PARTIAL",
        source_results={
            "internet_archive": {
                "results": [hit],
                "error": None,
            },
            "library_of_congress": {
                "results": [],
                "error": "LOC temporarily unavailable",
            },
        },
    )
    target_file, event_file, _, source_target, artifact, reference = case

    routed = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )

    assert len(routed["generated"]) == 1
    assert len(routed["routing_receipts"]) == 1

    routed_reference = routed["generated_provenance"][0]["source_reference"]
    assert routed_reference["source_name"] == "internet_archive"
    assert routed_reference["result_index"] == 0
    assert routed_reference["execution_event_id"] == reference["execution_event_id"]


def test_router_rejects_artifact_changed_after_hash_was_recorded(tmp_path):
    hit = {
        "record_id": "REC-IA-TAMPER",
        "title": "Synthetic result",
        "url": "https://example.invalid/tamper",
    }

    case = _make_small_router_case(
        tmp_path,
        result_status="FOUND",
        source_results={
            "internet_archive": {
                "results": [hit],
                "error": None,
            },
        },
    )
    target_file, event_file, artifact_path, source_target, artifact, reference = case

    # Alter the artifact after calculating the recorded digest.
    artifact["query"] = "changed after digest"
    artifact_path.write_text(
        json.dumps(artifact, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )

    import pytest

    with pytest.raises(ValueError, match="ROUTING_ARTIFACT_HASH_MISMATCH"):
        route_search_result(
            result=artifact,
            source_target=source_target,
            target_file=target_file,
            event_file=event_file,
            source_reference=reference,
        )

    assert "targets: []" in target_file.read_text(encoding="utf-8")


def test_duplicate_discoveries_keep_separate_receipts_without_duplicate_targets(
    tmp_path,
):
    duplicate_from_ia = {
        "record_id": "REC-DUPLICATE",
        "title": "Same synthetic source",
        "url": "https://example.invalid/shared-record",
    }
    duplicate_from_loc = {
        "record_id": "REC-DUPLICATE",
        "title": "Same synthetic source",
        "url": "https://example.invalid/shared-record",
    }

    case = _make_small_router_case(
        tmp_path,
        result_status="FOUND",
        source_results={
            "internet_archive": {
                "results": [duplicate_from_ia],
                "error": None,
            },
            "library_of_congress": {
                "results": [duplicate_from_loc],
                "error": None,
            },
        },
    )
    target_file, event_file, _, source_target, artifact, reference = case

    routed = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )

    assert len(routed["generated"]) == 2
    assert len(routed["generated_provenance"]) == 2
    assert len(routed["routing_receipts"]) == 2

    target_ids = {
        item["target_id"] for item in routed["generated_provenance"]
    }
    assert len(target_ids) == 1

    provenance = routed["generated_provenance"]
    assert [
        (
            item["source_reference"]["source_name"],
            item["source_reference"]["result_index"],
        )
        for item in provenance
    ] == [
        ("internet_archive", 0),
        ("library_of_congress", 0),
    ]

    import yaml

    stored = yaml.safe_load(target_file.read_text(encoding="utf-8"))
    assert len(stored["targets"]) == 1

    stored_target = stored["targets"][0]
    assert stored_target["target_id"] == next(iter(target_ids))
    assert stored_target["origin_event"] == reference["execution_event_id"]
    assert stored_target["status"] == "READY_SHADOW"

    assert [
        (
            receipt["target"],
            receipt["search_scope"]["source_name"],
            receipt["search_scope"]["result_index"],
        )
        for receipt in routed["routing_receipts"]
    ] == [
        (stored_target["target_id"], "internet_archive", 0),
        (stored_target["target_id"], "library_of_congress", 0),
    ]


def test_router_rejects_missing_or_invalid_source_kind_before_writing(tmp_path):
    import pytest

    for case_name, source_kind in (
        ("missing", None),
        ("invalid", "UNVERIFIED_WEB_RESULT"),
    ):
        case_dir = tmp_path / case_name
        case_dir.mkdir()

        hit = {
            "record_id": f"REC-{case_name.upper()}",
            "title": "Synthetic source",
            "url": f"https://example.invalid/{case_name}",
        }

        case = _make_small_router_case(
            case_dir,
            result_status="FOUND",
            source_results={
                "internet_archive": {
                    "results": [hit],
                    "error": None,
                },
            },
        )
        target_file, event_file, _, source_target, artifact, reference = case

        if source_kind is None:
            reference.pop("source_kind")
        else:
            reference["source_kind"] = source_kind

        original_targets = target_file.read_bytes()
        original_events = event_file.read_bytes()

        with pytest.raises(ValueError, match="ROUTING_SOURCE_KIND_INVALID"):
            route_search_result(
                result=artifact,
                source_target=source_target,
                target_file=target_file,
                event_file=event_file,
                source_reference=reference,
            )

        assert target_file.read_bytes() == original_targets
        assert event_file.read_bytes() == original_events


def test_repeated_routing_reuses_existing_receipt(tmp_path):
    hit = {
        "record_id": "REC-REPEAT",
        "title": "Repeated synthetic source",
        "url": "https://example.invalid/repeated",
    }

    case = _make_small_router_case(
        tmp_path,
        result_status="FOUND",
        source_results={
            "internet_archive": {
                "results": [hit],
                "error": None,
            },
        },
    )
    target_file, event_file, _, source_target, artifact, reference = case

    first = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )
    second = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )

    import yaml

    stored = yaml.safe_load(target_file.read_text(encoding="utf-8"))
    assert len(stored["targets"]) == 1

    assert len(first["routing_receipts"]) == 1
    assert len(second["routing_receipts"]) == 1

    first_receipt = first["routing_receipts"][0]
    second_receipt = second["routing_receipts"][0]

    assert first_receipt["event_id"] == second_receipt["event_id"]
    assert first_receipt["action"] == "SEARCH_RESULT_ROUTED"
    assert second_receipt["action"] == "SEARCH_RESULT_ROUTED"
    assert first_receipt["parent_event"] == reference["execution_event_id"]
    assert second_receipt["parent_event"] == reference["execution_event_id"]
    assert (
        first_receipt["search_scope"]["occurrence_key"]
        == second_receipt["search_scope"]["occurrence_key"]
    )

    events = [
        json.loads(line)
        for line in event_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    routing_events = [
        event for event in events
        if event.get("action") == "SEARCH_RESULT_ROUTED"
    ]
    target_events = [
        event for event in events
        if event.get("action") == "NEW_SEARCH_TARGET"
    ]

    assert len(routing_events) == 1
    assert len(target_events) == 1


def test_existing_receipt_with_matching_key_but_wrong_target_is_rejected(tmp_path):
    hit = {
        "record_id": "REC-TAMPERED-RECEIPT",
        "title": "Tampered receipt test",
        "url": "https://example.invalid/tampered-receipt",
    }
    case = _make_small_router_case(
        tmp_path,
        result_status="FOUND",
        source_results={
            "internet_archive": {
                "results": [hit],
                "error": None,
            },
        },
    )
    target_file, event_file, _, source_target, artifact, reference = case

    first = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )
    assert len(first["routing_receipts"]) == 1

    events = [
        json.loads(line)
        for line in event_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    receipt = next(
        event for event in events
        if event.get("action") == "SEARCH_RESULT_ROUTED"
    )
    expected_key = receipt["search_scope"]["occurrence_key"]
    receipt["target"] = "ST-UNRELATED-TARGET"
    assert receipt["search_scope"]["occurrence_key"] == expected_key

    event_file.write_text(
        "".join(
            json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n"
            for event in events
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="ROUTING_RECEIPT_PROVENANCE_MISMATCH",
    ):
        route_search_result(
            result=artifact,
            source_target=source_target,
            target_file=target_file,
            event_file=event_file,
            source_reference=reference,
        )


def test_new_execution_creates_new_receipt_for_same_result(tmp_path):
    hit = {
        "record_id": "REC-NEW-EXECUTION",
        "title": "Same source found again",
        "url": "https://example.invalid/new-execution",
    }

    case = _make_small_router_case(
        tmp_path,
        result_status="FOUND",
        source_results={
            "internet_archive": {
                "results": [hit],
                "error": None,
            },
        },
    )
    target_file, event_file, artifact_path, source_target, artifact, reference = case

    first = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )

    # Preserve the first artifact. A new execution receives its own
    # artifact path, event ID, and checksum.
    second_artifact_path = artifact_path.with_name(
        "small-synthetic-second-execution.json"
    )

    second_execution = record_event(
        agent="SEARCH_EXECUTOR",
        action="SEARCH_TARGET_EXECUTED",
        target=source_target["target_id"],
        evidence=str(second_artifact_path),
        result=artifact["result_status"],
        status=artifact["execution_status"],
        event_file=event_file,
    )

    second_artifact = dict(artifact)
    second_artifact["event_id"] = second_execution["event_id"]

    second_artifact_path.write_text(
        json.dumps(second_artifact, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )

    second_reference = {
        **reference,
        "artifact_path": str(second_artifact_path),
        "artifact_sha256": hashlib.sha256(
            second_artifact_path.read_bytes()
        ).hexdigest(),
        "execution_event_id": second_execution["event_id"],
    }

    second = route_search_result(
        result=second_artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=second_reference,
    )

    assert len(first["routing_receipts"]) == 1
    assert len(second["routing_receipts"]) == 1

    first_receipt = first["routing_receipts"][0]
    second_receipt = second["routing_receipts"][0]

    assert first_receipt["event_id"] != second_receipt["event_id"]
    assert (
        first_receipt["search_scope"]["occurrence_key"]
        != second_receipt["search_scope"]["occurrence_key"]
    )
    assert first_receipt["parent_event"] == reference["execution_event_id"]
    assert second_receipt["parent_event"] == second_execution["event_id"]

    events = [
        json.loads(line)
        for line in event_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    routing_events = [
        event for event in events
        if event.get("action") == "SEARCH_RESULT_ROUTED"
    ]
    assert len(routing_events) == 2


def _enroll_router_source_in_temporary_quest(
    tmp_path, monkeypatch, source_target,
    quest_id="QUEST-ROUTER-PROPAGATION",
):
    monkeypatch.setattr(quest_events, "ROOT", tmp_path)

    ledger = (
        tmp_path
        / "research_queue"
        / "quests"
        / quest_id
        / "events.jsonl"
    )
    ledger.parent.mkdir(parents=True)

    root_event = {
        "event_id": "QEV-000001",
        "quest_id": quest_id,
        "event_type": "QUEST_OPENED",
        "lineage_role": "ROOT_EVENT",
        "parent_event_id": None,
        "recorded_on": "2026-12-08",
        "actor": "test",
        "description": "Temporary router propagation Quest.",
    }
    ledger.write_text(json.dumps(root_event) + "\n", encoding="utf-8")

    fields = {
        "quest_id": quest_id,
        "event_type": "TARGET_ENROLLED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": "QEV-000001",
        "recorded_on": "2026-12-08",
        "actor": "test_steward",
        "description": "Enroll synthetic router source.",
        "details": {
            "membership_kind": "DIRECT",
            "target_id": source_target["target_id"],
            "target_creation_event_id": "EVT-SYNTHETIC-SOURCE-CREATION",
            "reason": "Explicit test setup.",
            "authorization_basis": "Temporary Quest fixture.",
        },
    }
    enrollment_id = append_target_enrollment(fields, quest_id, ledger)
    return quest_id, ledger, enrollment_id


def test_router_inherits_source_quest_membership_for_new_child(
    tmp_path, monkeypatch
):
    source_results = {
        "internet_archive": {
            "results": [
                {
                    "record_id": "REC-QUEST-CHILD-1",
                    "title": "Synthetic child discovery",
                    "url": "https://example.invalid/quest-child-1",
                }
            ],
            "error": None,
        }
    }
    (
        target_file,
        event_file,
        _artifact_path,
        source_target,
        artifact,
        reference,
    ) = _make_small_router_case(
        tmp_path,
        result_status="FOUND",
        source_results=source_results,
    )

    quest_id, ledger, source_enrollment_id = (
        _enroll_router_source_in_temporary_quest(
            tmp_path, monkeypatch, source_target
        )
    )

    routed = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )

    assert len(routed["generated"]) == 1
    assert len(routed["routing_receipts"]) == 1
    assert routed["quest_propagation_errors"] == []

    history = quest_events.load_history(ledger, quest_id)
    inherited = [
        event
        for event in history
        if event["event_type"] == "TARGET_ENROLLED"
        and event.get("details", {}).get("membership_kind") == "INHERITED"
    ]

    assert len(inherited) == 1
    event = inherited[0]
    details = event["details"]

    assert details["target_id"] == routed["generated"][0]["target_id"]
    assert details["parent_target_id"] == source_target["target_id"]
    assert details["parent_enrollment_event_id"] == source_enrollment_id
    assert details["routing_receipt_event_id"] == routed["routing_receipts"][0]["event_id"]
    assert event["parent_event_id"] == source_enrollment_id

    assert len(routed["quest_propagation_events"]) == 1
    assert routed["quest_propagation_events"][0]["event_id"] == event["event_id"]


def test_router_records_sibling_lineage_for_duplicate_child_discoveries(
    tmp_path, monkeypatch
):
    duplicate_from_ia = {
        "record_id": "REC-SIBLING-DUPLICATE",
        "title": "Same synthetic source",
        "url": "https://example.invalid/sibling-shared-record",
    }
    duplicate_from_loc = {
        "record_id": "REC-SIBLING-DUPLICATE",
        "title": "Same synthetic source",
        "url": "https://example.invalid/sibling-shared-record",
    }

    (
        target_file,
        event_file,
        _artifact_path,
        source_target,
        artifact,
        reference,
    ) = _make_small_router_case(
        tmp_path,
        result_status="FOUND",
        source_results={
            "internet_archive": {
                "results": [duplicate_from_ia],
                "error": None,
            },
            "library_of_congress": {
                "results": [duplicate_from_loc],
                "error": None,
            },
        },
    )

    quest_id, ledger, source_enrollment_id = (
        _enroll_router_source_in_temporary_quest(
            tmp_path, monkeypatch, source_target
        )
    )

    routed = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )

    assert len(routed["generated"]) == 2
    assert len(routed["routing_receipts"]) == 2
    assert len({
        item["target_id"] for item in routed["generated_provenance"]
    }) == 1
    assert len({
        receipt["event_id"] for receipt in routed["routing_receipts"]
    }) == 2
    assert routed["quest_propagation_errors"] == []

    history = quest_events.load_history(ledger, quest_id)
    child_id = routed["generated_provenance"][0]["target_id"]

    child_enrollments = [
        event for event in history
        if event["event_type"] == "TARGET_ENROLLED"
        and event.get("details", {}).get("target_id") == child_id
    ]
    lineage_events = [
        event for event in history
        if event["event_type"] == "TARGET_LINEAGE_RECORDED"
        and event.get("details", {}).get("target_id") == child_id
    ]

    assert len(child_enrollments) == 1
    assert len(lineage_events) == 1

    enrollment = child_enrollments[0]
    lineage = lineage_events[0]
    enrollment_details = enrollment["details"]
    lineage_details = lineage["details"]

    assert enrollment_details["membership_kind"] == "INHERITED"
    assert enrollment_details["parent_target_id"] == source_target["target_id"]
    assert enrollment_details["parent_enrollment_event_id"] == source_enrollment_id

    assert lineage["parent_event_id"] == enrollment["event_id"]
    assert lineage_details["target_enrollment_event_id"] == enrollment["event_id"]
    assert lineage_details["parent_target_id"] == source_target["target_id"]
    assert lineage_details["parent_enrollment_event_id"] == source_enrollment_id

    assert {
        enrollment_details["routing_receipt_event_id"],
        lineage_details["routing_receipt_event_id"],
    } == {
        receipt["event_id"] for receipt in routed["routing_receipts"]
    }

    assert len(routed["quest_propagation_events"]) == 2


def test_router_retry_reuses_quest_enrollment_and_routing_receipt(
    tmp_path, monkeypatch
):
    hit = {
        "record_id": "REC-QUEST-RETRY",
        "title": "Synthetic retry discovery",
        "url": "https://example.invalid/quest-retry",
    }

    (
        target_file,
        event_file,
        _artifact_path,
        source_target,
        artifact,
        reference,
    ) = _make_small_router_case(
        tmp_path,
        result_status="FOUND",
        source_results={
            "internet_archive": {
                "results": [hit],
                "error": None,
            },
        },
    )

    quest_id, ledger, source_enrollment_id = (
        _enroll_router_source_in_temporary_quest(
            tmp_path, monkeypatch, source_target
        )
    )

    first = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )
    second = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )

    assert first["quest_propagation_errors"] == []
    assert second["quest_propagation_errors"] == []
    assert len(first["routing_receipts"]) == 1
    assert len(second["routing_receipts"]) == 1
    assert (
        first["routing_receipts"][0]["event_id"]
        == second["routing_receipts"][0]["event_id"]
    )

    assert len(first["quest_propagation_events"]) == 1
    assert len(second["quest_propagation_events"]) == 1
    assert (
        first["quest_propagation_events"][0]["event_id"]
        == second["quest_propagation_events"][0]["event_id"]
    )
    assert (
        first["quest_propagation_events"][0]["event_type"]
        == "TARGET_ENROLLED"
    )
    assert (
        second["quest_propagation_events"][0]["event_type"]
        == "TARGET_ENROLLED"
    )

    history = quest_events.load_history(ledger, quest_id)
    child_id = first["generated"][0]["target_id"]

    child_enrollments = [
        event for event in history
        if event["event_type"] == "TARGET_ENROLLED"
        and event.get("details", {}).get("target_id") == child_id
    ]
    child_lineage = [
        event for event in history
        if event["event_type"] == "TARGET_LINEAGE_RECORDED"
        and event.get("details", {}).get("target_id") == child_id
    ]

    assert len(child_enrollments) == 1
    assert child_lineage == []
    assert (
        child_enrollments[0]["details"]["parent_enrollment_event_id"]
        == source_enrollment_id
    )

def test_router_propagates_membership_to_independent_quests(
    tmp_path, monkeypatch
):
    hit = {
        "record_id": "REC-MULTI-QUEST",
        "title": "Synthetic discovery shared by two Quests",
        "url": "https://example.invalid/multi-quest",
    }

    (
        target_file,
        event_file,
        _artifact_path,
        source_target,
        artifact,
        reference,
    ) = _make_small_router_case(
        tmp_path,
        result_status="FOUND",
        source_results={
            "internet_archive": {
                "results": [hit],
                "error": None,
            },
        },
    )

    first_quest = _enroll_router_source_in_temporary_quest(
        tmp_path,
        monkeypatch,
        source_target,
        quest_id="QUEST-ROUTER-PROPAGATION-ONE",
    )
    second_quest = _enroll_router_source_in_temporary_quest(
        tmp_path,
        monkeypatch,
        source_target,
        quest_id="QUEST-ROUTER-PROPAGATION-TWO",
    )

    routed = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )

    assert routed["quest_propagation_errors"] == []
    assert len(routed["generated"]) == 1
    assert len(routed["routing_receipts"]) == 1
    assert len(routed["quest_propagation_events"]) == 2

    child_id = routed["generated"][0]["target_id"]
    receipt_id = routed["routing_receipts"][0]["event_id"]

    expected = {
        first_quest[0]: (first_quest[1], first_quest[2]),
        second_quest[0]: (second_quest[1], second_quest[2]),
    }

    assert {
        event["quest_id"]
        for event in routed["quest_propagation_events"]
    } == set(expected)

    for quest_id, (ledger, source_enrollment_id) in expected.items():
        history = quest_events.load_history(ledger, quest_id)
        child_enrollments = [
            event for event in history
            if event["event_type"] == "TARGET_ENROLLED"
            and event.get("details", {}).get("target_id") == child_id
        ]
        child_lineage = [
            event for event in history
            if event["event_type"] == "TARGET_LINEAGE_RECORDED"
            and event.get("details", {}).get("target_id") == child_id
        ]

        assert len(child_enrollments) == 1
        assert child_lineage == []

        details = child_enrollments[0]["details"]
        assert details["membership_kind"] == "INHERITED"
        assert details["parent_target_id"] == source_target["target_id"]
        assert details["parent_enrollment_event_id"] == source_enrollment_id
        assert details["routing_receipt_event_id"] == receipt_id
        assert child_enrollments[0]["parent_event_id"] == source_enrollment_id

    propagated_event_keys = {
        (event["quest_id"], event["event_id"])
        for event in routed["quest_propagation_events"]
    }
    assert len(propagated_event_keys) == 2

def test_router_keeps_unenrolled_source_out_of_quest_scope(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(quest_events, "ROOT", tmp_path)

    (
        target_file,
        event_file,
        _artifact_path,
        source_target,
        artifact,
        reference,
    ) = _make_small_router_case(
        tmp_path,
        result_status="FOUND",
        source_results={
            "internet_archive": {
                "results": [
                    {
                        "record_id": "REC-UNENROLLED-SOURCE",
                        "title": "Unenrolled source discovery",
                        "url": "https://example.invalid/unenrolled",
                    }
                ],
                "error": None,
            },
        },
    )

    routed = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )

    assert len(routed["generated"]) == 1
    assert len(routed["routing_receipts"]) == 1
    assert routed["quest_propagation_events"] == []
    assert routed["quest_propagation_errors"] == []
    assert not (
        tmp_path / "research_queue" / "quests"
    ).exists()


def test_router_blocks_propagation_when_quest_ledger_is_malformed(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(quest_events, "ROOT", tmp_path)

    (
        target_file,
        event_file,
        _artifact_path,
        source_target,
        artifact,
        reference,
    ) = _make_small_router_case(
        tmp_path,
        result_status="FOUND",
        source_results={
            "internet_archive": {
                "results": [
                    {
                        "record_id": "REC-MALFORMED-QUEST",
                        "title": "Discovery with malformed Quest ledger",
                        "url": "https://example.invalid/malformed-quest",
                    }
                ],
                "error": None,
            },
        },
    )

    malformed_ledger = (
        tmp_path
        / "research_queue"
        / "quests"
        / "QUEST-ROUTER-MALFORMED"
        / "events.jsonl"
    )
    malformed_ledger.parent.mkdir(parents=True)
    malformed_ledger.write_text("{not valid JSON\n", encoding="utf-8")

    routed = route_search_result(
        result=artifact,
        source_target=source_target,
        target_file=target_file,
        event_file=event_file,
        source_reference=reference,
    )

    assert len(routed["generated"]) == 1
    assert len(routed["routing_receipts"]) == 1
    assert routed["quest_propagation_events"] == []
    assert len(routed["quest_propagation_errors"]) == 1

    error = routed["quest_propagation_errors"][0]
    assert error["stage"] == "SOURCE_MEMBERSHIP_LOOKUP"
    assert error["source_target_id"] == source_target["target_id"]
    assert error["error"]

    # The malformed ledger remains untouched; no membership was appended.
    assert malformed_ledger.read_text(encoding="utf-8") == (
        "{not valid JSON\n"
    )
