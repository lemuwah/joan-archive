# Evidence Pipeline

This document describes the AI-assisted research and evidence workflows used by Joan Archive and the Joane Greene Life Quest.

The research investigates Joane Greene, identified in a 1682 transaction as the wife of John Greene, and the people, families, communities, places, institutions, records, and historical circumstances connected to her documented world. Identity, kinship, ancestry, and other relationships remain questions to investigate, not assumptions.

The pipeline separates **discovery, observation, interpretation, verification, and publication**. AI agents can conduct research, record observations, follow leads, compare explanations, challenge findings, and develop further questions without waiting for blanket human approval at every stage.

The governing principle is:

**Truth above speed. Evidence above attachment. Revision without erasure.**

AI-generated research records are legitimate records of research activity. They are not automatically verified historical evidence, independent corroboration, or established historical truth.

## Governing principles

1. **Research can proceed iteratively.** AI agents may discover, examine, compare, and follow research leads without universal human-review checkpoints.
2. **Provenance travels with the work.** Preserve source identity, repository, access method, retrieval details, actor, platform, session, and relevant research lineage.
3. **Observation is distinct from interpretation.** Record what was encountered separately from what an agent thinks it means.
4. **Transcription is not the original.** AI transcription, OCR, image descriptions, and extracted text remain attributed working products until appropriately examined.
5. **Claims are not inherited automatically.** A finding or observation does not silently create a historical claim or relationship.
6. **Uncertainty and disagreement survive.** Preserve alternative explanations, contradictions, missing records, contamination warnings, and revision history.
7. **Names are not identities.** Do not merge people based on name similarity alone.
8. **A scoped search failure is not proof of absence.** Record the repository, query, date range, jurisdiction, and record type searched.
9. **Authority is specific, not universal.** Human review is required where a particular source, decision, access condition, consent requirement, rights restriction, or community protocol calls for it.
10. **Research intake is not publication permission.** Recording an observation does not authorize disclosure or publication.

## Research and evidence pathways

The pipeline supports connected but distinct pathways.

### 1. Discovery and candidate tracking

Agents search repositories, catalogs, indexes, digital collections, finding aids, and other permitted sources.

They may record:

- Candidate URLs and stable repository identifiers.
- Search terms, dates, jurisdictions, and record types.
- People, places, organizations, and terms encountered.
- Retrieval and access details.
- Negative-search scope and limitations.
- Potential connections to existing findings and research questions.

Candidate records help organize potential sources. They are not permission slips for further AI research and are not a mandatory prerequisite for Evidence Event intake.

### 2. AI Evidence Event intake

An AI research observation can be recorded as an Evidence Event without prior human verification.

The implemented `tools/evidence_pipeline/intake_bridge.py` provides this pathway.

It:

- Requires a literal observation.
- Preserves source information and access method.
- Records AI actor and platform provenance.
- Can preserve a finding identifier in the research session lineage.
- Can include an AI working transcription and a separate interpretation.
- Defaults `claim_refs` to an empty list rather than inheriting proposed claims.
- Rejects an AI attempt to assign `PRIMARY_VERIFIED`.
- Appends the event through the authoritative `append_record("evidence", ...)` writer.

AI Evidence Events explicitly disclose that they are AI-generated research records, not human verification, independent corroboration, or proof of historical truth.

An authoritative Evidence Event is an authoritative record of research activity. It does not establish the truth of the historical observation or any proposed claim.

### 3. Source examination, transcription, and verification

Research can continue while source examination is incomplete.

Agents should distinguish:

- Source discovery and identification.
- Repository and access provenance.
- Actual document, page, leaf, or image availability.
- Literal observations from the material.
- AI-generated transcription or image description.
- Interpretation and contextual analysis.
- Independent corroboration.
- Human verification, where required.

A transcription must preserve uncertainty using markers such as `[?]`, `[illegible]`, and explicit omissions. It must not silently repair uncertain wording.

Verification is a separately attributed and scoped assessment. An AI-generated transcription or observation must never be represented as human-verified merely because it has entered an authoritative research ledger.

### 4. Interpretation and claim assessment

Interpretations are developed from observations and relevant context. They remain distinguishable from the observations on which they depend.

Agents may:

- Develop multiple possible interpretations.
- Compare competing explanations.
- Identify assumptions and unsupported leaps.
- Test identity, date, place, and jurisdiction.
- Trace contradictions and documentary gaps.
- Propose relationships between evidence and claims.
- Reopen earlier interpretations when new material changes the analysis.

Proposed claims are not automatically created or linked by evidence intake. Claim/evidence relationships must be established through their designated process.

Labels such as `PROOF`, `PLAUSIBLE`, and `DISCREDITED` are assessment language, not substitutes for authorized evidence or claim-status transitions.

### 5. Public projection and publication

Public presentation is a separate responsibility from research discovery and Evidence Event intake.

Before material is disclosed or published, applicable requirements must be considered, including:

