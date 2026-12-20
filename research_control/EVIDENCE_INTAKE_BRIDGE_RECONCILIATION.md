# Evidence Intake Bridge — Design Reconciliation

**Status:** PROPOSED RECONCILIATION — DESIGN ONLY
**Date:** 2026-12-11
**Implementation authorized:** NO
**Purpose:** Reconcile the existing AI-first Evidence Intake Bridge specification, implementation, schema, authoritative writer, tests, and earlier Provenance Gate design without discarding prior work.

---

## 1. Purpose: Keep Joane at the Center

The Evidence Intake Bridge exists to help Stewie investigate Joane Greene's life and historical world responsibly.

It must allow research to move forward when Stewie discovers a source, reads it, transcribes it, or identifies a potentially meaningful observation. It must preserve what was actually observed, where it came from, who or what recorded it, and what remains uncertain.

It must not turn discovery into proof, transcription into verification, context into identity, or an AI-generated observation into an established historical conclusion.

The bridge is research infrastructure in service of the Quest. It is not the Quest's purpose.

The governing principles remain:

- Truth above speed.
- Evidence above attachment.
- Revision without erasure.
- Expansive Investigation. Independent Evidence. Uncontaminated Conclusions.

Questions such as "Why isn't Joane appearing here?" and "Where else might she appear?" must remain investigable questions, not predetermined conclusions.

## 2. Existing Decisions to Preserve

The current `EVIDENCE_INTAKE_BRIDGE_SPEC.md` already establishes the following decisions. They must not be reversed during reconciliation.

1. AI-first intake is permitted.
2. Prior human authorization is not a prerequisite for an AI-attributed source observation.
3. Candidate records are optional; a valid research path may proceed directly from a finding or research run.
4. An Evidence Event records an attributed observation, not historical truth.
5. Evidence intake does not automatically create claims, relationships, identity assignments, or historical status.
6. AI transcription remains distinguishable from human transcription and independently verified transcription.
7. Findings, search records, candidates, and Evidence Events remain distinct record types.
8. Contradictions, uncertainty, and contamination warnings must be preserved.
9. Negative search results are not automatically documentary evidence.
10. The bridge writes through the authoritative Evidence Event append mechanism.
11. The bridge does not independently authorize public projection.
12. Later human verification is optional and must not erase or rewrite the original AI provenance.

The older pre-autonomy specification is historical design context only. Its human-authorization prerequisite must not be restored.

## 3. Current Implementation: What Exists

### 3.1 AI intake bridge

`tools/evidence_pipeline/intake_bridge.py` currently:

- Validates Evidence Event IDs.
- Requires a source title and locator.
- Validates access-method and source-status values.
- Requires an observation, actor, and platform.
- Adds an explicit AI disclaimer.
- Separates optional transcription and interpretation fields.
- Starts with an empty claim reference list.
- Sends the event through `append_record("evidence", event)`.

The bridge therefore provides a useful initial AI-first intake path.

### 3.2 Evidence Event schema

`research_control/schemas/evidence_event.schema.json` currently supports:

- Source identity fields.
- Source status.
- Literal observation.
- Optional transcription and interpretation.
- Claim references.
- Contradiction and contamination references.
- Actor and platform provenance.
- Optional session and disclaimer.

The schema does not yet provide structured research lineage, component-specific transcription provenance, or a structured later-verification record.

### 3.3 Authoritative append writer

`research_control/tools/append_event.py` is the authoritative write path.

It provides schema validation, duplicate-ID protection, file locking, and actor-authority restrictions.

AI and SYSTEM actors cannot assign `PRIMARY_VERIFIED` to an Evidence Event. The writer also supports a ledger-path override for isolated testing.

The bridge should continue using this writer. It must not bypass it or create a competing append path.

### 3.4 Existing bridge tests

`tools/evidence_pipeline/tests/test_intake_bridge.py` currently tests 13 cases, including:

- AI intake without prior human verification.
- No automatic inheritance of claims from findings.
- Separation of observation and interpretation.
- Rejection of AI-assigned primary verification.
- Source locator and image-anchor requirements.
- Invalid identifiers, access methods, and missing actor information.
- Rejection of unsupported source fields.

These tests are a useful baseline, not complete coverage of the specification.

### 3.5 Earlier Provenance Gate design

`tools/research_control/test_provenance_gate.py` explicitly identifies itself as a TEST-ONLY DESIGN FILE. It does not enforce the gate in production.

Its most useful design lesson is that verification must identify the component checked:

- `LITERAL_OBSERVATION`
- `TRANSCRIPTION`
- `INTERPRETATION`

Verification of an interpretation does not verify the underlying source observation. Verification of a transcription does not automatically establish an identity or historical conclusion.

