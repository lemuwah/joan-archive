import json
import pytest
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.research_control.audit_quest_integrity import (
    audit_quest_integrity,
)

QUEST_ID = "QUEST-JOANE-GREENE-LIFE-001"


def root_event():
    return {
        "event_id": "QEV-000001",
        "quest_id": QUEST_ID,
        "event_type": "QUEST_OPENED",
        "lineage_role": "ROOT_EVENT",
        "parent_event_id": None,
        "recorded_on": "2026-12-06",
        "actor": "test",
        "description": "Synthetic Quest root.",
    }


def enrollment_event(event_id="QEV-000002", target_id="ST-DIRECT-001"):
    return {
        "event_id": event_id,
        "quest_id": QUEST_ID,
        "event_type": "TARGET_ENROLLED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": "QEV-000001",
        "recorded_on": "2026-12-06",
        "actor": "human_test",
        "description": "Synthetic direct target enrollment.",
        "details": {
            "membership_kind": "DIRECT",
            "target_id": target_id,
            "target_creation_event_id": "EVT-aaaaaaaaaaaa",
            "reason": "Synthetic test enrollment.",
            "authorization_basis": "Explicit human review for test only.",
        },
    }


def target_record(target_id="ST-DIRECT-001"):
    return {
        "target_id": target_id,
        "question": "Synthetic target question.",
        "reason": "Synthetic target reason.",
        "origin_event": "",
        "target_type": "DOCUMENT",
        "person_slots": [],
        "jurisdictions": [],
        "record_families": [],
        "date_range": {},
        "name_variants": [],
        "laws": [],
        "disproof_record": "",
        "source_identifier": "",
        "status": "READY_SHADOW",
    }


def write_jsonl(path, records):
    path.write_text(
        "".join(json.dumps(record, sort_keys=True) + "\n" for record in records),
        encoding="utf-8",
    )


def write_targets(path, records):
    path.write_text(
        yaml.safe_dump({"targets": records}, sort_keys=False),
        encoding="utf-8",
    )


def make_case(tmp_path, *, quest_events=None, targets=None, spine_events=None):
    quest_ledger = tmp_path / "quest-events.jsonl"
    target_file = tmp_path / "targets.yml"
    event_file = tmp_path / "research-events.jsonl"

    write_jsonl(
        quest_ledger,
        quest_events if quest_events is not None else [root_event()],
    )
    write_targets(
        target_file,
        targets if targets is not None else [target_record()],
    )
    write_jsonl(event_file, spine_events or [])

    return quest_ledger, target_file, event_file


def audit(paths):
    quest_ledger, target_file, event_file = paths
    return audit_quest_integrity(
        quest_id=QUEST_ID,
        quest_ledger=quest_ledger,
        target_file=target_file,
        event_file=event_file,
        workspace_root=quest_ledger.parent,
    )


def finding_codes(result):
    return {finding["code"] for finding in result["findings"]}


def test_empty_quest_has_no_enrolled_targets_and_does_not_enroll_existing_targets(
    tmp_path,
):
    paths = make_case(tmp_path)
    before = [path.read_bytes() for path in paths]

    result = audit(paths)

    assert result["status"] == "VALID"
    assert result["enrolled_targets"] == 0
    assert result["unenrolled_targets"] == 1
    assert not finding_codes(result).intersection({
        "TARGET_CREATION_EVENT_MISSING",
        "DUPLICATE_TARGET_ENROLLMENT",
    })
    assert [path.read_bytes() for path in paths] == before


def test_valid_direct_enrollment_is_recognized(tmp_path):
    target = target_record()
    creation_event = {
        "event_id": "EVT-aaaaaaaaaaaa",
        "event_class": "RESEARCH",
        "agent": "SEARCH_TARGET_GENERATOR",
        "action": "NEW_SEARCH_TARGET",
        "target": target["target_id"],
        "status": "READY_SHADOW",
        "parent_event": "",
    }
    paths = make_case(
        tmp_path,
        quest_events=[root_event(), enrollment_event()],
        targets=[target],
        spine_events=[creation_event],
    )

    result = audit(paths)

    assert result["status"] == "VALID"
    assert result["enrolled_targets"] == 1
    assert result["unenrolled_targets"] == 0
    assert "TARGET_CREATION_EVENT_MISSING" not in finding_codes(result)