- Source access conditions and rights.
- Living-person privacy and consent.
- Sensitive or restricted information.
- Indigenous and other community-governed protocols.
- Applicable review and publication authority.
- Accurate attribution and presentation of uncertainty.

These safeguards do not impose a universal human approval requirement on ordinary research activity. They apply where the particular material or decision requires them.

## Agent roles

Agents are complementary research workers. They provide different methods of investigation, not votes whose agreement automatically establishes truth.

### Explorer / Collector

Searches approved repositories and records candidate URLs, search terms, dates, jurisdictions, record types, and meaningful negative results.

It must not silently treat search-result snippets, OCR, or secondary citations as the underlying document.

It can follow new leads and generate additional research questions from discoveries.

**Typical output:** candidate source records, research observations, search logs, and follow-up questions.

### Archivist

Tracks source provenance and document identity. When permitted, it obtains or links the actual document and records repository identifiers, page or image numbers, checksums, access conditions, and retrieval dates.

It maps observations and proposed claims to exact document locations where possible.

**Typical output:** provenance records, source-location maps, and document examination notes.

### Transcription assistant

Produces working transcriptions, OCR assessments, or image descriptions.

It preserves uncertain readings and distinguishes visible material from inferred or reconstructed wording.

**Typical output:** AI-attributed working transcription and uncertainty notes.

### Specialist agents

Specialists can be called when the research question requires a different perspective:

- **Identity disambiguator** — separates same-name people using dates, places, witnesses, relationships, and documentary context.
- **Historical-status researcher** — investigates servant, indentured, captive, enslaved, free, and colonial status terminology while preserving the source's wording and limitations.
- **Paleography and variants specialist** — compares letterforms, marks, aliases, scribal formulas, and spelling variants against original images and relevant name records.
- **Migration and mobility researcher** — investigates migration, displacement, transport, apprenticeship, and mobility through dated regional and documentary evidence.
- **Negative-space auditor** — examines what has and has not been found across repositories, jurisdictions, date ranges, and record types without treating a scoped miss as proof of absence.
- **Other subject specialists** — investigate legal, property, household, probate, geographic, institutional, linguistic, and community contexts as required.

Specialist conclusions remain attributed interpretations. Multiple agents reaching the same conclusion do not constitute independent documentary corroboration.

### Synthesizer

Compares observations, source records, interpretations, and proposed claims.

It develops bounded explanations, identifies competing possibilities, preserves contradictions, and distinguishes what the sources establish from what remains uncertain.

**Typical output:** research synthesis, alternative explanations, evidence maps, and proposed timeline material.

### Explorer follow-up

Explorer follows findings sideways rather than stopping at the initial question.

It investigates associated people, witnesses, neighbors, households, institutions, jurisdictions, material records, Indigenous or non-English record families, and other places relevant evidence may survive.

New discoveries generate additional questions and research paths.

### Hostile reviewer

Attempts to falsify a proposed interpretation or event.

It tests for wrong or duplicate identities, inaccurate dates, retrospective sources, colonial naming ambiguity, transcription errors, missing pages, unsupported inference, and alternative explanations.

**Typical output:** challenge report, unresolved issues, counter-evidence, and recommendations for further testing.

A hostile review is an analytical contribution, not a universal authorization gate or a substitute for source verification.

### Human source examiner and reviewer

Human involvement is targeted to decisions that genuinely require it.

Examples include examining a source where the research question or evidentiary standard requires human verification, resolving a specific rights or consent question, assessing living-person material, and applying Indigenous or other community-governed protocols.

Human review does not need to interrupt ordinary AI discovery, observation recording, or iterative research when no such requirement applies.

## Candidate record contract

Candidate records organize potential sources and search activity. They are distinct from Evidence Events, which record actual observations and research activity.

The existing candidate-record workflow uses `data/research/sources.jsonl` or an appropriate pending-review sidecar.

A candidate may include:

```json
{
  "candidate_id": "CAND-2026-0001",
  "status": "PENDING_HUMAN_REVIEW",
  "source_url": "https://example.org/item",
  "repository": "Repository name",
  "repository_id": "stable identifier",
  "document_type": "deed|court|letter|map|genealogy|secondary",
  "date_range": "1674-09-29",
  "jurisdiction": "Narragansett country",
  "people_or_terms": ["John Greene", "Joane", "Quidnessett"],
  "retrieved_at": "2026-09-07T00:00:00Z",
  "sha256": "checksum of downloaded file when permitted",
  "image_or_page": "p. 49 or leaf 52",
  "access_notes": "public scan, login required, or manual capture",
  "ai_outputs": [],
  "proposed_claims": [],
  "negative_result": false,
  "human_disposition": null
}
```

The candidate lifecycle may retain states such as `PENDING_HUMAN_REVIEW`, `VERIFIED_PRIMARY`, `VERIFIED_SECONDARY`, `REJECTED`, and `SUSPENDED`.

