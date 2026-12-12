# Evidence Pipeline

This document describes the AI-assisted research and evidence workflows used by
the Joan Archive and the Joane Greene Life and Ancestral Context Quest.

The Quest investigates Joane Greene of Quidnessett, the people, families,
communities, places, events, and historical circumstances relevant to her
approximate lifetime, and the user's ancestors. It does not presume Joane's
maiden name, birthplace, parentage, identity beyond what the evidence supports,
or a single record family or jurisdiction in which she must appear.

The archive separates **discovery, observation, verification, interpretation,
claim assessment, and public projection**. These activities can inform one
another through traceable references, but they are not interchangeable stages
in one mandatory human-gated pipeline.

Agents may search, inspect, transcribe, compare, interpret, challenge, and
preserve research observations within their assigned safeguards. An AI output,
an Evidence Event, an agent's agreement, a review recommendation, or a
candidate's lifecycle status does not by itself establish historical truth.

## Governing principles

- Preserve the distinction between what a source says, what a researcher
  observes, what someone infers, and what a claim asserts.
- Preserve source identity, access information, extraction method, actor
  attribution, and recoverable research lineage.
- Preserve uncertainty, contradictions, alternative interpretations, and
  contamination concerns. Do not smooth them into a single narrative.
- Do not merge people or records on name similarity alone.
- Do not treat a scoped search miss as proof that a person or record did not
  exist.
- Do not infer authority, identity, consent, community affiliation, or
  historical status without evidence appropriate to that question.
- Keep AI-generated observations visibly AI-attributed. AI agreement is not
  independent corroboration.
- Later verification must identify who checked what, against which source
  component, and within what scope. It must not silently rewrite the original
  observation.
- Respect source-access restrictions, living-person privacy, consent
  requirements, and Indigenous and other community authority and protocols.

## Research and evidence pathways

The following pathways are related but distinct. A research run may use one or
more of them. A candidate record is useful when the candidate workflow applies;
it is not a prerequisite for an otherwise valid AI Evidence Event.

### 1. Discovery and candidate tracking

Researchers and agents may discover possible sources through repository
catalogs, search results, finding aids, references in other records, and
sideways investigation of associated people, places, events, and institutions.

Discovery records may preserve:

- Search terms, dates, repositories, jurisdictions, and record types.
- Candidate URLs and stable repository identifiers when available.
- Retrieval dates, access notes, and checksums when a file can lawfully be
  obtained.
- Page, leaf, or image references.
- Negative search results with their actual query and search scope.
- AI outputs and proposed claims as research leads, not established facts.

Candidate records are governed by the separate Candidate record contract below.
Their lifecycle statuses and human dispositions do not control admission to the
AI Evidence Event pathway.

### 2. AI Evidence Event intake

The Evidence Intake Bridge currently exists as an intake capability but is
not yet connected to a live Stewie workflow. When a workflow is explicitly
integrated, valid AI-attributed source observations may enter through it
when its requirements are met.

The intake must still satisfy the applicable Evidence Intake Bridge contract,
schema, provenance requirements, source-access restrictions, and safety rules.
The observation must be attributed to the actual actor and platform. Its
source identity and relevant source location must be recorded sufficiently to
recover what was examined.

AI-attributed intake preserves the required AI disclaimer. An AI actor must
not be represented as a human, and AI must not assign itself
`PRIMARY_VERIFIED`.

An Evidence Event records an attributed observation. It does not:

- Establish that the observation is historically true.
- Automatically create a claim or relationship.
- Assign claim status or source verification status.
- Resolve the identity of a person or merge same-name people.
- Authorize public projection.

A candidate record may be linked as lineage when one exists. Direct research
runs and other valid workflows may supply their own recoverable lineage.
Candidate lifecycle status alone is neither authorization for nor a
prohibition against Evidence Event intake. Independent source identity,
access, and safety requirements remain enforceable.

### 3. Source examination, transcription, and verification

