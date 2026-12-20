"""
Design-stage consent gate.

This module checks whether a proposed use is covered by inspected,
written, action-specific permission metadata.

It does not inspect private correspondence, determine historical truth,
or write to the research event ledger. Test fixtures are hypothetical;
they are not real-world consent records.
"""

from dataclasses import dataclass
from typing import Tuple


ALLOW = "ALLOW"
BLOCK = "BLOCK"
REVIEW = "REVIEW"

PUBLIC_WORK = "PUBLIC_WORK"
PUBLIC_RECORD = "PUBLIC_RECORD"
PRIVATE_CORRESPONDENCE = "PRIVATE_CORRESPONDENCE"
PRIVATE_RESEARCH_PACKET = "PRIVATE_RESEARCH_PACKET"
UNKNOWN_SOURCE = "UNKNOWN"
HISTORICAL_RECORD = "HISTORICAL_RECORD"

PUBLIC_ACTIONS = {
    "PUBLIC_RESEARCH",
    "PUBLIC_CITATION",
    "ATTRIBUTION",
}

PRIVATE_USE_ACTIONS = {
    "REFERENCE",
    "QUOTATION",
    "REPRODUCTION",
    "SHARING",
    "PUBLICATION",
    "IMAGE_USE",
}

PERSON_PERMISSION_ACTIONS = {
    "CONTACT",
    "PARTICIPATION",
    "NAMING",
    "ENDORSEMENT",
}

RESEARCHER_AUTH_ACTIONS = {
    "SHARING",
    "REPRODUCTION",
    "PUBLICATION",
}


@dataclass(frozen=True)
class PermissionEvidence:
    """Minimal metadata about a separately retained permission record."""

    authority: str
    status: str
    actions: Tuple[str, ...]
    scope: str
    evidence_ref: str
    evidence_kind: str = "WRITTEN_PERMISSION"
    written: bool = True
    inspected: bool = True


@dataclass(frozen=True)
class ConsentRequest:
    """A proposed action against a classified source or material."""

    source_class: str
    action: str
    scope: str
    researcher_controlled_material: bool = False
    public_contact_channel: bool = False
    evidence: Tuple[PermissionEvidence, ...] = ()


@dataclass(frozen=True)
class ConsentDecision:
    status: str
    reason_code: str
    reason: str
    required_authorities: Tuple[str, ...] = ()
    evidence_refs: Tuple[str, ...] = ()

    @property
    def action_permitted(self):
        return self.status == ALLOW


def _decision(status, code, reason, authorities=(), refs=()):
    return ConsentDecision(
        status=status,
        reason_code=code,
        reason=reason,
        required_authorities=tuple(authorities),
        evidence_refs=tuple(refs),
    )


