"""Regression tests for lossless, retry-safe discovery ingestion."""

import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
DAILY_DIR = ROOT / "tools" / "daily_research"
CONTROL_DIR = ROOT / "tools" / "research_control"

for directory in (DAILY_DIR, CONTROL_DIR):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import ingest_discovery_runs as ingest


def read_jsonl(path):
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def read_targets(path):
    if not path.exists():
        return []
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get(
        "targets", []
    )


def record(
    *,
    run_id="run-1",
    plan_id="network-trace:test-family:test query",
    query="test query",
    status="FOUND",
    results=None,
    source_results=None,
    planner="network_trace",
):
    return {
        "planner": planner,
        "run_id": run_id,
        "plan_id": plan_id,
        "family": "test-family",
        "query": query,
        "status": status,
        "source_results": source_results or {},
        "results": results or [],
        "human_review_required": True,
        "evidence_status": "NOT_VERIFIED",
        "evidence_promotion_performed": False,
    }


def hit(
    *,
    source="internet_archive",
    record_id="sample_record_001",
    url="https://archive.org/details/sample_record_001",
    title="A misleading Greene-family search hit",
):
    return {
        "source": source,
        "record_id": record_id,
        "url": url,
        "title": title,
        "creator": None,
        "date": None,
        "description": "Synthetic fixture; not historical evidence.",
    }


def paths(tmp_path):
    return {
        "ledger_file": tmp_path / "discovery-ledger.jsonl",
        "target_file": tmp_path / "SEARCH_TARGETS.yml",
        "event_file": tmp_path / "events.jsonl",
    }


def ingest_one(item, files):
    return ingest.ingest_records(
        [item],
        ledger_file=files["ledger_file"],
        target_file=files["target_file"],
        event_file=files["event_file"],
    )


def test_observations_preserve_no_results_errors_and_dry_runs(tmp_path):
    files = paths(tmp_path)
    items = [
        record(
            run_id="run-no-results",
            plan_id="plan-no-results",
            status="NO_RESULTS",
            source_results={
                "internet_archive": {
                    "status": "NO_RESULTS",
                    "results": [],
                }
            },
        ),
        record(
            run_id="run-error",
            plan_id="plan-error",
            status="ERROR",
            source_results={
                "library_of_congress": {
                    "status": "ERROR",
                    "error": "synthetic timeout",
                    "results": [],
                }
            },
        ),
        record(
            run_id="run-dry",
            plan_id="plan-dry",
            status="DRY_RUN",
            results=[hit(record_id="dry_only")],
        ),
    ]

    for item in items:
        ingest_one(item, files)

    rows = read_jsonl(files["ledger_file"])
    observations = [row for row in rows if row["row_type"] == "observation"]

    assert len(observations) == 3
    by_status = {row["status"]: row for row in observations}
    assert set(by_status) >= {"NO_RESULTS", "ERROR", "DRY_RUN"}

    error_observation = by_status["ERROR"]
    assert "synthetic timeout" in json.dumps(error_observation)

    # Empty results, errors, and dry runs must not generate targets.
    assert read_targets(files["target_file"]) == []