Source examination should distinguish the original source from copies,
catalog descriptions, indexes, OCR, transcriptions, and later references.

A transcription or image description produced by AI is a working research aid.
It must preserve uncertainty, illegible text, omissions, and alternatives.
It must not be presented as a verified quotation merely because it is fluent,
plausible, or repeated by another AI system.

Keep these components distinct:

- **Source access:** how the source was obtained or consulted.
- **Extraction method:** what was done to obtain text or observations from it.
- **Literal observation:** what the actor reports seeing or reading.
- **Transcription:** a rendering of source text, with its own provenance.
- **Interpretation:** what the observation may mean, including uncertainty.
- **Verification:** a separately attributed check of a defined component against
  a defined source.

Any later human verification must be separately attributed and preserved
append-only under the applicable verification record contract. It applies
only to the words, image region, source identity, or other component actually
examined. It does not automatically verify every interpretation or claim
associated with that source.

### 4. Interpretation and claim assessment

Interpretations and claims must remain distinguishable from source observations.

An interpretation may be recorded as unresolved, supported, or contradicted
under its applicable contract. It may be reopened when new evidence or a
stronger alternative requires reconsideration. Preserve the earlier
assessment and the reason for revision.

A claim must be assessed through its own evidence and relationship records.
Evidence may directly support, provide context for, fail to establish, or
contradict a claim. The mere existence of an Evidence Event, interpretation,
review, or proposed claim does not promote claim status.

Do not use a synthesis label or a candidate lifecycle status as a substitute
for the archive's authoritative claim-status process. In particular, words
such as `PROOF`, `PLAUSIBLE`, and `DISCREDITED` must not blur the distinction
between a source observation, an interpretation, and an authorized claim
status.

### 5. Public projection

Public-facing material is a separate projection of research, not an automatic
output of discovery, intake, synthesis, or review.

Public projection must follow the archive's current public-projection
contract, evidence standards, privacy and consent safeguards, and applicable
community-authority requirements. It must preserve uncertainty accurately
and avoid presenting unresolved identity, relationship, motive, or event
hypotheses as established facts.

A candidate's `PENDING_HUMAN_REVIEW` status, a daily research
`human_review_required` flag, or a legacy review label is not by itself a
universal Evidence Event intake gate or a blanket public-projection rule.
The separate requirements governing a particular source, claim, person, or
publication decision still apply.

## Agent roles

These roles describe research responsibilities. They are not a voting system
or an authority hierarchy. Agreement between agents does not upgrade an
observation or claim to verified status.

### Explorer / Collector

Searches approved repositories and records candidate URLs, search terms,
dates, jurisdictions, record types, and scoped negative results. It must
never silently treat a search-result snippet, OCR output, or secondary
citation as the underlying document.

Output may include candidate records, search records, source leads, and
research findings, depending on the workflow used.

### Archivist

Examines source provenance and access conditions. When permitted, preserves
or links the actual document and records repository identifiers, collection
details, page or image references, checksums, and access dates.

The Archivist distinguishes repository descriptions and derivative copies
from the source itself. A provenance record does not by itself verify the
source's contents or the claims proposed from it.

### Transcription assistant

Produces a working transcription or image description. It preserves
uncertainty with markers such as `[?]` and `[illegible]`, and records
omissions and alternative readings.

Output is an AI-attributed research aid, not a verified quotation. It must
not silently convert uncertain readings into confident text.

### Specialist agents

Use independent disciplinary perspectives when the research question calls
for them:

- **Identity disambiguator** — tests same-name possibilities using dates,
  places, kinship, associates, witnesses, and documentary context. It never
  merges people on a name alone.
- **Historical-status researcher** — investigates historical status
  terminology, including servant, indentured, captive, enslaved, free, and
  colonial categories, while preserving the source's exact wording and limits.
- **Paleography and variants researcher** — compares letterforms, marks,
  aliases, scribal formulas, and spelling variants against source images and
  relevant name evidence.