def test_direct_enrollment_accepts_shared_upstream_origin(tmp_path):
    target = target_record()
    target["origin_event"] = "EVT-sharedorigin"

    creation_event = {
        "event_id": "EVT-individualcreate",
        "event_class": "RESEARCH",
        "agent": "SEARCH_TARGET_GENERATOR",
        "action": "NEW_SEARCH_TARGET",
        "target": target["target_id"],
        "status": "READY_SHADOW",
        "parent_event": "EVT-sharedorigin",
    }

    enrollment = enrollment_event()
    enrollment["details"]["target_creation_event_id"] = (
        "EVT-individualcreate"
    )

    paths = make_case(
        tmp_path,
        quest_events=[root_event(), enrollment],
        targets=[target],
        spine_events=[creation_event],
    )

    result = audit(paths)

    assert result["status"] == "VALID"
    assert "TARGET_ORIGIN_EVENT_MISMATCH" not in finding_codes(result)


def test_direct_enrollment_rejects_mismatched_upstream_origin(tmp_path):
    target = target_record()
    target["origin_event"] = "EVT-expectedorigin"

    creation_event = {
        "event_id": "EVT-individualcreate",
        "event_class": "RESEARCH",
        "agent": "SEARCH_TARGET_GENERATOR",
        "action": "NEW_SEARCH_TARGET",
        "target": target["target_id"],
        "status": "READY_SHADOW",
        "parent_event": "EVT-wrongorigin",
    }

    enrollment = enrollment_event()
    enrollment["details"]["target_creation_event_id"] = (
        "EVT-individualcreate"
    )

    paths = make_case(
        tmp_path,
        quest_events=[root_event(), enrollment],
        targets=[target],
        spine_events=[creation_event],
    )

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "TARGET_ORIGIN_EVENT_MISMATCH" in finding_codes(result)


def test_direct_enrollment_without_matching_creation_event_is_error(tmp_path):
    paths = make_case(
        tmp_path,
        quest_events=[root_event(), enrollment_event()],
        targets=[target_record()],
        spine_events=[],
    )

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "TARGET_CREATION_EVENT_MISSING" in finding_codes(result)


def test_duplicate_enrollment_of_same_target_is_error(tmp_path):
    first = enrollment_event("QEV-000002")
    second = enrollment_event("QEV-000003")
    second["description"] = "Second enrollment attempt."

    creation_event = {
        "event_id": "EVT-aaaaaaaaaaaa",
        "event_class": "RESEARCH",
        "agent": "SEARCH_TARGET_GENERATOR",
        "action": "NEW_SEARCH_TARGET",
        "target": "ST-DIRECT-001",
        "status": "READY_SHADOW",
        "parent_event": "",
    }
    paths = make_case(
        tmp_path,
        quest_events=[root_event(), first, second],
        targets=[target_record()],
        spine_events=[creation_event],
    )

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "DUPLICATE_TARGET_ENROLLMENT" in finding_codes(result)


def test_unknown_enrolled_target_is_error(tmp_path):
    paths = make_case(
        tmp_path,
        quest_events=[root_event(), enrollment_event()],
        targets=[],
        spine_events=[],
    )

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "ENROLLED_TARGET_NOT_FOUND" in finding_codes(result)


def test_audit_never_modifies_any_input_ledger_or_registry(tmp_path):
    creation_event = {
        "event_id": "EVT-aaaaaaaaaaaa",
        "event_class": "RESEARCH",
        "agent": "SEARCH_TARGET_GENERATOR",
        "action": "NEW_SEARCH_TARGET",
        "target": "ST-DIRECT-001",
        "status": "READY_SHADOW",
        "parent_event": "",
    }
    paths = make_case(
        tmp_path,
        quest_events=[root_event(), enrollment_event()],
        targets=[target_record()],
        spine_events=[creation_event],
    )
    before = [path.read_bytes() for path in paths]

    audit(paths)

    assert [path.read_bytes() for path in paths] == before


