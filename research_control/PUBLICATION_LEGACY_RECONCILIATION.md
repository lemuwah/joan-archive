# Legacy Publication System Reconciliation

**Status:** APPROVED DESIGN DECISION — IMPLEMENTATION PENDING  
**Governing contract:** `PUBLIC_PROJECTION_CONTRACT.md`  
**Scope:** Legacy publication classifications, transitions, safety outcomes, and their replacement by policy-driven projection decisions.

## 1. Purpose

Reconcile the legacy publication-decision system with the approved Public Projection Contract without losing historical records, privacy safeguards, provenance, or auditability.

This record documents intended behavior. It does not itself authorize code changes, public publication, or automation activation.

## 2. Governing decision

The legacy publication classification system is not the governing publication policy.

New publication decisions must follow the five outcomes in the Public Projection Contract:

- `ELIGIBLE`
- `ELIGIBLE_WITH_LIMITS`
- `AUTHORITY_REQUIRED`
- `BLOCKED`
- `NOT_READY`

Stewie independently evaluates ordinary publication eligibility under the governing rules. Individual human approval is not a universal prerequisite.

Stewie cannot grant consent, legal permission, rights-holder authorization, or Indigenous/community authority on behalf of another person or community.

## 3. Legacy classifications

### AUTO_PUBLIC — retire as publication authorization

`AUTO_PUBLIC` must not authorize a new publication decision.

The legacy implementation allows it to pass `is_currently_publishable()` without a separate authorization decision. This conflicts with the new policy-driven publication model.

Existing historical events must remain intact and auditable. They must not be silently rewritten.

### HUMAN_REVIEW_REQUIRED — retire as universal publication gate

This classification must not remain the default pathway for ordinary publication.

Its former uses must be separated by actual reason:

- Missing policy or provenance information: `NOT_READY`.
- Specific required rights-holder or community authority: `AUTHORITY_REQUIRED`.
- Binding privacy, legal, consent, access, or rights restriction: `BLOCKED`.
- Otherwise eligible material: evaluate under the new policy without a blanket approval requirement.

Genuine human source verification remains a distinct activity. It must not be confused with publication approval.

### APPROVED_FOR_PUBLICATION — reconcile, do not automatically carry forward

This legacy classification must not automatically authorize publication under the new contract.

Historical approval events and their provenance remain preserved.

New decisions must be evaluated against current evidence, current content scope, current policy, and the applicable publication safeguards. A previous approval does not override a later restriction or changed policy.

### WITHHELD — preserve protection, replace generic meaning

The protective intent remains.

The new system must identify the actual reason and apply the appropriate outcome:

- `BLOCKED` for a binding restriction.
- `AUTHORITY_REQUIRED` for a specific external authority requirement.
- `NOT_READY` when necessary information is missing.

Do not map every legacy withheld decision to the same new outcome without examining its reason.

### WITHDRAWN — preserve append-only lifecycle protection

Withdrawal remains a distinct lifecycle action.

A withdrawn public projection must cease being displayed, while its decision history and audit record remain preserved internally.

A withdrawn decision must not be silently reactivated. A fresh assessment requires a new decision identity and current eligibility evaluation.

## 4. Safety assessment is not publication authorization

The following questions remain separate:

1. What does the historical evidence establish?
2. Are there privacy, sensitivity, rights, access, or authority barriers?
3. Is the proposed publication action permitted?
4. What publication outcome applies?

`AUTO_SAFE`, if retained as an internal safety-assessment value, must never independently authorize publication.

The current safety module's `AUTO_SAFE` path is unreachable under its existing rights-status branches. This is not to be repaired by weakening the fail-closed safeguards.

The earlier requirement for structured rights assessment remains unresolved. Ordinary evidence-event references do not, by themselves, establish publication permission.

## 5. Privacy and sensitive information

The following safeguards must survive reconciliation:

- Living-person privacy.
- Identifiable-descendant privacy.
- Private and sensitive personal information.
- Restricted sources and access conditions.
- Consent refusal and withdrawal.
- Conflicting permission records.
- Indigenous and community-governed knowledge protections.
- Data minimization and proportionate redaction.

DNA and other sensitive personal information must not be assumed safe merely because a record is historical, publicly accessible, or technically classified as safe.

A safety assessment is only as reliable as its identification and classification of sensitive content. The implementation must not rely exclusively on a small list of sensitivity flags as proof that content is safe.

## 6. Legacy safeguards to preserve

The following existing protections remain valuable:

- Append-only publication decision history.
- Unique event and decision identities.
- Immediate predecessor validation.
- Withdrawal closure.
- Exact content digest and scope matching for historical approval events.
- Provenance requirements.
- Interpretation freshness checks.
- AI prohibition against impersonating human approval or verification.
- Refusal and withdrawal of permission.
- Fail-closed handling of unresolved permission conflicts.

These safeguards must be reconciled with the new architecture, not discarded merely because their original classification system is retired.

## 7. Historical records and migration

Existing publication records, schemas, tests, and dated backups are historical evidence of system behavior.

Do not silently rewrite, delete, or relabel historical events.

Any migration must:

- Preserve original records.
- Preserve original event identifiers and provenance.
- Record the migration method and policy version.
- Distinguish historical classifications from current publication eligibility.
- Require fresh evaluation before any legacy decision is used to authorize a current projection.

No migration or ledger rewrite is authorized by this design record alone.

## 8. Implementation requirements

Before implementation is considered complete:

1. Trace all active producers and consumers of legacy classifications.
2. Separate safety assessment, permission assessment, publication eligibility, and projection lifecycle.
3. Implement the five new publication outcomes and reason codes.
4. Remove `AUTO_PUBLIC` as a new authorization route.
5. Retire blanket `HUMAN_REVIEW_REQUIRED` publication behavior.
6. Preserve legitimate source-verification and specific authority safeguards.
7. Preserve append-only corrections, withdrawals, and audit history.
8. Add regression tests for privacy, sensitive information, rights, consent, community authority, content freshness, and publication eligibility.
9. Test that a safety result alone cannot authorize publication.
10. Conduct the required pre-launch readiness audit before activation.

## 9. Current audit findings

Confirmed from the inspected implementation:

- `AUTO_PUBLIC` is accepted by the legacy publishability check.
- `APPROVED_FOR_PUBLICATION` is also accepted by that check.
- Approval transitions require a preceding `HUMAN_REVIEW_REQUIRED` event.
- Withdrawal is append-only and closes the existing decision identity.
- The safety module's `AUTO_SAFE` path is unreachable under its current rights-status logic.
- Ordinary evidence-event references do not establish rights or permission.
- No actual publication-safety assessment records were found in the searched research-control JSON and JSONL files.
- The inspected modules have not yet been demonstrated to constitute an active production publication pipeline.

These findings describe inspected code and records, not an assertion that the legacy system has published protected material.

## 10. Implementation boundary

This reconciliation is an approved design decision, not permission to:

- Rewrite historical ledgers.
- Delete legacy modules or backups.
- Change evidence statuses.
- Publish new material.
- Activate unattended publication.
- Bypass privacy, consent, rights, or community authority safeguards.

Implementation must proceed in small, reviewable changes with regression tests and a documented logic trail.

**Governing principle:** Truth above speed. Evidence above attachment. Revision without erasure.