Preserve this distinction without making the Evidence Intake Bridge a second claim-status or Provenance Gate engine.

## 4. Reconciliation Findings and Gaps

### 4.1 Structured research lineage

**Current behavior:** The bridge accepts an optional `finding_id`, but places it inside the free-text provenance session.

**Problem:** The current specification calls for recoverable, machine-readable lineage. A session string is not an adequate substitute.

**Design direction:** Define a structured, optional lineage representation capable of preserving applicable references such as:

- `finding_id`
- `candidate_id`
- `search_event_id`
- `research_event_id`
- `review_packet_id`

Candidate lineage must remain optional. Direct research paths must remain valid.

Lineage identifies where the work came from. It does not authorize the source, verify the observation, or establish a claim.

Exact field names, ID patterns, and cross-record validation remain design decisions.

### 4.2 Source identity and source location

**Current behavior:** The bridge and schema support title, locator, repository, collection, page/image, and access method.

**Problem:** The specification describes a broader source-identity record, including document identifiers, dates, stable locators, archive identifiers, image filenames, and checksums.

The current bridge requires a page/image anchor for `DIGITAL_IMAGE`, but the Provenance Gate design calls for an image/page anchor for manuscript evidence.

**Design direction:** Establish a minimum canonical source-identity model and determine which additional fields are conditional.

Do not assume every source is a manuscript or every source has a checksum. Do not weaken manuscript source-location requirements merely to accommodate other source types.

The distinction between source type and access method needs explicit treatment.

### 4.3 Observation, transcription, and interpretation

**Current behavior:** The bridge has separate optional transcription and interpretation strings. The schema also has a literal-observation field.

**Problem:** The model does not yet identify the provenance of a transcription or clearly distinguish source access from the method used to extract text.

For example, `DIGITAL_IMAGE` describes how a source was accessed. `AI_TRANSCRIPTION` describes work performed on source content. They are not interchangeable.

**Design direction:** Preserve separate concepts for:

1. Source access method.
2. Extraction or transcription method.
3. Literal observation.
4. Transcription text and its authorship/provenance.
5. Interpretation and its authorship/provenance.

AI transcription must remain an attributed research aid unless independently checked. AI agreement or plausibility cannot make it verified.

### 4.4 Later human verification

**Current behavior:** The bridge does not yet record a structured later-verification record.

**Earlier design lesson:** The Provenance Gate model requires a verifier, verification target, component, scope, and timestamp.

**Design direction:** Later verification must be separately attributable and append-only. It must identify exactly what was checked and against which source or image.

A person checking one word must not be represented as verifying the whole document. A person checking the transcription must not automatically be represented as verifying the interpretation.

Whether this belongs in a dedicated verification event or an existing review mechanism requires inspection of the current review schema and architecture before implementation.

No later verification may rewrite the original AI observation or erase its provenance.

### 4.5 AI disclaimer enforcement

**Current behavior:** The bridge inserts an AI disclaimer. The Evidence Event schema does not require that disclaimer conditionally for AI actors.

**Design direction:** Determine how to enforce the AI disclaimer consistently for every AI Evidence Event, including events created outside this bridge.

The implementation must respect the actual capabilities of the authoritative writer's schema validator. Do not assume unsupported JSON Schema conditional features are enforced.

### 4.6 Idempotency and duplicate intake

**Current behavior:** The authoritative writer prevents duplicate Evidence Event IDs. The bridge does not demonstrate semantic or request-level idempotency.

**Problem:** Duplicate IDs and duplicate research observations are different problems.

The same source may legitimately produce multiple observations, transcriptions, or research events. Similar observations must not be silently merged.

**Design direction:**

- Define a stable way to recognize a retry of the same intake operation.
- Preserve distinct observations and research sessions.
- Report possible equivalent observations without silently treating them as identical.
- Support candidate-free intake.
- Preserve an auditable explanation for any duplicate decision.

The exact idempotency key and exception process remain open.

### 4.7 Contradictions and contamination references

**Current behavior:** The schema supports `contradiction_refs` and `contamination_refs`, but the bridge does not currently expose them.

**Design direction:** Determine how existing references can be carried through safely without the bridge creating, resolving, or suppressing contradictions and contamination findings.

These references must not become a mechanism for automatically deciding which source is correct.

### 4.8 Source-status semantics

**Current behavior:** The schema permits `LOCATED_UNREAD`, but the bridge excludes it from AI observation intake.

**Assessment:** An event claiming an observation from source content should not describe that source as unread. The exclusion is defensible for this operation.

The bridge permits `READ`, `PRIMARY_READ`, `SECONDARY_ONLY`, `SOURCE_MISMATCH`, and `CONFLICT`. Their exact meanings and transitions should be checked against the current source-status model before changing the list.