def make_inherited_case(tmp_path):
    import hashlib

    parent_id = "ST-PARENT-001"
    child_id = "ST-CHILD-001"
    parent_creation_id = "EVT-parentcreate"
    execution_id = "EVT-execution"
    child_creation_id = "EVT-childcreate"
    receipt_id = "EVT-routingreceipt"

    parent = target_record(parent_id)
    parent["origin_event"] = ""

    child = target_record(child_id)
    child["origin_event"] = execution_id

    parent_creation = {
        "event_id": parent_creation_id,
        "event_class": "RESEARCH",
        "agent": "SEARCH_TARGET_GENERATOR",
        "action": "NEW_SEARCH_TARGET",
        "target": parent_id,
        "status": "READY_SHADOW",
        "parent_event": "",
    }

    record = {
        "record_id": "REC-SYNTHETIC-001",
        "title": "Synthetic archive result",
        "url": "https://example.invalid/synthetic-001",
    }

    artifact_path = tmp_path / "synthetic-execution.json"
    artifact = {
        "target_id": parent_id,
        "query": "synthetic query",
        "result_status": "FOUND",
        "execution_status": "EXECUTED",
        "event_id": execution_id,
        "results": [record],
        "source_results": {
            "internet_archive": {
                "results": [record],
                "error": None,
            }
        },
    }
    artifact_path.write_text(
        json.dumps(artifact, sort_keys=True),
        encoding="utf-8",
    )
    digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()

    execution_event = {
        "event_id": execution_id,
        "event_class": "RESEARCH",
        "agent": "SEARCH_EXECUTOR",
        "action": "SEARCH_TARGET_EXECUTED",
        "target": parent_id,
        "evidence": str(artifact_path),
        "result": "FOUND",
        "status": "EXECUTED",
        "parent_event": "",
    }

    child_creation = {
        "event_id": child_creation_id,
        "event_class": "RESEARCH",
        "agent": "SEARCH_TARGET_GENERATOR",
        "action": "NEW_SEARCH_TARGET",
        "target": child_id,
        "status": "READY_SHADOW",
        "parent_event": execution_id,
    }

    receipt = {
        "event_id": receipt_id,
        "event_class": "RESEARCH",
        "agent": "SEARCH_RESULT_ROUTER",
        "action": "SEARCH_RESULT_ROUTED",
        "target": child_id,
        "status": "READY_SHADOW",
        "parent_event": execution_id,
        "search_scope": {
            "artifact_path": str(artifact_path),
            "artifact_sha256": digest,
            "source_name": "internet_archive",
            "result_index": 0,
            "source_target_id": parent_id,
            "execution_event_id": execution_id,
        },
    }

    parent_enrollment = enrollment_event(
        event_id="QEV-000002",
        target_id=parent_id,
    )
    parent_enrollment["details"]["target_creation_event_id"] = (
        parent_creation_id
    )

    child_enrollment = {
        "event_id": "QEV-000003",
        "quest_id": QUEST_ID,
        "event_type": "TARGET_ENROLLED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": "QEV-000002",
        "recorded_on": "2026-12-06",
        "actor": "human_test",
        "description": "Synthetic inherited child enrollment.",
        "details": {
            "membership_kind": "INHERITED",
            "target_id": child_id,
            "reason": "Synthetic result followed from an enrolled parent.",
            "authorization_basis": "Synthetic test lineage.",
            "parent_target_id": parent_id,
            "parent_enrollment_event_id": "QEV-000002",
            "execution_event_id": execution_id,
            "result_artifact_path": str(artifact_path),
            "result_artifact_sha256": digest,
            "routing_receipt_event_id": receipt_id,
            "source_name": "internet_archive",
            "result_index": 0,
            "target_creation_event_id": child_creation_id,
        },
    }

    paths = make_case(
        tmp_path,
        quest_events=[
            root_event(),
            parent_enrollment,
            child_enrollment,
        ],
        targets=[parent, child],
        spine_events=[
            parent_creation,
            execution_event,
            child_creation,
            receipt,
        ],
    )

    return paths, artifact_path, receipt, child_enrollment