- **Migration researcher** — tests migration possibilities against dated
  regional timelines and relevant records without presuming an origin or
  route.
- **Negative-space auditor** — records repositories, jurisdictions, date
  ranges, queries, and record types searched without treating a scoped miss
  as proof of absence.
- **Other disciplinary specialists** — may contribute methods from legal
  history, geography, demography, economic history, anthropology, linguistics,
  forensic science, network analysis, and digital humanities when appropriate.

These methods help generate and test questions. They do not supply
independent evidence merely by producing another analysis. Methods and
hypotheses must remain distinguishable from evidence and conclusions.
Specialized or community-governed knowledge must be approached under its
own authority and access protocols.

### Synthesizer

Compares source observations, evidence relationships, interpretations, and
claims while preserving their separate roles. It proposes bounded summaries
and identifies what the available evidence does and does not establish.

The Synthesizer must preserve contradictions and alternative explanations.
It must not turn an agent consensus, a plausible narrative, or a candidate
status into a verified historical conclusion.

### Explorer follow-up

Explorer investigates sideways from each useful finding or research question.
It may examine associated people, witnesses, neighbors, institutions,
jurisdictions, material records, Indigenous or non-English record families,
and other places where relevant evidence may survive.

A follow-up expands the research context; it does not reopen a claim as fact
without evidence and the applicable claim-assessment process.

### Hostile reviewer

Attempts to falsify an interpretation or proposed claim. Questions may
include wrong-person attribution, duplicate identities, date errors,
retrospective sources, colonial naming ambiguity, OCR or transcription
errors, missing pages, unsupported inference, and omitted alternative
explanations.

A review records its target, findings, evidence references, recommendation,
and provenance under the applicable Review Event contract. A review type or
recommendation is not itself source verification, claim status, or
publication authorization.

### Human source examiner and reviewer

A human may inspect an original or authoritative source, verify a defined
component, assess an interpretation, or contribute a review. The record must
identify what was checked and by whom.

Human examination is important where the relevant contract or question
requires it, but it is not a universal prerequisite for preserving a valid
AI-attributed source observation as an Evidence Event. A human review label
must not be used as a substitute for a specific verification record.

## Candidate record contract

Candidate records belong to the separate discovery and candidate-tracking
workflow. They are not the Evidence Event schema and are not a mandatory
precondition for Evidence Event intake.

The candidate schema is `data/research/source.schema.json`. Candidate JSONL
files may be stored in the locations designated by the candidate workflow.
The validator checks candidate structure and lifecycle rules only.

The current candidate contract requires:

- `candidate_id`
- `status`
- `source_url`
- `repository`
- `document_type`
- `people_or_terms`
- `retrieved_at`
- `ai_outputs`
- `proposed_claims`
- `negative_result`
- `human_disposition`

Optional fields include repository identifiers, date range, jurisdiction,
checksum, image or page reference, access notes, and scoped negative-search
details.

Candidate statuses currently include:

- `PENDING_HUMAN_REVIEW`
- `VERIFIED_PRIMARY`
- `VERIFIED_SECONDARY`
- `REJECTED`
- `SUSPENDED`

The candidate schema and validator require repository and image/page anchors
and a human disposition when a candidate is marked `VERIFIED_PRIMARY` or
`VERIFIED_SECONDARY`. Those are candidate lifecycle rules. They do not define
Evidence Event admission or determine the status of a separate claim.

A candidate record may preserve AI outputs and proposed claims as leads.
Neither field makes those outputs verified. A negative search must identify
the query, repository searched, and scope searched. A negative result is not
a fabricated documentary observation and does not prove nonexistence.

Do not use `VERIFIED_PRIMARY` merely because an AI found a URL, produced OCR,
matched a name, or repeated another agent's conclusion.

## Automated candidate checks

- `data/research/source.schema.json` defines the candidate-record shape.
- `tools/evidence_pipeline/validate_records.py` validates candidate JSONL
  files, including required fields, candidate IDs, allowed lifecycle values,
  duplicate IDs, scoped negative-search fields, and the required anchors for
  candidate records marked verified.