AI must never assign `PRIMARY_VERIFIED`.

Do not make source-status admission a substitute for source-quality evaluation or historical judgment.

### 4.9 Test isolation

**Current behavior:** Existing bridge tests exercise event construction and validation. They do not demonstrate the complete append path through the bridge into an isolated ledger.

**Design direction:** Add integration coverage using a temporary ledger or a controlled test replacement for the writer.

Tests must never append synthetic test observations to production ledgers.

The authoritative writer's existing ledger override should be used or safely adapted for isolated tests. Do not add a production-facing bypass merely to make tests convenient.

## 5. Boundaries: What the Bridge Must Not Become

The Evidence Intake Bridge is not:

- A genealogy engine.
- An identity resolver.
- A source-ranking engine.
- A truth detector.
- An AI-consensus mechanism.
- A claim generator.
- A relationship inference engine.
- A historical status engine.
- A publication authority.
- A replacement for source inspection.
- A replacement for the Provenance Gate or other downstream claim processes.

Its responsibility is narrower: preserve an auditable, attributed record of source observations and their research provenance.

## 6. Proposed Design Decisions Still Requiring Review

The following questions must be resolved before implementation:

1. What is the canonical structured lineage object, and which references are optional?
2. How are source identity, source type, source location, and access method represented?
3. How is extraction method represented separately from source access method?
4. What structured provenance is required for AI, human, and human-verified AI transcription?
5. Where and how are later verification events recorded?
6. How is the AI disclaimer enforced across all Evidence Event writers?
7. What stable request identity supports retry-safe intake without merging distinct observations?
8. How are contradiction and contamination references passed through?
9. Which source-status transitions are permitted at intake?
10. How are integration tests guaranteed to use isolated ledgers?

These are design questions, not permission to implement changes.

## 7. Recommended Implementation Sequence

After design review and explicit authorization:

**Step 1 — Contract alignment**

Resolve the vocabulary and field-model questions. Compare the Evidence Event schema, Architecture Contract, Provenance Gate, review schema, and bridge specification.

**Step 2 — Structured lineage**

Implement the agreed lineage representation with tests for candidate-optional and candidate-free paths.

**Step 3 — Source and transcription provenance**

Implement the agreed separation of source identity, source access, extraction method, and transcription provenance.

**Step 4 — Later verification**

Implement the approved append-only verification representation without rewriting AI records.

**Step 5 — Idempotency and reference preservation**

Implement retry safety and contradiction/contamination reference handling without automatic merging or resolution.

**Step 6 — Integration and safety tests**

Exercise the complete bridge-to-writer path in isolated ledgers. Test actor authority, schema rejection, provenance preservation, duplicate behavior, and failure handling.

**Step 7 — Full reconciliation review**

Compare implementation against the governing specification and all relevant safeguards before authorizing any production use.

No step is authorized merely because it appears in this proposed sequence.

## 8. Required Regression Invariants

The following must remain true:

- AI observations may enter without prior human authorization.
- AI cannot declare its own work human-verified.
- AI cannot assign `PRIMARY_VERIFIED`.
- A finding is not an Evidence Event.
- A candidate is not an Evidence Event.
- An Evidence Event is not a claim.
- A transcription is not automatically a literal observation.
- Verification applies only to the component actually checked.
- Verification does not automatically establish identity, interpretation, or historical truth.
- Contradictions and uncertainty remain visible.
- Negative searches are not automatically documentary evidence.
- No test writes synthetic records into production ledgers.
- No intake operation independently authorizes public projection.
- No source or identity is merged merely because names or descriptions appear similar.
- Existing records and their provenance are never silently overwritten.

## 9. Relationship to the Joane Quest

The bridge should help Stewie:

- Record what a source actually says about Joane and the people around her.
- Preserve evidence even when it does not name Joane directly but may provide relevant historical context.
- Follow people, places, events, jurisdictions, families, and institutions without assuming their relevance in advance.
- Preserve conflicting accounts and alternative readings.
- Identify gaps in source coverage and distinguish an unsuccessful search from evidence of absence.
- Revisit earlier observations when better images, transcriptions, or contextual evidence become available.
- Explain what he knows, what he is learning, what he thinks, and what remains unresolved.

The system must not reward a tidy narrative over an honest one.

Infrastructure succeeds when it helps Stewie investigate more carefully, explain his reasoning, preserve the trail, and correct mistakes without erasing how they happened.

---

**End of proposed reconciliation.**

**Review rule:** This document does not amend the existing Evidence Intake Bridge specification, schema, implementation, tests, ledgers, or public-projection contracts. All changes remain subject to separate review and explicit authorization.