def test_inherited_enrollment_rejects_parent_with_mismatched_upstream_origin(
    tmp_path,
):
    paths, _, _, _ = make_inherited_case(tmp_path)

    target_data = yaml.safe_load(paths[1].read_text(encoding="utf-8"))
    target_data["targets"][0]["origin_event"] = "EVT-expectedorigin"
    write_targets(paths[1], target_data["targets"])

    spine_events = [
        json.loads(line)
        for line in paths[2].read_text(encoding="utf-8").splitlines()
    ]
    spine_events[0]["parent_event"] = "EVT-wrongorigin"
    write_jsonl(paths[2], spine_events)

    result = audit(paths)

    assert result["status"] == "ERROR"

    parent_finding = next(
        finding
        for finding in result["findings"]
        if finding["code"] == "INHERITED_PARENT_ENROLLMENT_INVALID"
    )
    assert "TARGET_ORIGIN_EVENT_MISMATCH" in parent_finding[
        "context"
    ]["underlying_findings"]


@pytest.mark.parametrize(
    "field,bad_value",
    [
        ("parent_target_id", ["not-a-target-id"]),
        ("parent_enrollment_event_id", ["not-an-event-id"]),
        ("execution_event_id", ["not-an-event-id"]),
        ("routing_receipt_event_id", ["not-an-event-id"]),
        ("target_creation_event_id", ["not-an-event-id"]),
        ("result_artifact_path", ["not-a-path"]),
        ("result_artifact_sha256", ["not-a-digest"]),
        ("source_name", ["not-a-source-name"]),
        ("result_index", True),
    ],
)
def test_inherited_malformed_lineage_fields_are_reported_not_raised(
    tmp_path, field, bad_value
):
    paths, _, _, child_enrollment = make_inherited_case(tmp_path)
    child_enrollment["details"][field] = bad_value

    quest_file = paths[0]
    events = [
        json.loads(line)
        for line in quest_file.read_text(encoding="utf-8").splitlines()
    ]
    events[2] = child_enrollment
    write_jsonl(quest_file, events)

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_LINEAGE_FIELDS_INVALID" in finding_codes(result)


def test_inherited_enrollment_parent_must_match_event_history_parent(
    tmp_path,
):
    paths, _, _, _ = make_inherited_case(tmp_path)

    quest_file = paths[0]
    events = [
        json.loads(line)
        for line in quest_file.read_text(encoding="utf-8").splitlines()
    ]

    # The details still declare QEV-000002, but the event now points
    # directly to the Quest root instead.
    events[2]["parent_event_id"] = "QEV-000001"
    write_jsonl(quest_file, events)

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert (
        "INHERITED_PARENT_EVENT_ANCESTRY_MISMATCH"
        in finding_codes(result)
    )


def test_inherited_missing_execution_evidence_is_reported_as_unavailable(
    tmp_path,
):
    paths, _, _, _ = make_inherited_case(tmp_path)
    missing_path = tmp_path / "does-not-exist.json"

    event_file = paths[2]
    spine_events = [
        json.loads(line)
        for line in event_file.read_text(encoding="utf-8").splitlines()
    ]
    for event in spine_events:
        if event.get("event_id") == "EVT-execution":
            event["evidence"] = str(missing_path)
    write_jsonl(event_file, spine_events)

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert (
        "INHERITED_EXECUTION_EVIDENCE_PATH_UNAVAILABLE"
        in finding_codes(result)
    )


def test_inherited_enrollment_accepts_previously_created_child_target(
    tmp_path,
):
    paths, _, _, _ = make_inherited_case(tmp_path)

    # The child was originally created during an earlier discovery.
    original_origin = "EVT-original-origin"

    target_data = yaml.safe_load(paths[1].read_text(encoding="utf-8"))
    child = next(
        target for target in target_data["targets"]
        if target.get("target_id") == "ST-CHILD-001"
    )
    child["origin_event"] = original_origin
    write_targets(paths[1], target_data["targets"])

    spine_events = [
        json.loads(line)
        for line in paths[2].read_text(encoding="utf-8").splitlines()
    ]
    child_creation = next(
        event for event in spine_events
        if event.get("event_id") == "EVT-childcreate"
    )
    child_creation["parent_event"] = original_origin
    write_jsonl(paths[2], spine_events)

    # The current execution/artifact/receipt still independently establishes
    # the later discovery path that enrolled this existing child.
    result = audit(paths)

    assert result["status"] == "VALID"
    assert "INHERITED_CHILD_CREATION_MISMATCH" not in finding_codes(result)
    assert "INHERITED_CHILD_TARGET_MISMATCH" not in finding_codes(result)


