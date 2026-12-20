"""Synthetic regression tests for publication safety policy."""

import unittest

from tools.research_control.publication_safety_assessments import (
    _derive_outcome,
)


EVID = "EVID-000001"

EVIDENCE = {
    EVID: {
        "evidence_id": EVID,
        "source_status": "READ",
        "literal_observation": "Synthetic test evidence only.",
    }
}


def make_record(
    rights_status,
    *,
    rights_refs=None,
    flags=None,
    sensitivity_refs=None,
    source_class="PUBLIC_RECORD",
):
    return {
        "source_class": source_class,
        "rights_status": rights_status,
        "rights_evidence_refs": rights_refs or [],
        "sensitivity_flags": flags or ["NONE"],
        "sensitivity_basis_refs": sensitivity_refs or [],
        "source_refs": [EVID],
        "field_assessments": [
            {
                "field": "interpretation.summary",
                "outcome": "SAFE",
                "reason": "Synthetic test assessment.",
                "evidence_refs": [EVID],
            }
        ],
    }


class PublicationSafetyPolicyTests(unittest.TestCase):

    def test_clear_for_scope_requires_human_review(self):
        record = make_record(
            "CLEAR_FOR_SCOPE",
            rights_refs=[EVID],
        )
        self.assertEqual(
            _derive_outcome(record, EVIDENCE),
            "HUMAN_REVIEW_REQUIRED",
        )

    def test_not_applicable_without_basis_requires_review(self):
        record = make_record("NOT_APPLICABLE")
        self.assertEqual(
            _derive_outcome(record, EVIDENCE),
            "HUMAN_REVIEW_REQUIRED",
        )

    def test_generic_read_evidence_does_not_establish_rights_basis(self):
        record = make_record(
            "NOT_APPLICABLE",
            rights_refs=[EVID],
        )
        self.assertEqual(
            _derive_outcome(record, EVIDENCE),
            "HUMAN_REVIEW_REQUIRED",
        )

    def test_indigenous_community_knowledge_requires_review(self):
        record = make_record(
            "NOT_APPLICABLE",
            rights_refs=[EVID],
            flags=["INDIGENOUS_COMMUNITY_KNOWLEDGE"],
            sensitivity_refs=[EVID],
        )
        self.assertEqual(
            _derive_outcome(record, EVIDENCE),
            "HUMAN_REVIEW_REQUIRED",
        )

    def test_private_correspondence_is_withheld(self):
        record = make_record(
            "NOT_APPLICABLE",
            source_class="PRIVATE_CORRESPONDENCE",
        )
        self.assertEqual(
            _derive_outcome(record, EVIDENCE),
            "WITHHELD",
        )


    def test_source_evidence_must_belong_to_interpretation(self):
        from tools.research_control.publication_safety_assessments import (
            _validate_interpretation_evidence_links,
        )

        record = make_record("NOT_APPLICABLE")
        interpretation = {"evidence_refs": []}

        with self.assertRaisesRegex(ValueError, "not linked"):
            _validate_interpretation_evidence_links(
                record, interpretation
            )

    def test_field_evidence_must_belong_to_interpretation(self):
        from tools.research_control.publication_safety_assessments import (
            _validate_interpretation_evidence_links,
        )

        record = make_record("NOT_APPLICABLE")
        record["source_refs"] = []
        interpretation = {"evidence_refs": []}

        with self.assertRaisesRegex(ValueError, "not linked"):
            _validate_interpretation_evidence_links(
                record, interpretation
            )

    def test_linked_source_and_field_evidence_are_accepted(self):
        from tools.research_control.publication_safety_assessments import (
            _validate_interpretation_evidence_links,
        )

        record = make_record("NOT_APPLICABLE")
        interpretation = {"evidence_refs": [EVID]}

        _validate_interpretation_evidence_links(record, interpretation)

    def test_rights_and_sensitivity_references_are_separate(self):
        from tools.research_control.publication_safety_assessments import (
            _validate_interpretation_evidence_links,
        )

        record = make_record(
            "NOT_APPLICABLE",
            rights_refs=["EVID-000002"],
            flags=["OTHER"],
            sensitivity_refs=["EVID-000003"],
        )
        interpretation = {"evidence_refs": [EVID]}

        _validate_interpretation_evidence_links(record, interpretation)


if __name__ == "__main__":
    unittest.main()