- `.github/workflows/validate-evidence-records.yml` runs this candidate
  validator for relevant pull requests and by manual workflow dispatch.
- The workflow searches for candidate JSONL files. If none are present, it
  reports that no candidate files were found and exits successfully.
- The workflow deliberately ignores the legacy `data/research/sources.jsonl`
  catalog until those records are migrated to the candidate contract.

These checks do not validate the Evidence Intake Bridge, the Evidence Event
ledger, interpretation history, claim status, or public projection. Each
system has its own contract and verification requirements.

## Search strategy

Search independent source families rather than relying only on general web
search:

- Internet Archive and HathiTrust for public-domain printed volumes.
- Rhode Island state and local archive catalogs.
- Library of Congress and Chronicling America for maps, newspapers, and later
  references.
- Indigenous history and language collections where access and cultural
  protocols permit.
- Court, land, probate, military, maritime, church, and town records.
- FamilySearch through its permitted manual workflow for the deed-book image
  chain.
- Related jurisdictions, repositories, people, institutions, and record
  families suggested by evidence or historical context.

Each search run should preserve both hits and meaningful misses. A miss is
scoped to the repository, query, date range, and record type searched. It is
not evidence that a record or person did not exist.

## Evidence and verification checks

Use the checks appropriate to the component being assessed. Do not collapse
them into one universal gate.

1. **Source identity and access:** Is the source identified sufficiently to
   recover it? What repository, collection, item, page, leaf, or image is
   involved? Were access restrictions respected?
2. **Observation and attribution:** What exactly was observed? Who or what
   recorded it? Is the observation clearly distinguished from inference?
3. **Extraction and transcription:** What method produced the text or image
   description? Is uncertainty preserved? Has any later check been recorded
   separately?
4. **Verification scope:** What specific component was checked, by whom, and
   against what source? Does the verification claim stay within that scope?
5. **Identity and context:** Have similarly named people, places, dates,
   jurisdictions, and historical terminology been considered without
   premature merging or elimination?
6. **Interpretation and alternatives:** What does the evidence support,
   contradict, or fail to establish? What uncertainty and strongest
   alternatives remain?
7. **Claim assessment:** Are evidence relationships explicit and appropriate?
   Has claim status been assigned only through its own authorized process?
8. **Public projection:** Have the applicable evidence, privacy, consent,
   community-authority, and trauma-aware presentation requirements been met?

A passed software check establishes only what that check actually tests. It
does not prove a source, observation, interpretation, claim, or publication
decision to be historically correct.

## Recommended run model

Use one primary research question or tightly related question set per run.
Give participating agents a consistent, recoverable input bundle appropriate
to the task. It may include:

- Current `theory/source_spine.md`, where relevant.
- `AGENT_GUARDRAILS.md`.
- Relevant evidence, claim, interpretation, and correction references.
- The current research queue item or research-run identifier.
- Relevant candidate records when the candidate workflow applies.
- Prior observations and source references needed to avoid duplicated work.

Agents should preserve outputs in the designated research workspace and
retain their source and run lineage. New images should be stored only in
approved locations and under applicable access and review safeguards.

Use the appropriate record pathway for each output. Discovery results may
remain candidate or search records. Valid AI-attributed source observations
may use the Evidence Intake Bridge directly when its requirements are met.
Interpretations, claims, relationships, reviews, and public projections must
use their own applicable contracts and append or revision mechanisms.

Do not overwrite original observations to make later interpretations appear
certain. Preserve prior versions, explain corrections, and retain the
provenance needed to understand how a conclusion changed.

The existing `tools/next_page/` workflow is an early collector
implementation. Its images belong in `images/_pending_review/` under its
existing workflow, and its outputs must retain their actual provenance and
limitations. Its legacy review steps must not be assumed to define the
Evidence Intake Bridge or the archive's universal public-projection policy.
