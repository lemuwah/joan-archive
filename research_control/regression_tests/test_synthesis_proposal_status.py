"""New legacy-page proposals remain unresolved and non-promotable."""

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools/synthesis_workflow/synthesize_legacy_pages.py"

spec = importlib.util.spec_from_file_location("synthesis_proposal_status", SCRIPT)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Cannot load synthesis script: {SCRIPT}")

synthesis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(synthesis)


def test_new_proposal_is_unresolved_and_non_promotable(tmp_path):
    people = tmp_path / "people"
    people.mkdir()
    page = people / "sample.md"
    page.write_text("# Sample legacy page\n", encoding="utf-8")

    synthesis.ROOT = tmp_path
    observation, proposal = synthesis.page_record(page)

    assert observation["legacy_preserved"] is True
    assert proposal["status"] == "UNRESOLVED"
    assert proposal["proposed_action"] == "RETAIN_AS_LEGACY_NOTE"
    assert proposal["promotion_allowed"] is False
    assert proposal["human_disposition"] is None