def test_distinct_queries_link_to_one_target_and_retries_are_idempotent(
    tmp_path,
):
    files = paths(tmp_path)
    shared_hit = hit()

    first = record(
        run_id="run-a",
        plan_id="plan-a",
        query='"John Greene" cemetery',
        results=[shared_hit],
    )
    second = record(
        run_id="run-b",
        plan_id="plan-b",
        query='"Greene family" gravestone',
        results=[shared_hit],
    )

    ingest_one(first, files)
    ingest_one(second, files)

    rows_before_retry = read_jsonl(files["ledger_file"])
    observations_before_retry = [
        row for row in rows_before_retry if row["row_type"] == "observation"
    ]
    links_before_retry = [
        row for row in rows_before_retry if row["row_type"] == "target_link"
    ]

    assert len(observations_before_retry) == 2
    assert {row["query"] for row in observations_before_retry} == {
        '"John Greene" cemetery',
        '"Greene family" gravestone',
    }
    observations_by_run = {
        row["run_id"]: row for row in observations_before_retry
    }
    assert set(observations_by_run) == {"run-a", "run-b"}
    assert (
        observations_by_run["run-a"]["observation_id"]
        != observations_by_run["run-b"]["observation_id"]
    )
    assert observations_by_run["run-a"]["query"] == first["query"]
    assert observations_by_run["run-b"]["query"] == second["query"]

    assert len(links_before_retry) == 2
    links_by_run = {row["run_id"]: row for row in links_before_retry}
    assert set(links_by_run) == {"run-a", "run-b"}
    for run_id, item in (("run-a", first), ("run-b", second)):
        link = links_by_run[run_id]
        assert link["observation_id"] == observations_by_run[run_id][
            "observation_id"
        ]
        assert link["query"] == item["query"]
        assert link["title"] == shared_hit["title"]
        assert link["record_id"] == shared_hit["record_id"]
        assert link["url"] == shared_hit["url"]

    assert len({row["target_id"] for row in links_before_retry}) == 1
    targets_before_retry = read_targets(files["target_file"])
    assert len(targets_before_retry) == 1
    events_before_retry = read_jsonl(files["event_file"])

    # Exact replay must leave every temporary persistence layer unchanged.
    ingest_one(first, files)
    ingest_one(second, files)

    rows_after_retry = read_jsonl(files["ledger_file"])
    assert len(rows_after_retry) == len(rows_before_retry)
    observations_after_retry = [
        row for row in rows_after_retry if row["row_type"] == "observation"
    ]
    links_after_retry = [
        row for row in rows_after_retry if row["row_type"] == "target_link"
    ]
    assert observations_after_retry == observations_before_retry
    assert links_after_retry == links_before_retry
    assert read_targets(files["target_file"]) == targets_before_retry
    assert read_jsonl(files["event_file"]) == events_before_retry

    target = targets_before_retry[0]
    assert target["status"] == "READY_SHADOW"
    assert target["source_identifier"] == (
        "internet_archive:sample_record_001"
    )
    assert target["person_slots"] == []
    assert target["record_families"] == []


def test_changed_payload_replay_creates_immutable_version(tmp_path):
    files = paths(tmp_path)

    def snapshot_ledgers():
        return {
            key: path.read_bytes() if path.exists() else None
            for key, path in files.items()
        }

    original = record(
        run_id="changed-payload-run",
        plan_id="changed-payload-plan",
        query='"Greene family" account',
        status="FOUND",
        results=[hit(title="Original catalog payload")],
    )
    original["source_results"] = {
        "internet_archive": {
            "status": "FOUND",
            "results": original["results"],
        }
    }
    original["cautions"] = ["Original source context"]
    changed_title = "Changed catalog payload"
    changed = record(
        run_id="changed-payload-run",
        plan_id="changed-payload-plan",
        query='"Greene family" account',
        status="FOUND",
        results=[hit(title=changed_title)],
    )
    changed["source_results"] = {
        "internet_archive": {
            "status": "FOUND",
            "results": changed["results"],
        },
        "library_of_congress": {
            "status": "ERROR",
            "error": "synthetic changed-payload timeout",
            "results": [],
        },
    }
    changed["cautions"] = ["Changed source context"]

    ingest_one(original, files)
    state_after_a = snapshot_ledgers()
    original_rows = read_jsonl(files["ledger_file"])
    original_observation = next(
        row for row in original_rows if row["row_type"] == "observation"
    )
    original_target = read_targets(files["target_file"])[0]
    original_events = read_jsonl(files["event_file"])

    before_plan = {
        key: path.read_bytes() if path.exists() else None
        for key, path in files.items()
    }
    plan = ingest.plan_records(
        [changed],
        ledger_file=files["ledger_file"],
        target_file=files["target_file"],
        event_file=files["event_file"],
    )
    after_plan = {
        key: path.read_bytes() if path.exists() else None
        for key, path in files.items()
    }
    assert after_plan == before_plan
    assert plan["observations_to_add"] == 0
    assert plan["observation_versions_to_add"] == 1
    assert plan["target_links_to_add"] == 1
    assert plan["existing_targets"] == 1
    assert plan["new_targets"] == 0

    report = ingest_one(changed, files)
    state_after_b = snapshot_ledgers()
    assert report["observations_added"] == 0
    assert report["observation_versions_added"] == 1
    assert report["target_links_added"] == 1
    assert report["evidence_promotion_performed"] is False
    assert report["search_execution_performed"] is False

    rows_after_change = read_jsonl(files["ledger_file"])
    observations = [
        row for row in rows_after_change if row["row_type"] == "observation"
    ]
    versions = [
        row
        for row in rows_after_change
        if row["row_type"] == "observation_version"
    ]
    assert observations == [original_observation]
    assert len(versions) == 1
    version = versions[0]
    assert version["row_id"].startswith("OBSV-")
    assert version["observation_id"] == original_observation["observation_id"]
    assert version["version_of"] == original_observation["observation_id"]
    assert version["observation_version_id"] == version["row_id"]
    assert version["payload_digest"] != original_observation["payload_digest"]
    assert version["input_record"] == changed
    assert version["results"][0]["title"] == changed_title
    assert version["source_results"]["library_of_congress"]["error"] == (
        "synthetic changed-payload timeout"
    )
    assert version["input_record"]["cautions"] == ["Changed source context"]
    assert version["evidence_status"] == "NOT_VERIFIED"
    assert version["human_review_required"] is True
    assert version["evidence_promotion_performed"] is False

    links = [
        row for row in rows_after_change if row["row_type"] == "target_link"
    ]
    assert len(links) == 2
    links_by_version = {row["observation_version_id"]: row for row in links}
    assert links_by_version[original_observation["observation_id"]]["title"] == (
        "Original catalog payload"
    )
    assert links_by_version[version["row_id"]]["title"] == changed_title
    assert (
        links_by_version[original_observation["observation_id"]]["result_digest"]
        != links_by_version[version["row_id"]]["result_digest"]
    )
    assert all(row["target_id"] == original_target["target_id"] for row in links)
    assert len(read_targets(files["target_file"])) == 1
    assert read_jsonl(files["event_file"]) == original_events

    ingest_one(original, files)
    state_after_a_replay = snapshot_ledgers()
    assert state_after_a_replay == state_after_b

    ingest_one(changed, files)
    state_after_b_replay = snapshot_ledgers()
    assert state_after_b_replay == state_after_b

    assert state_after_a != state_after_b


