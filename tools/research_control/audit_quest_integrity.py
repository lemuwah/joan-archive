#!/usr/bin/env python3
"""Read-only integrity audit for explicit Quest target enrollment."""

import errno
import json
from collections import Counter
from pathlib import Path

import yaml

from . import quest_events


def _finding(code, message, severity="ERROR", **context):
    item = {
        "code": code,
        "severity": severity,
        "message": message,
    }
    if context:
        item["context"] = context
    return item


def _read_jsonl(path, label, findings):
    records = []
    path = Path(path)

    if not path.exists():
        findings.append(_finding(
            f"{label}_FILE_MISSING",
            f"{label} file does not exist.",
            path=str(path),
        ))
        return records

    try:
        with path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    findings.append(_finding(
                        f"{label}_BLANK_LINE",
                        f"Blank line in {label}.",
                        line_number=line_number,
                    ))
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    findings.append(_finding(
                        f"{label}_INVALID_JSON",
                        f"Invalid JSON in {label}: {exc.msg}.",
                        line_number=line_number,
                    ))
                    continue
                if not isinstance(record, dict):
                    findings.append(_finding(
                        f"{label}_INVALID_RECORD",
                        f"Non-object record in {label}.",
                        line_number=line_number,
                    ))
                    continue
                records.append(record)
    except OSError as exc:
        findings.append(_finding(
            f"{label}_READ_ERROR",
            f"Could not read {label}: {exc}.",
        ))

    return records


def _load_targets(path, findings):
    path = Path(path)

    if not path.exists():
        findings.append(_finding(
            "TARGET_REGISTRY_MISSING",
            "Search target registry does not exist.",
            path=str(path),
        ))
        return {}

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        findings.append(_finding(
            "TARGET_REGISTRY_INVALID",
            f"Could not read target registry: {exc}.",
        ))
        return {}

    if not isinstance(data, dict) or not isinstance(data.get("targets"), list):
        findings.append(_finding(
            "TARGET_REGISTRY_INVALID",
            "Target registry must contain a top-level targets list.",
        ))
        return {}

    targets = {}
    for index, target in enumerate(data["targets"]):
        if not isinstance(target, dict):
            findings.append(_finding(
                "TARGET_RECORD_INVALID",
                "Target registry contains a non-object target.",
                index=index,
            ))
            continue

        target_id = target.get("target_id")
        if not isinstance(target_id, str) or not target_id:
            findings.append(_finding(
                "TARGET_ID_MISSING",
                "Target record has no non-empty target_id.",
                index=index,
            ))
            continue

        if target_id in targets:
            findings.append(_finding(
                "DUPLICATE_TARGET_REGISTRY_ID",
                "Target registry contains the same target_id more than once.",
                target_id=target_id,
            ))
            continue

        targets[target_id] = target

    return targets