def test_valid_inherited_enrollment_requires_exact_receipt_and_artifact(
    tmp_path,
):
    paths, _, _, _ = make_inherited_case(tmp_path)

    result = audit(paths)

    assert result["status"] == "VALID"
    assert result["enrolled_targets"] == 2
    assert result["unenrolled_targets"] == 0
    assert "INHERITED_AUDIT_NOT_IMPLEMENTED" not in finding_codes(result)


def test_inherited_enrollment_rejects_artifact_hash_mismatch(tmp_path):
    paths, artifact_path, _, _ = make_inherited_case(tmp_path)

    artifact_path.write_text(
        artifact_path.read_text(encoding="utf-8") + " ",
        encoding="utf-8",
    )

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_ARTIFACT_HASH_MISMATCH" in finding_codes(result)


def test_inherited_enrollment_rejects_receipt_source_index_mismatch(tmp_path):
    paths, _, receipt, _ = make_inherited_case(tmp_path)
    receipt["search_scope"]["result_index"] = 9

    event_file = paths[2]
    events = [
        json.loads(line)
        for line in event_file.read_text(encoding="utf-8").splitlines()
    ]
    for index, event in enumerate(events):
        if event["event_id"] == receipt["event_id"]:
            events[index] = receipt
    write_jsonl(event_file, events)

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_ROUTING_RECEIPT_MISMATCH" in finding_codes(result)


def test_child_cannot_inherit_from_parent_with_broken_direct_enrollment(
    tmp_path,
):
    paths, _, _, _ = make_inherited_case(tmp_path)

    quest_file = paths[0]
    events = [
        json.loads(line)
        for line in quest_file.read_text(encoding="utf-8").splitlines()
    ]

    # The parent enrollment exists, but its claimed creation event does not.
    events[1]["details"]["target_creation_event_id"] = "EVT-NONEXISTENT"

    write_jsonl(quest_file, events)

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "TARGET_CREATION_EVENT_MISSING" in finding_codes(result)
    assert "INHERITED_PARENT_ENROLLMENT_INVALID" in finding_codes(result)


def test_inherited_result_must_match_flattened_artifact_result(tmp_path):
    paths, artifact_path, _, _ = make_inherited_case(tmp_path)

    artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
    artifact["results"][0] = {
        "record_id": "REC-DIFFERENT",
        "title": "Different flattened result",
        "url": "https://example.invalid/different",
    }

    artifact_path.write_text(
        json.dumps(artifact, sort_keys=True),
        encoding="utf-8",
    )

    import hashlib

    digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()

    quest_file = paths[0]
    events = [
        json.loads(line)
        for line in quest_file.read_text(encoding="utf-8").splitlines()
    ]
    events[2]["details"]["result_artifact_sha256"] = digest

    write_jsonl(quest_file, events)

    event_file = paths[2]
    spine = [
        json.loads(line)
        for line in event_file.read_text(encoding="utf-8").splitlines()
    ]
    for event in spine:
        if event["event_id"] == "EVT-routingreceipt":
            event["search_scope"]["artifact_sha256"] = digest

    write_jsonl(event_file, spine)

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_FLATTENED_RESULT_MISMATCH" in finding_codes(result)


def replace_inherited_artifact_path(paths, artifact_path_value):
    quest_file, _, event_file = paths

    quest_events = [
        json.loads(line)
        for line in quest_file.read_text(encoding="utf-8").splitlines()
    ]
    for event in quest_events:
        if event.get("event_id") == "QEV-000003":
            event["details"]["result_artifact_path"] = artifact_path_value
    write_jsonl(quest_file, quest_events)

    spine_events = [
        json.loads(line)
        for line in event_file.read_text(encoding="utf-8").splitlines()
    ]
    for event in spine_events:
        if event.get("event_id") == "EVT-execution":
            event["evidence"] = artifact_path_value
        if event.get("event_id") == "EVT-routingreceipt":
            event["search_scope"]["artifact_path"] = artifact_path_value
    write_jsonl(event_file, spine_events)