def test_legacy_observation_and_link_rows_remain_unchanged(tmp_path):
    files = paths(tmp_path)
    original = record(
        run_id="legacy-run",
        plan_id="legacy-plan",
        query='"Greene family" account',
        results=[hit(title="Legacy catalog payload")],
    )

    ingest_one(original, files)
    generated_rows = read_jsonl(files["ledger_file"])
    observation = next(
        row for row in generated_rows if row["row_type"] == "observation"
    )
    link = next(
        row for row in generated_rows if row["row_type"] == "target_link"
    )

    legacy_observation = dict(observation)
    legacy_observation.pop("payload_digest")
    legacy_observation.pop("observation_version_id")

    legacy_link = dict(link)
    legacy_link.pop("observation_version_id")
    legacy_link.pop("result_digest")
    legacy_link["row_id"] = ingest._stable_id(
        "LINK-",
        {
            "observation_id": observation["observation_id"],
            "source_identifier": link["source_identifier"],
            "target_id": link["target_id"],
        },
    )
    files["ledger_file"].write_text(
        "\n".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True)
            for row in (legacy_observation, legacy_link)
        )
        + "\n",
        encoding="utf-8",
    )

    legacy_rows_before = read_jsonl(files["ledger_file"])
    target_before = read_targets(files["target_file"])
    events_before = read_jsonl(files["event_file"])
    report = ingest_one(original, files)

    assert report["observations_added"] == 0
    assert report["observation_versions_added"] == 0
    assert read_jsonl(files["ledger_file"]) == legacy_rows_before
    assert read_targets(files["target_file"]) == target_before
    assert read_jsonl(files["event_file"]) == events_before


def test_record_id_is_namespaced_and_url_is_fallback(tmp_path):
    files = paths(tmp_path)
    ingest_one(
        record(
            plan_id="record-id-plan",
            results=[
                hit(
                    source="library_of_congress",
                    record_id="https://www.loc.gov/item/abc123/",
                    url="https://www.loc.gov/item/abc123/",
                )
            ],
        ),
        files,
    )
    ingest_one(
        record(
            plan_id="url-only-plan",
            results=[
                hit(
                    source="internet_archive",
                    record_id=None,
                    url="https://archive.org/details/url_only_item",
                    title="URL-only catalog result",
                )
            ],
        ),
        files,
    )

    targets = read_targets(files["target_file"])
    identifiers = {target["source_identifier"] for target in targets}

    assert "library_of_congress:https://www.loc.gov/item/abc123/" in identifiers
    assert (
        "internet_archive:https://archive.org/details/url_only_item"
        in identifiers
    )


