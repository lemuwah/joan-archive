
import hashlib
import json
from pathlib import Path

import pytest

from tools.multi_agent_daily import orchestrate


def make_artifact(tmp_path: Path) -> tuple[Path, dict, dict]:
    original = {
        "title": "Synthetic archival result",
        "record_id": "SYNTH-001",
        "url": "https://example.invalid/SYNTH-001",
        "description": "A synthetic description for recovery testing.",
    }

    artifact = {
        "event_id": "EVT-0123456789ab",
        "result_status": "PARTIAL",
        "source_results": {
            "internet_archive": {
                "results": [original],
                "error": None,
            },
            "loc": {
                "results": [],
                "error": "Synthetic connection failure",
            },
        },
    }

    artifact_path = tmp_path / "executor-result.json"
    artifact_bytes = (
        json.dumps(artifact, sort_keys=True).encode("utf-8")
    )
    artifact_path.write_bytes(artifact_bytes)

    reference = {
        "source_kind": "EXECUTOR_RESULT_ARTIFACT",
        "artifact_path": str(artifact_path),
        "artifact_sha256": hashlib.sha256(artifact_bytes).hexdigest(),
        "source_name": "internet_archive",
        "result_index": 0,
        "execution_event_id": artifact["event_id"],
    }

    lead = {
        "result": {
            "title": original["title"],
            "record_id": original["record_id"],
            "url": original["url"],
        },
        "source_reference": reference,
    }

    return artifact_path, lead, original


def test_recovers_executor_result_from_verified_artifact(tmp_path):
    _, lead, original = make_artifact(tmp_path)

    recovered = orchestrate.recover_deferred_result(lead)

    assert recovered == original


def test_rejects_modified_executor_artifact(tmp_path):
    artifact_path, lead, _ = make_artifact(tmp_path)
    artifact_path.write_text(
        artifact_path.read_text(encoding="utf-8") + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="hash mismatch"):
        orchestrate.recover_deferred_result(lead)


def test_rejects_missing_executor_artifact(tmp_path):
    artifact_path, lead, _ = make_artifact(tmp_path)
    artifact_path.unlink()

    with pytest.raises(FileNotFoundError, match="missing"):
        orchestrate.recover_deferred_result(lead)


def test_rejects_missing_source_name(tmp_path):
    _, lead, _ = make_artifact(tmp_path)
    lead["source_reference"]["source_name"] = "missing_source"

    with pytest.raises(ValueError, match="source name"):
        orchestrate.recover_deferred_result(lead)


def test_rejects_invalid_result_index(tmp_path):
    _, lead, _ = make_artifact(tmp_path)
    lead["source_reference"]["result_index"] = 5

    with pytest.raises(ValueError, match="result index"):
        orchestrate.recover_deferred_result(lead)


def test_rejects_mismatched_execution_event(tmp_path):
    _, lead, _ = make_artifact(tmp_path)
    lead["source_reference"]["execution_event_id"] = "EVT-ffffffffffff"

    with pytest.raises(ValueError, match="event ID mismatch"):
        orchestrate.recover_deferred_result(lead)


def test_rejects_compact_lead_that_does_not_match_source(tmp_path):
    _, lead, _ = make_artifact(tmp_path)
    lead["result"]["record_id"] = "A-DIFFERENT-RECORD"

    with pytest.raises(ValueError, match="does not match"):
        orchestrate.recover_deferred_result(lead)
def test_rejects_recovery_from_failed_source(tmp_path):
    _, lead, _ = make_artifact(tmp_path)
    lead["source_reference"]["source_name"] = "loc"

    with pytest.raises(ValueError, match="failed source"):
        orchestrate.recover_deferred_result(lead)