def test_inherited_artifact_rejects_relative_path_escape(tmp_path):
    paths, _, _, _ = make_inherited_case(tmp_path)

    replace_inherited_artifact_path(paths, "../outside-artifact.json")

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_ARTIFACT_PATH_OUTSIDE_ROOT" in finding_codes(result)


def test_inherited_artifact_symlink_loop_is_reported_not_raised(tmp_path):
    paths, artifact_path, _, _ = make_inherited_case(tmp_path)
    loop_path = tmp_path / "artifact-loop"
    try:
        loop_path.symlink_to(loop_path)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Symlink creation is unavailable: {exc}")

    replace_inherited_artifact_path(paths, str(loop_path))

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_ARTIFACT_PATH_UNRESOLVABLE" in finding_codes(result)
    assert artifact_path.exists()


def test_inherited_execution_evidence_symlink_loop_is_reported_not_raised(tmp_path):
    paths, _, _, _ = make_inherited_case(tmp_path)
    loop_path = tmp_path / "evidence-loop"
    try:
        loop_path.symlink_to(loop_path)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Symlink creation is unavailable: {exc}")

    event_file = paths[2]
    spine_events = [
        json.loads(line)
        for line in event_file.read_text(encoding="utf-8").splitlines()
    ]
    for event in spine_events:
        if event.get("event_id") == "EVT-execution":
            event["evidence"] = str(loop_path)
    write_jsonl(event_file, spine_events)

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_EXECUTION_EVIDENCE_PATH_UNRESOLVABLE" in finding_codes(result)


def test_inherited_artifact_rejects_absolute_path_outside_workspace(tmp_path):
    paths, _, _, _ = make_inherited_case(tmp_path)
    outside_path = tmp_path.parent / "outside-artifact.json"

    replace_inherited_artifact_path(paths, str(outside_path))

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_ARTIFACT_PATH_OUTSIDE_ROOT" in finding_codes(result)

def add_two_additional_lineage_paths(paths, artifact_path):
    """Add two verified, independent discovery paths to an enrolled child."""
    import hashlib

    quest_file, _, event_file = paths

    quest_events = [
        json.loads(line)
        for line in quest_file.read_text(encoding="utf-8").splitlines()
    ]
    spine_events = [
        json.loads(line)
        for line in event_file.read_text(encoding="utf-8").splitlines()
    ]

    child_enrollment = next(
        event for event in quest_events
        if event.get("event_id") == "QEV-000003"
    )
    child_id = child_enrollment["details"]["target_id"]
    parent_id = child_enrollment["details"]["parent_target_id"]
    enrollment_id = child_enrollment["event_id"]
    parent_enrollment_id = child_enrollment["details"][
        "parent_enrollment_event_id"
    ]
    execution_id = child_enrollment["details"]["execution_event_id"]

    artifact = json.loads(artifact_path.read_text(encoding="utf-8"))

    sources = (
        (
            "library_of_congress",
            {
                "record_id": "REC-SYNTHETIC-002",
                "title": "Independent synthetic Library of Congress result",
                "url": "https://example.invalid/synthetic-002",
            },
        ),
        (
            "newspaper_archive",
            {
                "record_id": "REC-SYNTHETIC-003",
                "title": "Independent synthetic newspaper archive result",
                "url": "https://example.invalid/synthetic-003",
            },
        ),
    )

    for source_name, record in sources:
        artifact["source_results"][source_name] = {
            "results": [record],
            "error": None,
        }
        artifact["results"].append(record)

    artifact_path.write_text(
        json.dumps(artifact, sort_keys=True),
        encoding="utf-8",
    )
    digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()

    # Keep the original inherited enrollment and receipt valid after
    # expanding the synthetic artifact.
    child_enrollment["details"]["result_artifact_sha256"] = digest

    for event in spine_events:
        if event.get("event_id") == "EVT-routingreceipt":
            event["search_scope"]["artifact_sha256"] = digest

    new_events = []
    new_receipts = []

    for number, (source_name, _) in enumerate(sources, start=1):
        receipt_id = f"EVT-lineage-receipt-{number:03d}"
        lineage_id = f"QEV-{number + 3:06d}"

        new_events.append({
            "event_id": lineage_id,
            "quest_id": QUEST_ID,
            "event_type": "TARGET_LINEAGE_RECORDED",
            "lineage_role": "QUEST_EVENT",
            "parent_event_id": enrollment_id,
            "recorded_on": "2026-12-08",
            "actor": "test_steward",
            "description": "Additional independently verified discovery path.",
            "details": {
                "target_id": child_id,
                "parent_target_id": parent_id,
                "target_enrollment_event_id": enrollment_id,
                "parent_enrollment_event_id": parent_enrollment_id,
                "execution_event_id": execution_id,
                "result_artifact_path": str(artifact_path),
                "result_artifact_sha256": digest,
                "routing_receipt_event_id": receipt_id,
                "source_name": source_name,
                "result_index": 0,
                "reason": "A separate source independently discovered the target.",
                "authorization_basis": "Explicit Quest scope in synthetic test.",
            },
        })

        new_receipts.append({
            "event_id": receipt_id,
            "event_class": "RESEARCH",
            "agent": "SEARCH_RESULT_ROUTER",
            "action": "SEARCH_RESULT_ROUTED",
            "target": child_id,
            "status": "READY_SHADOW",
            "parent_event": execution_id,
            "search_scope": {
                "artifact_path": str(artifact_path),
                "artifact_sha256": digest,
                "source_name": source_name,
                "result_index": 0,
                "source_target_id": parent_id,
                "execution_event_id": execution_id,
            },
        })

    write_jsonl(quest_file, quest_events + new_events)
    write_jsonl(event_file, spine_events + new_receipts)