def test_title_only_hit_is_preserved_without_creating_a_target(tmp_path):
    files = paths(tmp_path)
    item = record(
        plan_id="title-only-plan",
        results=[
            hit(
                source="internet_archive",
                record_id=None,
                url=None,
                title="Greene family manuscript",
            )
        ],
    )

    ingest_one(item, files)

    rows = read_jsonl(files["ledger_file"])
    observations = [row for row in rows if row["row_type"] == "observation"]

    assert len(observations) == 1
    assert "Greene family manuscript" in json.dumps(observations[0])
    assert not [row for row in rows if row["row_type"] == "target_link"]
    assert read_targets(files["target_file"]) == []


def test_retry_repairs_missing_link_after_target_creation(tmp_path, monkeypatch):
    files = paths(tmp_path)
    item = record(
        plan_id="interrupted-plan",
        results=[hit(record_id="interrupted_record")],
    )

    original_append = ingest._append_row
    failed_once = {"value": False}

    def fail_first_link(path, row):
        if row.get("row_type") == "target_link" and not failed_once["value"]:
            failed_once["value"] = True
            raise OSError("synthetic interruption before link append")
        return original_append(path, row)

    monkeypatch.setattr(ingest, "_append_row", fail_first_link)

    with pytest.raises(OSError, match="synthetic interruption"):
        ingest_one(item, files)

    # The observation and target survive; the missing link is recoverable.
    assert len(read_targets(files["target_file"])) == 1
    assert not [
        row for row in read_jsonl(files["ledger_file"])
        if row["row_type"] == "target_link"
    ]

    monkeypatch.setattr(ingest, "_append_row", original_append)
    ingest_one(item, files)

    rows = read_jsonl(files["ledger_file"])
    observations = [row for row in rows if row["row_type"] == "observation"]
    links = [row for row in rows if row["row_type"] == "target_link"]

    assert len(observations) == 1
    assert len(links) == 1
    assert links[0]["target_id"] == read_targets(files["target_file"])[0][
        "target_id"
    ]
    assert len(read_targets(files["target_file"])) == 1


def test_partial_source_failure_does_not_discard_catalog_hits(tmp_path):
    files = paths(tmp_path)
    item = record(
        status="PARTIAL",
        plan_id="partial-plan",
        source_results={
            "internet_archive": {
                "status": "FOUND",
                "results": [hit()],
            },
            "library_of_congress": {
                "status": "ERROR",
                "error": "synthetic unavailable response",
                "results": [],
            },
        },
        results=[hit()],
    )

    ingest_one(item, files)

    rows = read_jsonl(files["ledger_file"])
    observation = next(row for row in rows if row["row_type"] == "observation")

    assert observation["status"] == "PARTIAL"
    assert "synthetic unavailable response" in json.dumps(observation)
    assert len(read_targets(files["target_file"])) == 1


def test_plan_records_is_read_only_and_does_not_create_targets(tmp_path):
    files = paths(tmp_path)
    item = record(
        status="PARTIAL",
        plan_id="report-only-plan",
        results=[hit(record_id="report_only_hit")],
        source_results={
            "internet_archive": {
                "status": "FOUND",
                "results": [hit(record_id="report_only_hit")],
            },
            "library_of_congress": {
                "status": "ERROR",
                "error": "synthetic 503",
                "results": [],
            },
        },
    )

    before = {
        key: path.read_bytes() if path.exists() else None
        for key, path in files.items()
    }

    report = ingest.plan_records(
        [item],
        ledger_file=files["ledger_file"],
        target_file=files["target_file"],
        event_file=files["event_file"],
    )

    after = {
        key: path.read_bytes() if path.exists() else None
        for key, path in files.items()
    }

    assert after == before
    assert report["records_received"] == 1
    assert report["evidence_promotion_performed"] is False
    assert report["search_execution_performed"] is False
    assert report["observations_to_add"] == 1
    assert report["source_errors"] == 1
    assert report["candidate_hits"] == 1
    assert report["candidate_target_links"] == 1