def _audit_discovery_lineage(
    *,
    event_id,
    child_id,
    parent_id,
    execution_id,
    artifact_path_value,
    artifact_digest,
    receipt_id,
    source_name,
    result_index,
    workspace_root,
    spine_by_id,
    findings,
):
    """Verify one exact execution -> artifact -> receipt -> result chain."""
    # Verify the execution event and its artifact reference.
    execution = spine_by_id.get(execution_id)
    if (
        execution is None
        or execution.get("action") != "SEARCH_TARGET_EXECUTED"
        or execution.get("target") != parent_id
        or execution.get("status") != "EXECUTED"
    ):
        findings.append(_finding(
            "INHERITED_EXECUTION_EVENT_MISMATCH",
            "Execution event does not identify an executed search for the enrolled parent.",
            event_id=event_id,
            execution_event_id=execution_id,
            parent_target_id=parent_id,
        ))
        return False

    if not isinstance(artifact_path_value, str):
        findings.append(_finding(
            "INHERITED_ARTIFACT_PATH_INVALID",
            "Execution artifact path must be a string.",
            event_id=event_id,
        ))
        return False

    workspace_root = Path(workspace_root).resolve()
    artifact_path = Path(artifact_path_value)
    if not artifact_path.is_absolute():
        artifact_path = workspace_root / artifact_path

    # Resolve symlinks and traversal before reading. Artifacts must remain
    # inside the configured workspace, even when an absolute path is supplied.
    try:
        artifact_path = artifact_path.resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        findings.append(_finding(
            "INHERITED_ARTIFACT_PATH_UNRESOLVABLE",
            f"Execution artifact path cannot be safely resolved: {exc}.",
            event_id=event_id,
            artifact_path=str(artifact_path),
        ))
        return False

    if not artifact_path.is_relative_to(workspace_root):
        findings.append(_finding(
            "INHERITED_ARTIFACT_PATH_OUTSIDE_ROOT",
            "Execution artifact path resolves outside the allowed workspace.",
            event_id=event_id,
            artifact_path=str(artifact_path),
            workspace_root=str(workspace_root),
        ))
        return False

    try:
        artifact_bytes = artifact_path.read_bytes()
    except (OSError, ValueError) as exc:
        if isinstance(exc, ValueError) or getattr(exc, "errno", None) == errno.ELOOP:
            findings.append(_finding(
                "INHERITED_ARTIFACT_PATH_UNRESOLVABLE",
                f"Execution artifact path cannot be safely read: {exc}.",
                event_id=event_id,
                artifact_path=str(artifact_path),
            ))
        else:
            findings.append(_finding(
                "INHERITED_ARTIFACT_UNAVAILABLE",
                f"Referenced execution artifact cannot be read: {exc}.",
                event_id=event_id,
                artifact_path=str(artifact_path),
            ))
        return False

    import hashlib

    actual_digest = hashlib.sha256(artifact_bytes).hexdigest()
    if actual_digest != artifact_digest:
        findings.append(_finding(
            "INHERITED_ARTIFACT_HASH_MISMATCH",
            "Execution artifact hash differs from the hash recorded at enrollment.",
            event_id=event_id,
            artifact_path=str(artifact_path),
        ))
        return False

    try:
        artifact = json.loads(artifact_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        findings.append(_finding(
            "INHERITED_ARTIFACT_INVALID",
            f"Execution artifact is not valid UTF-8 JSON: {exc}.",
            event_id=event_id,
        ))
        return False

    evidence_value = execution.get("evidence")
    if not isinstance(evidence_value, str) or not evidence_value.strip():
        findings.append(_finding(
            "INHERITED_ARTIFACT_EXECUTION_MISMATCH",
            "Execution event does not contain a valid artifact evidence path.",
            event_id=event_id,
            execution_event_id=execution_id,
        ))
        return False

    evidence_path = Path(evidence_value)
    if not evidence_path.is_absolute():
        evidence_path = workspace_root / evidence_path

    try:
        evidence_path = evidence_path.resolve()
        evidence_path.stat()
    except (OSError, RuntimeError, ValueError) as exc:
        if (
            isinstance(exc, (RuntimeError, ValueError))
            or getattr(exc, "errno", None) == errno.ELOOP
        ):
            findings.append(_finding(
                "INHERITED_EXECUTION_EVIDENCE_PATH_UNRESOLVABLE",
                f"Execution evidence path cannot be safely resolved: {exc}.",
                event_id=event_id,
                execution_event_id=execution_id,
                evidence_path=str(evidence_path),
            ))
        else:
            findings.append(_finding(
                "INHERITED_EXECUTION_EVIDENCE_PATH_UNAVAILABLE",
                f"Execution evidence file cannot be accessed: {exc}.",
                event_id=event_id,
                execution_event_id=execution_id,
                evidence_path=str(evidence_path),
            ))
        return False

    if (
        not isinstance(artifact, dict)
        or artifact.get("target_id") != parent_id
        or artifact.get("event_id") != execution_id
        or artifact.get("execution_status") != "EXECUTED"
        or artifact.get("result_status") not in ("FOUND", "PARTIAL")
        or evidence_path != artifact_path
    ):
        findings.append(_finding(
            "INHERITED_ARTIFACT_EXECUTION_MISMATCH",
            "Artifact contents do not match the enrolled parent and execution event.",
            event_id=event_id,
            execution_event_id=execution_id,
        ))
        return False

    # Verify the exact routing receipt, not merely any receipt for this child.
    receipt = spine_by_id.get(receipt_id)
    if (
        receipt is None
        or receipt.get("action") != "SEARCH_RESULT_ROUTED"
        or receipt.get("target") != child_id
        or receipt.get("parent_event") != execution_id
        or receipt.get("status") != "READY_SHADOW"
    ):
        findings.append(_finding(
            "INHERITED_ROUTING_RECEIPT_MISMATCH",
            "Referenced routing receipt does not route the declared child from this execution.",
            event_id=event_id,
            routing_receipt_event_id=receipt_id,
            child_target_id=child_id,
        ))
        return False

    scope = receipt.get("search_scope")
    if not isinstance(scope, dict):
        scope = {}

    expected_scope = {
        "artifact_path": artifact_path_value,
        "artifact_sha256": artifact_digest,
        "source_name": source_name,
        "result_index": result_index,
        "source_target_id": parent_id,
        "execution_event_id": execution_id,
    }
    if any(scope.get(key) != value for key, value in expected_scope.items()):
        findings.append(_finding(
            "INHERITED_ROUTING_RECEIPT_MISMATCH",
            "Routing receipt provenance fields do not match the enrollment.",
            event_id=event_id,
            routing_receipt_event_id=receipt_id,
        ))
        return False

    if (
        not isinstance(result_index, int)
        or isinstance(result_index, bool)
        or result_index < 0
        or not isinstance(source_name, str)
        or not source_name
    ):
        findings.append(_finding(
            "INHERITED_RESULT_REFERENCE_INVALID",
            "Source name and result index must identify a valid source result.",
            event_id=event_id,
        ))
        return False

    source_results = artifact.get("source_results")
    source_result = (
        source_results.get(source_name)
        if isinstance(source_results, dict)
        else None
    )
    records = (
        source_result.get("results")
        if isinstance(source_result, dict)
        else None
    )
    if (
        not isinstance(records, list)
        or result_index >= len(records)
        or not isinstance(records[result_index], dict)
    ):
        findings.append(_finding(
            "INHERITED_RESULT_REFERENCE_INVALID",
            "The named source and result index do not identify a result in the artifact.",
            event_id=event_id,
            source_name=source_name,
            result_index=result_index,
        ))
        return False

    # The executor appends each source's original result dictionaries
    # directly into the flattened top-level results list. Require the exact
    # selected source result to be present there unchanged.
    flattened_results = artifact.get("results")
    if (
        not isinstance(flattened_results, list)
        or records[result_index] not in flattened_results
    ):
        findings.append(_finding(
            "INHERITED_FLATTENED_RESULT_MISMATCH",
            "The selected source result is absent from the flattened execution results.",
            event_id=event_id,
            source_name=source_name,
            result_index=result_index,
        ))
        return False

    return True


def _audit_inherited_enrollment(
    *,
    event,
    details,
    history,
    targets,
    spine_by_id,
    workspace_root,
    findings,
):
    """Verify one exact parent -> execution -> artifact -> receipt -> child chain."""

    event_id = event.get("event_id")
    child_id = details.get("target_id")

    required = (
        "parent_target_id",
        "parent_enrollment_event_id",
        "execution_event_id",
        "result_artifact_path",
        "result_artifact_sha256",
        "routing_receipt_event_id",
        "source_name",
        "result_index",
        "target_creation_event_id",
        "reason",
        "authorization_basis",
    )
    missing = [
        key for key in required
        if key not in details or details[key] in (None, "")
    ]
    if missing:
        findings.append(_finding(
            "INHERITED_LINEAGE_FIELDS_MISSING",
            "Inherited enrollment is missing required lineage fields.",
            event_id=event_id,
            target_id=child_id,
            missing_fields=missing,
        ))
        return

    parent_id = details["parent_target_id"]
    parent_enrollment_id = details["parent_enrollment_event_id"]
    execution_id = details["execution_event_id"]
    artifact_path_value = details["result_artifact_path"]
    artifact_digest = details["result_artifact_sha256"]
    receipt_id = details["routing_receipt_event_id"]
    source_name = details["source_name"]
    result_index = details["result_index"]
    child_creation_id = details["target_creation_event_id"]

    # Validate types before using lineage values as dictionary keys,
    # paths, or result indexes. Malformed records must become findings,
    # never uncaught TypeErrors.
    invalid_fields = []

    for field, value in (
        ("parent_target_id", parent_id),
        ("parent_enrollment_event_id", parent_enrollment_id),
        ("execution_event_id", execution_id),
        ("routing_receipt_event_id", receipt_id),
        ("target_creation_event_id", child_creation_id),
        ("result_artifact_path", artifact_path_value),
        ("source_name", source_name),
    ):
        if not isinstance(value, str) or not value.strip():
            invalid_fields.append(field)

    if (
        not isinstance(artifact_digest, str)
        or len(artifact_digest) != 64
        or any(character not in "0123456789abcdefABCDEF"
               for character in artifact_digest)
    ):
        invalid_fields.append("result_artifact_sha256")

    if (
        not isinstance(result_index, int)
        or isinstance(result_index, bool)
        or result_index < 0
    ):
        invalid_fields.append("result_index")

    if invalid_fields:
        findings.append(_finding(
            "INHERITED_LINEAGE_FIELDS_INVALID",
            "Inherited enrollment contains lineage fields with invalid types or values.",
            event_id=event_id,
            target_id=child_id,
            invalid_fields=invalid_fields,
        ))
        return

    # The parent must have an earlier, explicit enrollment in this Quest.
    history_positions = {
        item.get("event_id"): index
        for index, item in enumerate(history)
    }
    parent_enrollment = next(
        (
            item for item in history
            if item.get("event_id") == parent_enrollment_id
        ),
        None,
    )
    if (
        parent_enrollment is None
        or parent_enrollment.get("event_type") != "TARGET_ENROLLED"
        or history_positions.get(parent_enrollment_id, float("inf"))
        >= history_positions.get(event_id, -1)
    ):
        findings.append(_finding(
            "INHERITED_PARENT_ENROLLMENT_INVALID",
            "Parent enrollment must exist earlier in this Quest history.",
            event_id=event_id,
            parent_enrollment_event_id=parent_enrollment_id,
        ))
        return

    if event.get("parent_event_id") != parent_enrollment_id:
        findings.append(_finding(
            "INHERITED_PARENT_EVENT_ANCESTRY_MISMATCH",
            "Inherited enrollment parent_event_id must identify its declared parent enrollment.",
            event_id=event_id,
            parent_enrollment_event_id=parent_enrollment_id,
            actual_parent_event_id=event.get("parent_event_id"),
        ))
        return

    parent_details = parent_enrollment.get("details")
    if (
        not isinstance(parent_details, dict)
        or parent_details.get("target_id") != parent_id
        or parent_details.get("membership_kind") not in ("DIRECT", "INHERITED")
    ):
        findings.append(_finding(
            "INHERITED_PARENT_ENROLLMENT_MISMATCH",
            "Referenced parent enrollment does not enroll the declared parent target.",
            event_id=event_id,
            parent_target_id=parent_id,
            parent_enrollment_event_id=parent_enrollment_id,
        ))
        return

    # The parent target must exist before its enrollment can be validated.
    parent_record = targets.get(parent_id)
    if not isinstance(parent_record, dict):
        findings.append(_finding(
            "INHERITED_PARENT_TARGET_NOT_FOUND",
            "The enrolled parent target is absent from the target registry.",
            event_id=event_id,
            parent_target_id=parent_id,
        ))
        return

    # A parent event's existence is not sufficient: its own membership
    # basis and provenance must be valid before a child can inherit from it.
    parent_validation_findings = []

    for required_text in ("reason", "authorization_basis"):
        value = parent_details.get(required_text)
        if not isinstance(value, str) or not value.strip():
            parent_validation_findings.append(_finding(
                "ENROLLMENT_BASIS_MISSING",
                f"Parent enrollment requires non-empty {required_text}.",
                event_id=parent_enrollment_id,
                target_id=parent_id,
            ))

    parent_kind = parent_details.get("membership_kind")

    if parent_kind == "DIRECT":
        parent_creation_id = parent_details.get(
            "target_creation_event_id"
        )

        if not isinstance(parent_creation_id, str) or not parent_creation_id:
            parent_validation_findings.append(_finding(
                "TARGET_CREATION_EVENT_MISSING",
                "Direct parent enrollment has no valid target-creation event.",
                event_id=parent_enrollment_id,
                target_id=parent_id,
            ))
        else:
            parent_creation = spine_by_id.get(parent_creation_id)

            if parent_creation is None:
                parent_validation_findings.append(_finding(
                    "TARGET_CREATION_EVENT_MISSING",
                    "Direct parent enrollment has no valid target-creation event.",
                    event_id=parent_enrollment_id,
                    target_id=parent_id,
                ))
            elif (
                parent_creation.get("action") != "NEW_SEARCH_TARGET"
                or parent_creation.get("target") != parent_id
            ):
                parent_validation_findings.append(_finding(
                    "TARGET_CREATION_EVENT_MISMATCH",
                    "Direct parent enrollment references a different target-creation event.",
                    event_id=parent_enrollment_id,
                    target_id=parent_id,
                    creation_event_id=parent_creation_id,
                ))
            else:
                parent_origin = parent_record.get("origin_event")
                creation_origin = parent_creation.get("parent_event")

                if (
                    not isinstance(parent_origin, str)
                    or not isinstance(creation_origin, str)
                    or parent_origin != creation_origin
                ):
                    parent_validation_findings.append(_finding(
                        "TARGET_ORIGIN_EVENT_MISMATCH",
                        "Parent target registry origin_event does not match its target-creation event parent_event.",
                        event_id=parent_enrollment_id,
                        target_id=parent_id,
                        creation_event_id=parent_creation_id,
                    ))

    elif parent_kind == "INHERITED":
        _audit_inherited_enrollment(
            event=parent_enrollment,
            details=parent_details,
            history=history,
            targets=targets,
            spine_by_id=spine_by_id,
            workspace_root=workspace_root,
            findings=parent_validation_findings,
        )

    else:
        parent_validation_findings.append(_finding(
            "ENROLLMENT_MEMBERSHIP_KIND_INVALID",
            "Parent enrollment membership_kind must be DIRECT or INHERITED.",
            event_id=parent_enrollment_id,
            target_id=parent_id,
        ))

    if any(
        item.get("severity") == "ERROR"
        for item in parent_validation_findings
    ):
        findings.append(_finding(
            "INHERITED_PARENT_ENROLLMENT_INVALID",
            "Parent enrollment does not have a valid membership chain.",
            event_id=event_id,
            parent_target_id=parent_id,
            parent_enrollment_event_id=parent_enrollment_id,
            underlying_findings=[
                item.get("code") for item in parent_validation_findings
            ],
        ))
        return

    if not _audit_discovery_lineage(
        event_id=event_id,
        child_id=child_id,
        parent_id=parent_id,
        execution_id=execution_id,
        artifact_path_value=artifact_path_value,
        artifact_digest=artifact_digest,
        receipt_id=receipt_id,
        source_name=source_name,
        result_index=result_index,
        workspace_root=workspace_root,
        spine_by_id=spine_by_id,
        findings=findings,
    ):
        return

    # Validate the child's original creation independently from the
    # discovery path that caused this Quest enrollment.
    child_creation = spine_by_id.get(child_creation_id)
    if (
        child_creation is None
        or child_creation.get("action") != "NEW_SEARCH_TARGET"
        or child_creation.get("target") != child_id
    ):
        findings.append(_finding(
            "INHERITED_CHILD_CREATION_MISMATCH",
            "Original target-creation event does not identify the enrolled child.",
            event_id=event_id,
            child_target_id=child_id,
            target_creation_event_id=child_creation_id,
        ))
        return

    child = targets.get(child_id)
    creation_origin = child_creation.get("parent_event")
    if (
        child is None
        or not isinstance(creation_origin, str)
        or child.get("origin_event") != creation_origin
    ):
        findings.append(_finding(
            "INHERITED_CHILD_TARGET_MISMATCH",
            "Child target registry origin_event does not match its original target-creation event.",
            event_id=event_id,
            child_target_id=child_id,
            target_creation_event_id=child_creation_id,
        ))


def _audit_target_lineage(
    *,
    event,
    details,
    history,
    targets,
    spine_by_id,
    workspace_root,
    findings,
):
    """Verify an additional discovery path for an already-enrolled target."""
    event_id = event.get("event_id")
    required = (
        "target_id",
        "parent_target_id",
        "target_enrollment_event_id",
        "parent_enrollment_event_id",
        "execution_event_id",
        "result_artifact_path",
        "result_artifact_sha256",
        "routing_receipt_event_id",
        "source_name",
        "result_index",
        "reason",
        "authorization_basis",
    )
    missing = [
        key for key in required
        if key not in details or details[key] in (None, "")
    ]
    if missing:
        findings.append(_finding(
            "TARGET_LINEAGE_FIELDS_MISSING",
            "Additional target lineage is missing required fields.",
            event_id=event_id,
            missing_fields=missing,
        ))
        return

    target_id = details["target_id"]
    parent_id = details["parent_target_id"]
    receiving_id = details["target_enrollment_event_id"]
    parent_enrollment_id = details["parent_enrollment_event_id"]
    execution_id = details["execution_event_id"]
    artifact_path = details["result_artifact_path"]
    artifact_digest = details["result_artifact_sha256"]
    receipt_id = details["routing_receipt_event_id"]
    source_name = details["source_name"]
    result_index = details["result_index"]

    invalid = []
    for field in (
        "target_id",
        "parent_target_id",
        "target_enrollment_event_id",
        "parent_enrollment_event_id",
        "execution_event_id",
        "result_artifact_path",
        "routing_receipt_event_id",
        "source_name",
        "reason",
        "authorization_basis",
    ):
        value = details[field]
        if not isinstance(value, str) or not value.strip():
            invalid.append(field)

    if (
        not isinstance(artifact_digest, str)
        or len(artifact_digest) != 64
        or any(c not in "0123456789abcdef" for c in artifact_digest)
    ):
        invalid.append("result_artifact_sha256")
    if (
        not isinstance(result_index, int)
        or isinstance(result_index, bool)
        or result_index < 0
    ):
        invalid.append("result_index")
    if invalid:
        findings.append(_finding(
            "TARGET_LINEAGE_FIELDS_INVALID",
            "Additional target lineage contains invalid field values.",
            event_id=event_id,
            invalid_fields=invalid,
        ))
        return

    if target_id == parent_id:
        findings.append(_finding(
            "TARGET_LINEAGE_SELF_PARENT",
            "A target cannot be its own discovery parent.",
            event_id=event_id,
            target_id=target_id,
        ))
        return
    if receiving_id == parent_enrollment_id:
        findings.append(_finding(
            "TARGET_LINEAGE_ENROLLMENTS_CONFLICT",
            "Receiving and discovery-parent enrollments must be distinct.",
            event_id=event_id,
        ))
        return

    positions = {
        item.get("event_id"): index
        for index, item in enumerate(history)
    }
    enrollments = [
        item for item in history
        if item.get("event_type") == "TARGET_ENROLLED"
    ]
    by_id = {item.get("event_id"): item for item in enrollments}

    receiving = by_id.get(receiving_id)
    receiving_details = (
        receiving.get("details") if isinstance(receiving, dict) else None
    )
    if (
        not isinstance(receiving_details, dict)
        or receiving_details.get("target_id") != target_id
        or positions.get(receiving_id, float("inf"))
        >= positions.get(event_id, -1)
        or event.get("parent_event_id") != receiving_id
    ):
        findings.append(_finding(
            "TARGET_LINEAGE_RECEIVING_ENROLLMENT_INVALID",
            "Lineage must descend directly from an earlier enrollment of its receiving target.",
            event_id=event_id,
            target_id=target_id,
            target_enrollment_event_id=receiving_id,
        ))
        return

    receiving_matches = [
        item for item in enrollments
        if isinstance(item.get("details"), dict)
        and item["details"].get("target_id") == target_id
    ]
    if len(receiving_matches) != 1:
        findings.append(_finding(
            "TARGET_LINEAGE_RECEIVING_ENROLLMENT_AMBIGUOUS",
            "Receiving target must have exactly one enrollment event.",
            event_id=event_id,
            target_id=target_id,
            enrollment_count=len(receiving_matches),
        ))
        return
    if not isinstance(targets.get(target_id), dict):
        findings.append(_finding(
            "TARGET_LINEAGE_RECEIVING_TARGET_NOT_FOUND",
            "Receiving target is absent from the target registry.",
            event_id=event_id,
            target_id=target_id,
        ))
        return

    parent_enrollment = by_id.get(parent_enrollment_id)
    parent_details = (
        parent_enrollment.get("details")
        if isinstance(parent_enrollment, dict)
        else None
    )
    if (
        not isinstance(parent_details, dict)
        or parent_details.get("target_id") != parent_id
        or parent_details.get("membership_kind") not in ("DIRECT", "INHERITED")
        or positions.get(parent_enrollment_id, float("inf"))
        >= positions.get(event_id, -1)
    ):
        findings.append(_finding(
            "TARGET_LINEAGE_PARENT_ENROLLMENT_INVALID",
            "Discovery parent must have a matching earlier Quest enrollment.",
            event_id=event_id,
            parent_target_id=parent_id,
            parent_enrollment_event_id=parent_enrollment_id,
        ))
        return

    parent_matches = [
        item for item in enrollments
        if isinstance(item.get("details"), dict)
        and item["details"].get("target_id") == parent_id
    ]
    if len(parent_matches) != 1:
        findings.append(_finding(
            "TARGET_LINEAGE_PARENT_ENROLLMENT_AMBIGUOUS",
            "Discovery parent must have exactly one enrollment event.",
            event_id=event_id,
            parent_target_id=parent_id,
            enrollment_count=len(parent_matches),
        ))
        return

    parent_record = targets.get(parent_id)
    if not isinstance(parent_record, dict):
        findings.append(_finding(
            "TARGET_LINEAGE_PARENT_TARGET_NOT_FOUND",
            "Discovery parent target is absent from the target registry.",
            event_id=event_id,
            parent_target_id=parent_id,
        ))
        return

    parent_findings = []
    for field in ("reason", "authorization_basis"):
        value = parent_details.get(field)
        if not isinstance(value, str) or not value.strip():
            parent_findings.append(_finding(
                "ENROLLMENT_BASIS_MISSING",
                f"Parent enrollment requires non-empty {field}.",
                event_id=parent_enrollment_id,
                target_id=parent_id,
            ))

    if parent_details["membership_kind"] == "DIRECT":
        creation_id = parent_details.get("target_creation_event_id")
        creation = (
            spine_by_id.get(creation_id)
            if isinstance(creation_id, str)
            else None
        )
        if (
            creation is None
            or creation.get("action") != "NEW_SEARCH_TARGET"
            or creation.get("target") != parent_id
        ):
            parent_findings.append(_finding(
                "TARGET_CREATION_EVENT_MISMATCH",
                "Direct discovery parent lacks its matching target-creation event.",
                event_id=parent_enrollment_id,
                target_id=parent_id,
            ))
        else:
            origin = parent_record.get("origin_event")
            creation_origin = creation.get("parent_event")
            if (
                not isinstance(origin, str)
                or not isinstance(creation_origin, str)
                or origin != creation_origin
            ):
                parent_findings.append(_finding(
                    "TARGET_ORIGIN_EVENT_MISMATCH",
                    "Discovery-parent origin does not match its creation event.",
                    event_id=parent_enrollment_id,
                    target_id=parent_id,
                ))
    else:
        _audit_inherited_enrollment(
            event=parent_enrollment,
            details=parent_details,
            history=history,
            targets=targets,
            spine_by_id=spine_by_id,
            workspace_root=workspace_root,
            findings=parent_findings,
        )

    if any(item.get("severity") == "ERROR" for item in parent_findings):
        findings.append(_finding(
            "TARGET_LINEAGE_PARENT_ENROLLMENT_INVALID",
            "Discovery-parent enrollment does not have a valid membership chain.",
            event_id=event_id,
            parent_target_id=parent_id,
            parent_enrollment_event_id=parent_enrollment_id,
            underlying_findings=[
                item.get("code") for item in parent_findings
            ],
        ))
        return

    _audit_discovery_lineage(
        event_id=event_id,
        child_id=target_id,
        parent_id=parent_id,
        execution_id=execution_id,
        artifact_path_value=artifact_path,
        artifact_digest=artifact_digest,
        receipt_id=receipt_id,
        source_name=source_name,
        result_index=result_index,
        workspace_root=workspace_root,
        spine_by_id=spine_by_id,
        findings=findings,
    )


def audit_quest_integrity(
    *,
    quest_id,
    quest_ledger,
    target_file,
    event_file,
    workspace_root=None,
):
    """Audit Quest membership without modifying any input file.

    The Quest ledger is authoritative for membership. Search targets and
    Event Spine records are checked as referenced provenance, not used to
    infer membership.
    """
    findings = []
    workspace_root = (
        Path(workspace_root).resolve()
        if workspace_root is not None
        else Path(__file__).resolve().parents[2]
    )

    # Validate the complete Quest event history using the existing writer's
    # history validator. Do not repair or rewrite malformed history.
    try:
        history = quest_events.load_history(
            Path(quest_ledger),
            quest_id,
        )
    except Exception as exc:
        findings.append(_finding(
            "QUEST_LEDGER_INVALID",
            f"Quest ledger failed validation: {exc}.",
            path=str(quest_ledger),
        ))
        history = []

    targets = _load_targets(target_file, findings)
    spine = _read_jsonl(event_file, "EVENT_SPINE", findings)

    spine_by_id = {}
    for event in spine:
        event_id = event.get("event_id")
        if not isinstance(event_id, str) or not event_id:
            findings.append(_finding(
                "EVENT_SPINE_ID_MISSING",
                "Event Spine record has no non-empty event_id.",
            ))
            continue
        if event_id in spine_by_id:
            findings.append(_finding(
                "DUPLICATE_EVENT_SPINE_ID",
                "Event Spine contains a duplicate event_id.",
                event_id=event_id,
            ))
            continue
        spine_by_id[event_id] = event

    enrollment_events = [
        event for event in history
        if event.get("event_type") == "TARGET_ENROLLED"
    ]

    root_events = [
        event for event in history
        if event.get("lineage_role") == "ROOT_EVENT"
    ]
    root_event_id = (
        root_events[0].get("event_id")
        if len(root_events) == 1
        else None
    )

    enrolled_ids = []
    enrollment_counts = Counter()

    for event in enrollment_events:
        details = event.get("details")
        if not isinstance(details, dict):
            findings.append(_finding(
                "ENROLLMENT_DETAILS_INVALID",
                "TARGET_ENROLLED event must contain a details object.",
                event_id=event.get("event_id"),
            ))
            continue

        target_id = details.get("target_id")
        if not isinstance(target_id, str) or not target_id:
            findings.append(_finding(
                "ENROLLMENT_TARGET_ID_MISSING",
                "TARGET_ENROLLED event has no non-empty details.target_id.",
                event_id=event.get("event_id"),
            ))
            continue

        enrolled_ids.append(target_id)
        enrollment_counts[target_id] += 1

        if target_id not in targets:
            findings.append(_finding(
                "ENROLLED_TARGET_NOT_FOUND",
                "Quest enrollment references a target absent from the target registry.",
                event_id=event.get("event_id"),
                target_id=target_id,
            ))
            continue

        membership_kind = details.get("membership_kind")

        if membership_kind == "INHERITED":
            _audit_inherited_enrollment(
                event=event,
                details=details,
                history=history,
                targets=targets,
                spine_by_id=spine_by_id,
                workspace_root=workspace_root,
                findings=findings,
            )
            continue

        if membership_kind != "DIRECT":
            findings.append(_finding(
                "ENROLLMENT_MEMBERSHIP_KIND_INVALID",
                "Enrollment membership_kind must be DIRECT or INHERITED.",
                event_id=event.get("event_id"),
                target_id=target_id,
            ))
            continue

        if (
            root_event_id is None
            or event.get("parent_event_id") != root_event_id
        ):
            findings.append(_finding(
                "DIRECT_ENROLLMENT_ROOT_PARENT_MISMATCH",
                "Direct enrollment must be parented to the Quest root event.",
                event_id=event.get("event_id"),
                target_id=target_id,
                expected_root_event_id=root_event_id,
                actual_parent_event_id=event.get("parent_event_id"),
            ))

        for required_text in ("reason", "authorization_basis"):
            value = details.get(required_text)
            if not isinstance(value, str) or not value.strip():
                findings.append(_finding(
                    "ENROLLMENT_BASIS_MISSING",
                    f"Direct enrollment requires non-empty {required_text}.",
                    event_id=event.get("event_id"),
                    target_id=target_id,
                ))

        creation_event_id = details.get("target_creation_event_id")
        if not isinstance(creation_event_id, str) or not creation_event_id:
            findings.append(_finding(
                "TARGET_CREATION_EVENT_MISSING",
                "Direct enrollment must identify its target-creation event.",
                event_id=event.get("event_id"),
                target_id=target_id,
            ))
            continue

        creation_event = spine_by_id.get(creation_event_id)
        if creation_event is None:
            findings.append(_finding(
                "TARGET_CREATION_EVENT_MISSING",
                "Referenced target-creation event does not exist in the Event Spine.",
                event_id=event.get("event_id"),
                target_id=target_id,
                creation_event_id=creation_event_id,
            ))
            continue

        if (
            creation_event.get("action") != "NEW_SEARCH_TARGET"
            or creation_event.get("target") != target_id
        ):
            findings.append(_finding(
                "TARGET_CREATION_EVENT_MISMATCH",
                "Referenced Event Spine record is not the matching NEW_SEARCH_TARGET event.",
                event_id=event.get("event_id"),
                target_id=target_id,
                creation_event_id=creation_event_id,
            ))

        target_origin = targets[target_id].get("origin_event")
        creation_origin = creation_event.get("parent_event")

        if (
            not isinstance(target_origin, str)
            or not isinstance(creation_origin, str)
            or target_origin != creation_origin
        ):
            findings.append(_finding(
                "TARGET_ORIGIN_EVENT_MISMATCH",
                "Target registry origin_event does not match the target-creation event parent_event.",
                event_id=event.get("event_id"),
                target_id=target_id,
                creation_event_id=creation_event_id,
            ))

    # A routing receipt may substantiate only one additional lineage event.
    # Enforce this independently of the writer so manually edited ledgers
    # cannot reuse a receipt while still passing the integrity audit.
    lineage_receipts = {}
    for item in history:
        if item.get("event_type") != "TARGET_LINEAGE_RECORDED":
            continue
        item_details = item.get("details")
        if not isinstance(item_details, dict):
            continue
        receipt_id = item_details.get("routing_receipt_event_id")
        if isinstance(receipt_id, str) and receipt_id.strip():
            lineage_receipts.setdefault(receipt_id, []).append(
                item.get("event_id")
            )

    for receipt_id, event_ids in lineage_receipts.items():
        if len(event_ids) > 1:
            findings.append(_finding(
                "TARGET_LINEAGE_RECEIPT_REUSED",
                "A routing receipt is referenced by multiple additional lineage events.",
                routing_receipt_event_id=receipt_id,
                lineage_event_ids=event_ids,
            ))

    # Additional discovery paths are provenance events, not enrollments.
    for event in history:
        if event.get("event_type") != "TARGET_LINEAGE_RECORDED":
            continue
        details = event.get("details")
        if not isinstance(details, dict):
            findings.append(_finding(
                "TARGET_LINEAGE_DETAILS_INVALID",
                "TARGET_LINEAGE_RECORDED event must contain a details object.",
                event_id=event.get("event_id"),
            ))
            continue
        _audit_target_lineage(
            event=event,
            details=details,
            history=history,
            targets=targets,
            spine_by_id=spine_by_id,
            workspace_root=workspace_root,
            findings=findings,
        )

    for target_id, count in enrollment_counts.items():
        if count > 1:
            findings.append(_finding(
                "DUPLICATE_TARGET_ENROLLMENT",
                "The same target has more than one Quest enrollment event.",
                target_id=target_id,
                enrollment_count=count,
            ))

    enrolled_unique = set(enrolled_ids)
    unenrolled_count = len(set(targets) - enrolled_unique)

    errors = [
        finding for finding in findings
        if finding["severity"] == "ERROR"
    ]

    return {
        "quest_id": quest_id,
        "status": "ERROR" if errors else "VALID",
        "enrolled_targets": len(enrolled_unique),
        "unenrolled_targets": unenrolled_count,
        "target_registry_count": len(targets),
        "quest_event_count": len(history),
        "event_spine_event_count": len(spine),
        "findings": findings,
    }