def check_consent(request: ConsentRequest) -> ConsentDecision:
    """
    Check permission metadata without inferring consent.

    Exact action and scope matches are required. REVIEW never permits
    the requested action; unresolved cases remain blocked in practice.
    """

    source = request.source_class
    action = request.action
    scope = request.scope

    if not action or not scope:
        return _decision(
            BLOCK, "REQUEST_INCOMPLETE",
            "A specific action and scope are required.",
        )

    # A public channel identifies a possible route; it does not
    # authorize an external action. Contact always requires explicit
    # user approval outside this consent gate.
    if action == "CONTACT":
        contact_records = [
            item for item in request.evidence
            if item.authority == "SUBJECT_CONSENT"
            and item.evidence_kind == "WRITTEN_PERMISSION"
            and item.written and item.inspected
            and "CONTACT" in item.actions
            and item.scope == scope
        ]
        refs = tuple(
            item.evidence_ref for item in contact_records
            if item.evidence_ref
        )

        if any(
            item.status in {"REFUSED", "WITHDRAWN"}
            for item in contact_records
        ):
            return _decision(
                BLOCK, "CONTACT_REFUSED_OR_WITHDRAWN",
                "A recorded refusal or withdrawal bars this contact.",
                ("SUBJECT_CONSENT",), refs,
            )

        if not request.public_contact_channel:
            return _decision(
                BLOCK, "CONTACT_CHANNEL_NOT_ESTABLISHED",
                "No established appropriate public contact channel is available.",
            )

        return _decision(
            REVIEW, "USER_APPROVAL_REQUIRED",
            "The public channel identifies a possible route but does not "
            "authorize contact. Explicit user approval for this specific "
            "external action is required. No contact may be made while "
            "this decision is under review.",
            ("SUBJECT_CONSENT",) if refs else (),
            refs,
        )

    # Public works and records may be researched and cited with
    # ordinary bibliographic attribution. This does not imply
    # participation, endorsement, or personal permission.
    if source in {PUBLIC_WORK, PUBLIC_RECORD}:
        if action in PUBLIC_ACTIONS | {"REFERENCE", "QUOTATION"}:
            return _decision(
                ALLOW, "PUBLIC_SOURCE_USE",
                "Public research/citation is allowed with normal "
                "source verification and attribution; this grants "
                "no participation or endorsement status.",
            )
        return _decision(
            BLOCK, "PUBLIC_SOURCE_NOT_PERSONAL_PERMISSION",
            "A public work or record does not grant personal "
            "permission for this action.",
            ("SUBJECT_CONSENT",),
        )

    # Historical wording, including colonial-era use of the word
    # consent, is never modern permission to the archive.
    if source == HISTORICAL_RECORD:
        if action in PUBLIC_ACTIONS | {"REFERENCE", "QUOTATION"}:
            return _decision(
                ALLOW, "HISTORICAL_SOURCE_RESEARCH",
                "The historical record may be researched, referenced, "
                "and quoted with appropriate source and rights checks; "
                "its historical consent language grants no modern "
                "permission.",
            )
        return _decision(
            BLOCK, "HISTORICAL_RECORD_NOT_PERMISSION",
            "A historical record cannot establish modern permission.",
            ("SUBJECT_CONSENT",),
        )

    if source == UNKNOWN_SOURCE:
        return _decision(
            BLOCK, "SOURCE_UNCLASSIFIED",
            "The source must be classified before use.",
        )

    if source not in {
        PRIVATE_CORRESPONDENCE,
        PRIVATE_RESEARCH_PACKET,
    }:
        return _decision(
            BLOCK, "INVALID_SOURCE_CLASS",
            "The source classification is not recognized.",
        )

    required = ["SUBJECT_CONSENT"]

    # Sharing, reproducing, or publishing researcher-controlled
    # correspondence or packets also requires the researcher's
    # separate authorization.
    if (
        request.researcher_controlled_material
        and action in RESEARCHER_AUTH_ACTIONS
    ):
        required.append("RESEARCHER_AUTHORIZATION")

    if action not in PRIVATE_USE_ACTIONS | PERSON_PERMISSION_ACTIONS:
        return _decision(
            BLOCK, "ACTION_UNRECOGNIZED",
            "The requested action is not recognized for private material.",
            required,
        )

    matching = [
        item for item in request.evidence
        if item.authority in required
        and item.evidence_kind == "WRITTEN_PERMISSION"
        and item.written
        and item.inspected
        and item.status in {"GRANTED", "REFUSED", "WITHDRAWN"}
        and action in item.actions
        and item.scope == scope
        and bool(item.evidence_ref and item.evidence_ref.strip())
    ]

    refs = tuple(
        item.evidence_ref for item in matching if item.evidence_ref
    )

    # Conflicting current permission records must not be resolved
    # automatically.
    for authority in required:
        authority_records = [
            item for item in matching if item.authority == authority
        ]
        statuses = {item.status for item in authority_records}
        if "GRANTED" in statuses and (
            "REFUSED" in statuses or "WITHDRAWN" in statuses
        ):
            return _decision(
                REVIEW, "CONFLICTING_PERMISSION_RECORDS",
                "Conflicting permission records require human review. "
                "The action is not permitted while unresolved.",
                required, refs,
            )

    for authority in required:
        records = [
            item for item in matching if item.authority == authority
        ]
        if not records:
            # Explain common failure modes without treating them as grants.
            candidates = [
                item for item in request.evidence
                if item.authority == authority
            ]
            if any(
                item.evidence_kind == "WRITTEN_PERMISSION"
                and item.written and item.inspected
                and item.status in {"GRANTED", "REFUSED", "WITHDRAWN"}
                and action in item.actions and item.scope == scope
                and not (item.evidence_ref and item.evidence_ref.strip())
                for item in candidates
            ):
                code = "EVIDENCE_REFERENCE_REQUIRED"
                reason = "A qualifying permission record needs a nonempty restricted evidence reference."
            elif any(not item.inspected for item in candidates):
                code = "EVIDENCE_UNVERIFIABLE"
                reason = "Permission evidence has not been inspected."
            elif any(not item.written for item in candidates):
                code = "WRITTEN_RECORD_REQUIRED"
                reason = "Verbal or informal assurance is insufficient."
            elif any(
                item.evidence_kind != "WRITTEN_PERMISSION"
                for item in candidates
            ):
                code = "NOT_PERMISSION_EVIDENCE"
                reason = (
                    "The supplied item is not a written permission record; "
                    "historical records cannot substitute for permission."
                )
            elif any(
                item.status == "WITHDRAWN" for item in candidates
            ):
                code = "PERMISSION_WITHDRAWN"
                reason = "Permission has been withdrawn."
            elif any(
                item.status == "REFUSED" for item in candidates
            ):
                code = "PERMISSION_REFUSED"
                reason = "Permission was refused."
            elif any(
                item.scope != scope or action not in item.actions
                for item in candidates
            ):
                code = "SCOPE_NOT_COVERED"
                reason = "The written permission does not cover this exact action and scope."
            else:
                code = "PERMISSION_ABSENT"
                reason = "No qualifying written permission record exists."
            return _decision(BLOCK, code, reason, required, refs)

        if not any(item.status == "GRANTED" for item in records):
            status = records[-1].status
            code = (
                "PERMISSION_WITHDRAWN"
                if status == "WITHDRAWN"
                else "PERMISSION_REFUSED"
            )
            return _decision(
                BLOCK, code,
                "The required authority has not granted current permission.",
                required, refs,
            )

    return _decision(
        ALLOW, "SCOPED_WRITTEN_PERMISSION",
        "Inspected written permission covers every required authority, "
        "the exact action, and the exact scope.",
        required, refs,
    )
