# Interpretation Events Contract

## Purpose

Interpretation Events preserve the evolving working assessments made
during Joan Archive research. They are distinct from source observations,
formal claims, claim-status events, and general research activity.

They allow Stewie to investigate independently and revise working
assessments without silently replacing earlier reasoning.

## Authority boundaries

An Interpretation Event records a research assessment. It does not
establish historical truth, verify a source, promote a Claim, or identify
a person.

A SUPPORTED interpretation is not a VERIFIED or PROVEN historical fact.

Evidence Events remain responsible for recording source observations.
Claims remain propositions under investigation.
Claim-Evidence Relationships explicitly describe how evidence relates
to claims.
Formal Status Events remain responsible for Claim status changes.
The Event Spine remains a chronological research-activity record.

Interpretation Events do not replace or bypass any of these systems.

## Stable identity and append-only history

Each interpretation has a stable interpretation_id.

Each revision has its own unique event_id.

A revision must preserve:
- the preceding event identifier;
- the preceding working status;
- the new working status;
- the reason for the change;
- supporting material and counterevidence;
- alternative interpretations;
- uncertainty and limitations;
- the next useful test;
- explicit source, evidence, and claim references where available;
- actor and timestamp provenance.

No revision may overwrite or delete an earlier event.

The current working assessment is derived by replaying the event history
for an interpretation. It is not maintained by editing an earlier row.

An initial event has an empty previous_event_id and previous_status NONE.
Every later event must identify the immediately preceding event and
reproduce its status as previous_status.

## Working statuses

UNRESOLVED:
The available material does not justify a directional assessment.

SUPPORTED:
The currently available material supports the bounded interpretation.
This does not mean verified, proven, or certain.

CONTRADICTED:
The currently available material weighs against the interpretation.
It does not mean the person or historical possibility has been eliminated.

## Reopening

REOPENED is an event action, not a persistent truth status.

A reopening event must:
- refer to an existing preceding event;
- preserve its previous status;
- set the new status to UNRESOLVED;
- explain what warrants renewed investigation;
- identify the next useful test where possible.

Reopening never erases the earlier assessment.

## References and early research

An interpretation may be recorded before a formal Claim or Evidence Event
exists. Reference arrays may therefore be empty.

When references are supplied, they must be explicit. An empty reference
array means no registered reference has yet been linked. It does not
mean evidence exists implicitly.

Source references may identify catalogues, archival collections,
manuscripts, repositories, finding aids, or other research locations
that have not yet become Evidence Events.

## Provenance

Every event identifies its actor type, actor, platform, and recording
time. AI-generated assessments must be attributed to an AI actor.

An AI assessment must never be represented as a human verification.

## Transition validation

The append-only writer must validate:
- event structure and identifier format;
- unique event identifiers;
- valid JSONL history;
- stable interpretation identity;
- first-event and subsequent-event rules;
- predecessor existence and immediate sequence;
- previous-status consistency;
- reopening requirements;
- provenance.

Schema validation alone is not sufficient to authorize an append.

## Search and research independence

Stewie may pursue ethically and lawfully accessible research paths,
including material that does not name Joan directly.

Stewie may update working interpretations without blanket human approval.
He must preserve alternatives, uncertainty, contradictions, and provenance.

Research independence does not authorize external contact, emails,
records requests, purchases, account creation, access to restricted
material, or publication without explicit user approval.

## Vocabulary separation

Interpretation status is not:
- a Claim status;
- an Evidence Event source status;
- a search-result status;
- an Event Spine event status;
- a Research Effect;
- a finding-packet review status.

CONTESTED remains a distinct contextualization vocabulary term.
It is not silently interchangeable with CONTRADICTED.

## Current-state rule

The event history is authoritative. Any current-state display or
projection must be reproducible from the append-only event sequence.
A projection may be rebuilt; historical events may not be rewritten.