def test_plan_preserves_separate_queries_for_same_catalog_hit(tmp_path):
    files = paths(tmp_path)
    shared_hit = hit(record_id="shared_catalog_item")

    items = [
        record(
            run_id="report-a",
            plan_id="report-plan-a",
            query='"John Greene" cemetery',
            results=[shared_hit],
        ),
        record(
            run_id="report-b",
            plan_id="report-plan-b",
            query='"Greene family" gravestone',
            results=[shared_hit],
        ),
    ]

    report = ingest.plan_records(
        items,
        ledger_file=files["ledger_file"],
        target_file=files["target_file"],
        event_file=files["event_file"],
    )

    assert report["observations_to_add"] == 2
    assert report["candidate_hits"] == 2
    assert report["distinct_candidate_targets"] == 1
    assert not files["ledger_file"].exists()
    assert not files["target_file"].exists()
    assert not files["event_file"].exists()


def test_plan_records_versions_repeated_payloads_in_batch(tmp_path):
    files = paths(tmp_path)
    payload_a = record(
        run_id="batch-run",
        plan_id="batch-plan",
        query='"Greene family" account',
        status="FOUND",
        results=[hit(record_id="batch-shared-item", title="Payload A")],
    )
    payload_b = record(
        run_id="batch-run",
        plan_id="batch-plan",
        query='"Greene family" account',
        status="FOUND",
        results=[hit(record_id="batch-shared-item", title="Payload B")],
    )
    before = {
        key: path.read_bytes() if path.exists() else None
        for key, path in files.items()
    }

    report = ingest.plan_records(
        [payload_a, payload_b, payload_a, payload_b],
        ledger_file=files["ledger_file"],
        target_file=files["target_file"],
        event_file=files["event_file"],
    )

    after = {
        key: path.read_bytes() if path.exists() else None
        for key, path in files.items()
    }
    assert after == before
    assert report["records_received"] == 4
    assert report["observations_to_add"] == 1
    assert report["observation_versions_to_add"] == 1
    assert report["observations_already_present"] == 0
    assert report["candidate_hits"] == 4
    assert report["distinct_candidate_targets"] == 1
    assert report["candidate_target_links"] == 2
    assert report["target_links_to_add"] == 2
    assert report["target_links_already_present"] == 0
    assert report["existing_targets"] == 0
    assert report["new_targets"] == 1
    assert report["source_errors"] == 0
    assert report["evidence_promotion_performed"] is False
    assert report["search_execution_performed"] is False
    assert report["files_modified"] is False
    assert report["plan_only"] is True


def test_plan_marks_existing_observations_and_targets(tmp_path):
    files = paths(tmp_path)
    item = record(results=[hit()])

    ingest_one(item, files)

    report = ingest.plan_records(
        [item],
        ledger_file=files["ledger_file"],
        target_file=files["target_file"],
        event_file=files["event_file"],
    )

    assert report["observations_to_add"] == 0
    assert report["candidate_hits"] == 1
    assert report["distinct_candidate_targets"] == 1
    assert report["existing_targets"] == 1
    assert report["new_targets"] == 0


def test_cli_defaults_to_read_only_report(tmp_path, capsys):
    import json

    files = paths(tmp_path)
    input_file = tmp_path / "saved-run.jsonl"
    item = record(results=[hit(record_id="cli_read_only_hit")])
    input_file.write_text(json.dumps(item) + "\n", encoding="utf-8")

    before = {
        key: path.read_bytes() if path.exists() else None
        for key, path in files.items()
    }

    ingest.main([
        str(input_file),
        "--ledger", str(files["ledger_file"]),
        "--targets", str(files["target_file"]),
        "--events", str(files["event_file"]),
    ])

    report = json.loads(capsys.readouterr().out)
    after = {
        key: path.read_bytes() if path.exists() else None
        for key, path in files.items()
    }

    assert after == before
    assert report["plan_only"] is True
    assert report["files_modified"] is False
    assert report["candidate_hits"] == 1


def test_cli_writes_only_with_explicit_apply(tmp_path, capsys):
    import json

    files = paths(tmp_path)
    input_file = tmp_path / "saved-run.jsonl"
    item = record(results=[hit(record_id="cli_apply_hit")])
    input_file.write_text(json.dumps(item) + "\n", encoding="utf-8")

    ingest.main([
        str(input_file),
        "--ledger", str(files["ledger_file"]),
        "--targets", str(files["target_file"]),
        "--events", str(files["event_file"]),
        "--apply",
    ])

    report = json.loads(capsys.readouterr().out)
    assert report["evidence_promotion_performed"] is False
    assert report["search_execution_performed"] is False
    assert report["observations_added"] == 1
    assert report["targets_created"] == 1
    assert files["ledger_file"].exists()
    assert files["target_file"].exists()
    assert files["event_file"].exists()
