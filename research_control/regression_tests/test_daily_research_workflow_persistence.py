#!/usr/bin/env python3
"""Static check that scheduled research outputs are staged for review."""

from __future__ import annotations

from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "daily-research-sweep.yml"

# This test covers research_queue outputs. Orchestration also writes shared
# agents/ snapshots, but this workflow does not include them in its PR
# allowlist, and this test makes no persistence claim for those snapshots.
REQUIRED_STAGED_OUTPUTS = (
    "research_queue/daily_sweep/2099-01-01.jsonl",
    "research_queue/daily_sweep/2099-01-01.summary.json",
    "research_queue/agent_runs/2099-01-01/explorer.md",
    "research_queue/agent_runs/2099-01-01/deferred_leads.json",
    "research_queue/agent_runs/2099-01-01/run_summary.json",
    "research_queue/finding_runs/2099-01-01/sample-finding/run_manifest.json",
    "research_queue/finding_runs/2099-01-01/sample-finding/01_archivist.md",
    "research_queue/document_ecology/2099-01-01.json",
    "research_queue/document_ecology/2099-01-01.md",
    "research_queue/SEARCH_TARGETS.yml",
    "research_queue/research_events.jsonl",
)


def workflow_staging_paths() -> list[str]:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["sweep"]["steps"]
    pull_request_steps = [
        step
        for step in steps
        if isinstance(step.get("uses"), str)
        and step["uses"].startswith(
            "peter-evans/create-pull-request@"
        )
    ]
    assert len(pull_request_steps) == 1, (
        "expected exactly one peter-evans/create-pull-request step, "
        f"found {len(pull_request_steps)}"
    )
    pull_request_step = pull_request_steps[0]
    return [
        line.strip()
        for line in pull_request_step["with"]["add-paths"].splitlines()
        if line.strip()
    ]


def is_staged(path: str, staging_paths: list[str]) -> bool:
    for pattern in staging_paths:
        if pattern.endswith("/**"):
            if path.startswith(pattern[:-2]):
                return True
        elif "*" not in pattern and path == pattern:
            return True
    return False


def test_is_staged_supports_only_exact_and_directory_patterns() -> None:
    assert is_staged(
        "research_queue/daily_sweep/2026-10-28.jsonl",
        ["research_queue/daily_sweep/2026-10-28.jsonl"],
    )
    assert is_staged(
        "research_queue/finding_runs/2026-10-28/item/run_manifest.json",
        ["research_queue/finding_runs/**"],
    )
    assert not is_staged(
        "research_queue/agent_runs/2026-10-28/report.md",
        ["research_queue/finding_runs/**"],
    )
    assert not is_staged(
        "research_queue/agent_runs/2026-10-28/report.md",
        ["research_queue/agent_runs/*.md"],
    )


def test_daily_research_workflow_stages_generated_outputs() -> None:
    staging_paths = workflow_staging_paths()
    missing_outputs = [
        path
        for path in REQUIRED_STAGED_OUTPUTS
        if not is_staged(path, staging_paths)
    ]

    assert not missing_outputs, (
        "daily research PR staging omits generated output paths: "
        + ", ".join(missing_outputs)
    )


def main() -> None:
    test_is_staged_supports_only_exact_and_directory_patterns()
    test_daily_research_workflow_stages_generated_outputs()
    print("DAILY RESEARCH WORKFLOW PERSISTENCE: PASS")


if __name__ == "__main__":
    main()