def test_multiple_additional_lineage_paths_preserve_one_enrollment(
    tmp_path,
):
    paths, artifact_path, _, _ = make_inherited_case(tmp_path)

    add_two_additional_lineage_paths(paths, artifact_path)

    result = audit(paths)

    assert result["status"] == "VALID", result["findings"]
    assert result["enrolled_targets"] == 2
    assert result["unenrolled_targets"] == 0

    quest_events = [
        json.loads(line)
        for line in paths[0].read_text(encoding="utf-8").splitlines()
    ]
    spine_events = [
        json.loads(line)
        for line in paths[2].read_text(encoding="utf-8").splitlines()
    ]

    enrollments = [
        event for event in quest_events
        if event["event_type"] == "TARGET_ENROLLED"
    ]
    lineage = [
        event for event in quest_events
        if event["event_type"] == "TARGET_LINEAGE_RECORDED"
    ]
    child_creations = [
        event for event in spine_events
        if event.get("action") == "NEW_SEARCH_TARGET"
        and event.get("target") == "ST-CHILD-001"
    ]

    assert len(enrollments) == 2
    assert len(lineage) == 2
    assert len(child_creations) == 1
    assert all(
        "target_creation_event_id" not in event["details"]
        for event in lineage
    )
    assert {
        event["parent_event_id"] for event in lineage
    } == {"QEV-000003"}
    assert {
        event["details"]["source_name"] for event in lineage
    } == {"library_of_congress", "newspaper_archive"}


def test_additional_lineage_rejects_artifact_hash_mismatch(tmp_path):
    paths, artifact_path, _, _ = make_inherited_case(tmp_path)
    add_two_additional_lineage_paths(paths, artifact_path)

    quest_file = paths[0]
    events = [
        json.loads(line)
        for line in quest_file.read_text(encoding="utf-8").splitlines()
    ]
    lineage = next(
        event for event in events
        if event["event_type"] == "TARGET_LINEAGE_RECORDED"
    )
    lineage["details"]["result_artifact_sha256"] = "0" * 64
    write_jsonl(quest_file, events)

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_ARTIFACT_HASH_MISMATCH" in finding_codes(result)


def test_additional_lineage_rejects_invalid_source_result_index(tmp_path):
    paths, artifact_path, _, _ = make_inherited_case(tmp_path)
    add_two_additional_lineage_paths(paths, artifact_path)

    quest_file = paths[0]
    events = [
        json.loads(line)
        for line in quest_file.read_text(encoding="utf-8").splitlines()
    ]
    lineage = next(
        event for event in events
        if event["event_type"] == "TARGET_LINEAGE_RECORDED"
    )
    lineage["details"]["result_index"] = 9
    write_jsonl(quest_file, events)

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_ROUTING_RECEIPT_MISMATCH" in finding_codes(result)


