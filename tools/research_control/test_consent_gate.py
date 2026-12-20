"""Synthetic tests for the design-stage consent gate.

All permission records below are hypothetical test fixtures.
No real names, correspondence, or consent documents belong here.
"""

import unittest

from tools.research_control.consent_gate import (
    ALLOW,
    BLOCK,
    REVIEW,
    HISTORICAL_RECORD,
    PRIVATE_CORRESPONDENCE,
    PRIVATE_RESEARCH_PACKET,
    PUBLIC_RECORD,
    PUBLIC_WORK,
    UNKNOWN_SOURCE,
    ConsentRequest,
    PermissionEvidence,
    check_consent,
)


SCOPE = "hypothetical archive use"


def permission(
    authority="SUBJECT_CONSENT",
    status="GRANTED",
    actions=("QUOTATION",),
    scope=SCOPE,
    evidence_ref="restricted-test-ref",
    written=True,
    inspected=True,
):
    return PermissionEvidence(
        authority=authority,
        status=status,
        actions=actions,
        scope=scope,
        evidence_ref=evidence_ref,
        written=written,
        inspected=inspected,
    )


class ConsentGateTests(unittest.TestCase):

    def test_public_work_can_be_referenced_and_quoted(self):
        for action in ("REFERENCE", "QUOTATION"):
            with self.subTest(action=action):
                result = check_consent(
                    ConsentRequest(PUBLIC_WORK, action, SCOPE)
                )
                self.assertEqual(result.status, ALLOW)

    def test_public_record_can_be_cited(self):
        result = check_consent(
            ConsentRequest(PUBLIC_RECORD, "PUBLIC_CITATION", SCOPE)
        )
        self.assertEqual(result.status, ALLOW)

    def test_public_source_does_not_grant_participation(self):
        result = check_consent(
            ConsentRequest(PUBLIC_WORK, "PARTICIPATION", SCOPE)
        )
        self.assertEqual(result.status, BLOCK)

    def test_historical_record_can_be_researched_and_quoted(self):
        for action in ("PUBLIC_RESEARCH", "REFERENCE", "QUOTATION"):
            with self.subTest(action=action):
                result = check_consent(
                    ConsentRequest(HISTORICAL_RECORD, action, SCOPE)
                )
                self.assertEqual(result.status, ALLOW)

    def test_historical_record_is_not_modern_permission(self):
        result = check_consent(
            ConsentRequest(HISTORICAL_RECORD, "PARTICIPATION", SCOPE)
        )
        self.assertEqual(result.status, BLOCK)
        self.assertEqual(
            result.reason_code, "HISTORICAL_RECORD_NOT_PERMISSION"
        )

    def test_unknown_source_is_blocked(self):
        result = check_consent(
            ConsentRequest(UNKNOWN_SOURCE, "QUOTATION", SCOPE)
        )
        self.assertEqual(result.status, BLOCK)

    def test_initial_contact_requires_public_channel(self):
        result = check_consent(
            ConsentRequest(PUBLIC_WORK, "CONTACT", SCOPE)
        )
        self.assertEqual(result.status, BLOCK)
        self.assertEqual(
            result.reason_code, "CONTACT_CHANNEL_NOT_ESTABLISHED"
        )

    def test_public_contact_channel_does_not_authorize_contact(self):
        result = check_consent(
            ConsentRequest(
                UNKNOWN_SOURCE,
                "CONTACT",
                SCOPE,
                public_contact_channel=True,
            )
        )
        self.assertEqual(result.status, REVIEW)
        self.assertEqual(result.reason_code, "USER_APPROVAL_REQUIRED")

    def test_subject_permission_does_not_replace_user_action_approval(self):
        result = check_consent(
            ConsentRequest(
                UNKNOWN_SOURCE,
                "CONTACT",
                SCOPE,
                public_contact_channel=True,
                evidence=(
                    permission(status="GRANTED", actions=("CONTACT",)),
                ),
            )
        )
        self.assertEqual(result.status, REVIEW)
        self.assertEqual(result.reason_code, "USER_APPROVAL_REQUIRED")

    def test_contact_refusal_blocks_initial_contact(self):
        result = check_consent(
            ConsentRequest(
                PUBLIC_WORK,
                "CONTACT",
                SCOPE,
                public_contact_channel=True,
                evidence=(
                    permission(
                        status="REFUSED",
                        actions=("CONTACT",),
                    ),
                ),
            )
        )
        self.assertEqual(result.status, BLOCK)
        self.assertEqual(
            result.reason_code, "CONTACT_REFUSED_OR_WITHDRAWN"
        )

    def test_private_correspondence_without_permission_is_blocked(self):
        result = check_consent(
            ConsentRequest(PRIVATE_CORRESPONDENCE, "QUOTATION", SCOPE)
        )
        self.assertEqual(result.status, BLOCK)

    def test_exact_inspected_written_permission_allows_scoped_use(self):
        result = check_consent(
            ConsentRequest(
                PRIVATE_CORRESPONDENCE,
                "QUOTATION",
                SCOPE,
                evidence=(permission(),),
            )
        )
        self.assertEqual(result.status, ALLOW)
        self.assertEqual(
            result.reason_code, "SCOPED_WRITTEN_PERMISSION"
        )
        self.assertEqual(result.evidence_refs, ("restricted-test-ref",))

    def test_missing_evidence_reference_blocks_permission(self):
        result = check_consent(
            ConsentRequest(
                PRIVATE_CORRESPONDENCE,
                "QUOTATION",
                SCOPE,
                evidence=(permission(evidence_ref=""),),
            )
        )
        self.assertEqual(result.status, BLOCK)
        self.assertEqual(
            result.reason_code, "EVIDENCE_REFERENCE_REQUIRED"
        )

    def test_whitespace_only_evidence_reference_is_rejected(self):
        result = check_consent(
            ConsentRequest(
                PRIVATE_CORRESPONDENCE,
                "QUOTATION",
                SCOPE,
                evidence=(permission(evidence_ref="   "),),
            )
        )
        self.assertEqual(result.status, BLOCK)
        self.assertEqual(
            result.reason_code, "EVIDENCE_REFERENCE_REQUIRED"
        )

    def test_uninspected_permission_is_not_enough(self):
        result = check_consent(
            ConsentRequest(
                PRIVATE_CORRESPONDENCE,
                "QUOTATION",
                SCOPE,
                evidence=(permission(inspected=False),),
            )
        )
        self.assertEqual(result.status, BLOCK)
        self.assertEqual(result.reason_code, "EVIDENCE_UNVERIFIABLE")

    def test_verbal_assurance_is_not_enough(self):
        result = check_consent(
            ConsentRequest(
                PRIVATE_CORRESPONDENCE,
                "QUOTATION",
                SCOPE,
                evidence=(permission(written=False),),
            )
        )
        self.assertEqual(result.status, BLOCK)
        self.assertEqual(result.reason_code, "WRITTEN_RECORD_REQUIRED")

    def test_permission_for_different_scope_is_not_enough(self):
        result = check_consent(
            ConsentRequest(
                PRIVATE_CORRESPONDENCE,
                "QUOTATION",
                SCOPE,
                evidence=(permission(scope="different use"),),
            )
        )
        self.assertEqual(result.status, BLOCK)
        self.assertEqual(result.reason_code, "SCOPE_NOT_COVERED")

    def test_withdrawn_permission_blocks_use(self):
        result = check_consent(
            ConsentRequest(
                PRIVATE_CORRESPONDENCE,
                "QUOTATION",
                SCOPE,
                evidence=(permission(status="WITHDRAWN"),),
            )
        )
        self.assertEqual(result.status, BLOCK)
        self.assertEqual(result.reason_code, "PERMISSION_WITHDRAWN")

    def test_conflicting_permission_records_require_review(self):
        result = check_consent(
            ConsentRequest(
                PRIVATE_CORRESPONDENCE,
                "QUOTATION",
                SCOPE,
                evidence=(
                    permission(status="GRANTED"),
                    permission(status="REFUSED"),
                ),
            )
        )
        self.assertEqual(result.status, REVIEW)
        self.assertFalse(result.action_permitted)

    def test_researcher_controlled_sharing_needs_two_authorities(self):
        result = check_consent(
            ConsentRequest(
                PRIVATE_RESEARCH_PACKET,
                "SHARING",
                SCOPE,
                researcher_controlled_material=True,
                evidence=(
                    permission(actions=("SHARING",)),
                ),
            )
        )
        self.assertEqual(result.status, BLOCK)
        self.assertIn(
            "RESEARCHER_AUTHORIZATION", result.required_authorities
        )

    def test_researcher_controlled_sharing_requires_both_grants(self):
        result = check_consent(
            ConsentRequest(
                PRIVATE_RESEARCH_PACKET,
                "SHARING",
                SCOPE,
                researcher_controlled_material=True,
                evidence=(
                    permission(actions=("SHARING",)),
                    permission(
                        authority="RESEARCHER_AUTHORIZATION",
                        actions=("SHARING",),
                        evidence_ref="separate-researcher-test-ref",
                    ),
                ),
            )
        )
        self.assertEqual(result.status, ALLOW)
        self.assertEqual(
            set(result.required_authorities),
            {"SUBJECT_CONSENT", "RESEARCHER_AUTHORIZATION"},
        )


if __name__ == "__main__":
    unittest.main()