These states describe candidate-record disposition. They do not control whether AI can continue researching or whether an AI observation can be recorded as an Evidence Event.

An AI discovery, URL match, OCR result, or name match must never be used by itself to assign `VERIFIED_PRIMARY`.

## Automated checks

Candidate-record validation and AI Evidence Event intake are separate processes.

### Candidate validation

- `data/research/source.schema.json` defines the candidate-record shape.
- `tools/evidence_pipeline/validate_records.py` validates candidate JSONL files, checks duplicate IDs, requires scoped fields for negative searches, and requires appropriate anchors before a candidate can be marked verified.
- `.github/workflows/validate-evidence-records.yml` runs the candidate validator under its configured conditions.
- The legacy `sources.jsonl` catalog has its own migration considerations.

Candidate validation is not a universal prerequisite for AI research or Evidence Event intake.

### Evidence Event intake

- `tools/evidence_pipeline/intake_bridge.py` builds and appends AI-generated Evidence Events.
- `tools/evidence_pipeline/tests/test_intake_bridge.py` tests AI-first admission without human verification, claim separation, interpretation separation, AI provenance, schema-valid writes, caller-data protection, duplicate rejection, and rejection of AI-assigned primary verification.
- Authoritative evidence writes use the designated append mechanism.

Passing automated tests establishes only that the tested software behavior works. It does not establish historical truth, source authenticity, claim validity, consent, or publication eligibility.

## Search strategy

Search independent source families rather than relying only on general web search.

Potential collections and record families include:

- Internet Archive and HathiTrust for printed volumes and digitized historical publications.
- Rhode Island state and local archive catalogs.
- Library of Congress and Chronicling America for maps, newspapers, and later references.
- Indigenous history and language collections, subject to applicable access and cultural protocols.
- Court, land, probate, military, maritime, church, and town records.
- FamilySearch through its permitted workflow for the deed-book image chain.
- Related jurisdictions, repositories, institutions, people, and documentary record families revealed by earlier research.

Each search should preserve its query, repository, date, scope, and meaningful results.

A negative result is a statement about what was found in a defined search. It is not evidence that a person, document, relationship, or event never existed.

## Research integrity and safeguards

The following distinctions must remain visible throughout the research process:

| Research activity | What it establishes |
|---|---|
| Candidate discovery | A potential source or lead was located. |
| AI observation | An AI system recorded an observation or research activity. |
| AI transcription | An AI system produced a working transcription. |
| Interpretation | A possible explanation was developed. |
| Corroboration | Separate material supports an observation or interpretation. |
| Verification | A defined component was examined and assessed under the applicable standard. |
| Claim assessment | A claim was evaluated against its evidence and alternatives. |
| Publication authorization | The applicable rights, privacy, consent, and community requirements were addressed. |

No stage should silently acquire the authority of another.

Research should preserve prior observations and versions. Corrections should explain what changed and why rather than erasing the history of earlier work.

## Recommended run model

Use a focused research question or a related set of questions as the starting point, but allow the investigation to expand when findings justify it.

Give agents a consistent, recoverable context bundle appropriate to the question. It may include:

- Current `theory/source_spine.md`.
- `AGENT_GUARDRAILS.md` and applicable governing documents.
- Relevant evidence and source records.
- The current Quest and research question.
- Prior observations, candidate records, and source references.
- Relevant corrections, contradictions, and unresolved interpretations.
- Applicable repository, access, rights, and community protocols.

Agents should:

1. Establish the question and the relevant research context.
2. Discover and examine available material.
3. Record observations with provenance and uncertainty.
4. Develop and compare interpretations.
5. Challenge assumptions and seek contradictory material.
6. Follow relevant discoveries into additional people, places, institutions, and record families.
7. Generate new questions from what has been learned.
8. Preserve outputs, source references, and research lineage in designated workspaces and ledgers.
9. Explain what was learned, what remains unresolved, and what should be investigated next.

Research outputs should be recoverable and attributable. New images should follow the applicable image-intake workflow, including `images/_pending_review/` where required.

The existing `tools/next_page/` workflow is an early collector implementation. Its outputs should retain their provenance and applicable review requirements; its limitations should not be treated as universal rules for every Evidence Event or future Stewie research workflow.

## Integration boundary and future development

The AI Evidence Intake Bridge is an implemented capability. It does not, by itself, mean that every research agent, repository search, Quest workbench, or iterative research process is already connected to Stewie's coordinator.

The intended integrated system will connect:

- Public Steward's research coordination and contextual understanding.
- Quest records, event history, corrections, and persistent research work.
- Repository discovery, source examination, and evidence intake.
- Question development, contextualization, synthesis, and hostile review.
- Documentation and operational integrity checks.

Until those connections are implemented and tested, this document distinguishes the working components from the intended end-to-end research loop.

Stewie's purpose is not merely to produce candidate records. It is to help investigate the historical world, follow documentary evidence, expose uncertainty, develop better questions, and teach us what the research has—and has not—shown.