def test_additional_lineage_rejects_receipt_for_wrong_target(tmp_path):
    paths, artifact_path, _, _ = make_inherited_case(tmp_path)
    add_two_additional_lineage_paths(paths, artifact_path)

    event_file = paths[2]
    events = [
        json.loads(line)
        for line in event_file.read_text(encoding="utf-8").splitlines()
    ]
    receipt = next(
        event for event in events
        if event.get("event_id") == "EVT-lineage-receipt-001"
    )
    receipt["target"] = "ST-UNRELATED-TARGET"
    write_jsonl(event_file, events)

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_ROUTING_RECEIPT_MISMATCH" in finding_codes(result)


def test_additional_lineage_rejects_missing_source_result_even_when_receipt_agrees(
    tmp_path,
):
    paths, artifact_path, _, _ = make_inherited_case(tmp_path)
    add_two_additional_lineage_paths(paths, artifact_path)

    quest_file = paths[0]
    quest_events = [
        json.loads(line)
        for line in quest_file.read_text(encoding="utf-8").splitlines()
    ]
    lineage = next(
        event for event in quest_events
        if event["event_type"] == "TARGET_LINEAGE_RECORDED"
    )
    lineage["details"]["result_index"] = 9
    write_jsonl(quest_file, quest_events)

    event_file = paths[2]
    spine_events = [
        json.loads(line)
        for line in event_file.read_text(encoding="utf-8").splitlines()
    ]
    receipt_id = lineage["details"]["routing_receipt_event_id"]
    receipt = next(
        event for event in spine_events
        if event.get("event_id") == receipt_id
    )
    receipt["search_scope"]["result_index"] = 9
    write_jsonl(event_file, spine_events)

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "INHERITED_RESULT_REFERENCE_INVALID" in finding_codes(result)


def test_additional_lineage_rejects_reused_routing_receipt(tmp_path):
    paths, artifact_path, _, _ = make_inherited_case(tmp_path)
    add_two_additional_lineage_paths(paths, artifact_path)

    quest_file = paths[0]
    events = [
        json.loads(line)
        for line in quest_file.read_text(encoding="utf-8").splitlines()
    ]

    original = next(
        event for event in events
        if event["event_type"] == "TARGET_LINEAGE_RECORDED"
    )

    duplicate = json.loads(json.dumps(original))
    duplicate["event_id"] = "QEV-000006"
    duplicate["description"] = "Duplicate use of an existing routing receipt."

    write_jsonl(quest_file, events + [duplicate])

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "TARGET_LINEAGE_RECEIPT_REUSED" in finding_codes(result)


def test_direct_enrollment_rejects_non_root_parent(tmp_path):
    enrollment = enrollment_event()
    enrollment["parent_event_id"] = "QEV-000002"

    intermediate = {
        "event_id": "QEV-000002",
        "quest_id": QUEST_ID,
        "event_type": "STEWARD_MISSION_HISTORY_RECORDED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": "QEV-000001",
        "recorded_on": "2026-12-06",
        "actor": "test",
        "description": "Synthetic intermediate Quest event.",
    }

    # Move the enrollment to the next event ID so the parent exists earlier.
    enrollment["event_id"] = "QEV-000003"

    target = target_record()
    creation_event = {
        "event_id": "EVT-aaaaaaaaaaaa",
        "event_class": "RESEARCH",
        "agent": "SEARCH_TARGET_GENERATOR",
        "action": "NEW_SEARCH_TARGET",
        "target": target["target_id"],
        "status": "READY_SHADOW",
        "parent_event": "",
    }

    paths = make_case(
        tmp_path,
        quest_events=[root_event(), intermediate, enrollment],
        targets=[target],
        spine_events=[creation_event],
    )

    result = audit(paths)

    assert result["status"] == "ERROR"
    assert "DIRECT_ENROLLMENT_ROOT_PARENT_MISMATCH" in finding_codes(result)
