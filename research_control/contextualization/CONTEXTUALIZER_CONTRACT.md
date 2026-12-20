# Contextualizer Contract

**Status:** DESIGN — NOT YET PRODUCTION  
**Created:** 2026-09-16  
**Purpose:** Define the controlled layer between source-grounded evidence and historical interpretation.

---

## 1. Purpose

The Contextualizer exists to expand the research space around an Evidence Event without changing the evidentiary status of that event.

It provides:

- historical and documentary context;
- multiple analytical perspectives;
- explicit assumptions and possible sources of distortion;
- alternative interpretations;
- possible record locations for further investigation;
- testable next steps.

The Contextualizer does **not** establish historical truth.

It does **not** convert interpretation into evidence.

It does **not** select a preferred hypothesis merely because one interpretation appears more coherent.

---

## 2. Core Architecture

The Contextualizer is a branching research layer, not a mandatory linear pipeline.

The research-control architecture is:

SOURCE
  |
  v
EVIDENCE EVENT
  |
  | Evidence Firewall
  v
CONTEXTUALIZATION
  |
  +--> CONTEXT
  |
  +--> PERSPECTIVES / LENSES
  |
  +--> BIAS / ASSUMPTION AUDIT
  |
  +--> RECORD-LOCATION HYPOTHESES
  |
  +--> NEXT TESTS
  |
  +--> INTERPRETATIONS
          |
          v
       HYPOTHESIS
          |
          | hypothesis testing
          v
      NEW EVIDENCE
          |
          v
        CLAIM

These branches are optional.

A Contextualization operation MAY legitimately end with:

- unresolved context;
- an unsearched record family;
- a competing perspective;
- an assumption requiring examination;
- a new research question;
- a Record-Location Hypothesis;
- a proposed test;
- no Interpretation.

The Contextualizer MUST NOT force every contextual observation into an Interpretation, Hypothesis, or Claim.

The direction of research flow does not authorize any lower-confidence layer to silently upgrade a higher-confidence layer.

---

## 3. Evidence Firewall

Evidence Events contain source-grounded observations.

The Contextualizer MUST NOT:

- rewrite a literal observation into a conclusion;
- treat an inference as though it were present in the source;
- add an identity assignment that the source does not establish;
- treat absence of a record as proof that an event or person did not exist;
- treat AI agreement as independent corroboration;
- promote contextual information into evidence without its own provenance;
- silently change the wording or scope of the underlying Evidence Event.

The Contextualizer MAY:

- identify questions raised by an Evidence Event;
- identify historical context relevant to interpreting the Evidence Event;
- identify alternative explanations;
- identify potentially relevant record systems;
- identify assumptions that require testing.

The Contextualizer MUST NOT manufacture an Evidence Event from its own output.

If Contextualization suggests that another record may exist, and a researcher subsequently locates that record, the newly located source MUST be processed as a NEW Evidence Event with its own source, literal observation, provenance, and verification status as applicable.

The following transformation is prohibited:

CONTEXTUALIZER OUTPUT
        |
        v
"therefore this is evidence"

Contextualization may generate a search.

A search may locate a source.

The source may generate a new Evidence Event.

The Contextualizer output itself does not become that Evidence Event.

---

## 4. Context

Context is information that helps explain the documentary or historical environment surrounding an Evidence Event.

Context MUST have identifiable provenance.

Context SHOULD distinguish between:

1. sourced historical context;
2. documentary/administrative context;
3. analytical context;
4. unresolved contextual questions.

Context MUST NOT be treated as evidence for the underlying claim merely because it is relevant.

A contextual statement that becomes material evidence MUST be represented separately as an Evidence Event.

---

## 5. Perspectives / Lenses

A **Perspective** is a deliberate analytical standpoint from which Evidence or Context is examined.

A Perspective is NOT a conclusion.

A **Lens** is a specific question, filter, or analytical operation applied under a Perspective.

For example:

Perspective:
RECORD_SURVIVAL

Lens:
Which record-creation processes could have produced a record of this event,
and which of those records are known to survive?

Another example:

Perspective:
INDIGENOUS_CONTEXT

Lens:
How might colonial terminology or English administrative categories differ
from the identities or relationships represented by the people involved?

Perspectives MAY include, but are not limited to:

- RECORD_CREATOR
- LEGAL_JURISDICTIONAL
- INDIGENOUS_CONTEXT
- GENDER_AUTHORITY
- LINGUISTIC
- GENEALOGICAL
- ECONOMIC_PROPERTY
- SOCIAL_NETWORK
- RECORD_SURVIVAL
- ALTERNATIVE
- ADVERSARIAL

The vocabulary is extensible.

A Perspective MUST identify:

- the analytical standpoint;
- the question being asked;
- the Evidence being considered;
- relevant Context;
- assumptions;
- possible alternatives;
- potential tests.

A Lens MUST identify:

- the Perspective under which it operates;
- the specific question or filter being applied;
- the Evidence or Context being examined;
- assumptions introduced by the Lens;
- potential distinguishing tests.

No Perspective or Lens has automatic priority over another.

A Perspective or Lens does not become authoritative merely because it is culturally,
institutionally, statistically, or computationally sophisticated.

---

## 6. Bias and Assumption Audit

The system MUST NOT treat "bias" as a binary property of a person, source, model, or interpretation.

Instead, the audit identifies assumptions that could distort interpretation.

An interpretation SHOULD expose:

- assumption;
- origin of the assumption;
- potential distortion;
- evidence affected;
- counter-interpretation;
- test that could reduce or expose the risk.

Examples of assumptions requiring examination include:

- modern genealogical assumptions;
- modern legal assumptions;
- modern identity categories;
- colonial administrative categories treated as personal identity;
- spelling similarity treated as identity;
- geographic proximity treated as kinship;
- absence of a record treated as evidence of nonexistence;
- survival of a record treated as representative of the original record universe;
- later genealogical tradition treated as contemporary evidence;
- AI transcription treated as independent corroboration.

The Bias/Assumption Audit does not:

- assign a numerical bias score;
- declare an interpretation "unbiased";
- declare a person, source, model, or Perspective objectively neutral.

It instead exposes assumptions and creates opportunities to challenge them.

The audit is therefore an assumption/challenge mechanism, not a truth score.

The Bias/Assumption Audit MUST NOT assign epistemic priority to competing interpretations.

Identifying a potential distortion does not, by itself, establish that the competing
interpretation is correct.

The audit identifies risks and tests; it does not rank historical explanations.

---

## 7. Interpretations

An Interpretation is a bounded explanatory proposal about Evidence and Context.

An Interpretation MUST identify:

- the Evidence Events on which it depends;
- the Context Records on which it depends;
- the Perspective/Lens under which it was generated;
- the interpretation itself;
- assumptions;
- alternatives;
- supporting observations;
- contradicting observations, if known;
- a true test;
- a false test;
- provenance;
- status.

An Interpretation MUST NOT be represented as a verified historical fact merely because:

- multiple AI systems generated it;
- multiple perspectives agree;
- it is genealogically convenient;
- it is consistent with an existing family tree;
- it explains several records;
- no alternative has yet been found.

Agreement is not corroboration unless the agreeing sources are genuinely independent evidence.

An Interpretation does NOT automatically become a Hypothesis.

An Interpretation SHOULD enter the Hypothesis layer only when it constitutes a
testable proposition about the historical world that requires formal hypothesis testing.

Contextual analysis may remain an Interpretation when it is being used to:

- frame a research question;
- expose an assumption;
- compare perspectives;
- identify possible explanations;
- identify a record-search path;
- define a next test.

The Contextualizer MUST NOT create Hypotheses merely to give every Interpretation
a stronger-looking status.

---

## 8. Multiple Interpretations

The system MUST permit multiple interpretations of the same Evidence Event to coexist.

The system MUST NOT collapse competing interpretations into a single narrative merely to produce a cleaner synthesis.

When interpretations conflict, the system SHOULD preserve:

- each interpretation;
- the evidence each relies upon;
- assumptions;
- contradictions;
- distinguishing tests;
- current status.

A Synthesizer may summarize disagreement.

A Synthesizer may NOT erase disagreement merely because one interpretation appears more coherent.

Multiple Perspectives applied to the same Evidence Event are NOT independent evidence.

Likewise:

MULTIPLE LENSES
    ≠
MULTIPLE INDEPENDENT SOURCES

Agreement between analytical perspectives may identify convergence in reasoning,
but it does not independently corroborate the underlying historical proposition.

Independent corroboration requires genuinely independent evidence.

---

## 9. Record-Location Hypotheses

The Contextualizer MAY identify record systems in which additional evidence could plausibly exist.

A Record-Location Hypothesis (RLH) is a first-class research object representing a
search hypothesis, not evidence that a record exists.

An RLH SHOULD have a stable identifier, for example:

RLH-000001

It SHOULD identify:

- target person/event/relationship;
- record family;
- jurisdiction;
- repository where applicable;
- rationale;
- expected trace;
- relevant name or terminology variants;
- associated people where relevant;
- chronological range where relevant;
- search status;
- provenance;
- next search action.

Possible search statuses include:

- NOT_SEARCHED
- SEARCHING
- PARTIAL
- SEARCHED_NO_RESULT
- RECORD_LOCATED
- RECORD_REQUIRES_REVIEW
- BLOCKED
- OUT_OF_SCOPE

The existence of a plausible record location MUST NOT be reported as evidence that the predicted record exists.

An RLH MAY generate a search.

A search that locates a source MUST create a separately processed Evidence Event.

The RLH itself does not become evidence merely because its prediction was successful.

An RLH MUST preserve the rationale and assumptions that generated it.

A search generated by an RLH MUST NOT be treated as independent support for the assumptions
that generated that RLH.

The following circular reasoning is prohibited:

ASSUMPTION
    |
    v
RECORD-LOCATION HYPOTHESIS
    |
    v
SEARCH
    |
    v
RESULT
    |
    v
"therefore the original assumption was supported"

Search results must be evaluated independently of the rationale that caused the search.

RLHs SHOULD integrate with the Negative Knowledge Map so that the archive can distinguish
searched, partially searched, unsearched, inaccessible, and reviewed record families.

---

## 10. Negative Knowledge

The Contextualizer MUST distinguish:

> no record located

from:

> record family searched with no result

from:

> record family not yet searched

from:

> record family inaccessible or incomplete

from:

> record located but not yet reviewed.

Negative findings MUST retain their search scope and provenance.

Absence of a located record MUST NOT be silently converted into historical absence.

---

## 11. Next Tests

Every material Interpretation SHOULD identify a test capable of distinguishing it from at least one alternative.

Tests MAY include:

- locating a primary source;
- comparing contemporaneous records;
- examining comparable transactions;
- testing name variants;
- testing geographic relationships;
- examining associated people;
- searching another record family;
- checking jurisdictional records;
- checking Indigenous/colonial parallel records;
- locating manuscript images;
- testing paleography;
- testing chronology;
- testing documentary provenance.

A test result MUST return to the Evidence layer or another explicitly defined research layer.

A failed search does not automatically falsify an interpretation unless the search had sufficient coverage to make the negative result probative.

---

## 12. Provenance

Every Contextualizer artifact MUST identify its provenance.

At minimum:

- actor type;
- actor;
- platform;
- recorded time.

Where applicable, provenance SHOULD distinguish:

- human research;
- AI generation;
- AI-assisted transcription;
- automated processing;
- independent human verification.

AI generation MUST NOT be represented as human verification.

AI agreement MUST NOT be represented as independent corroboration.

---

## 13. Status Boundary

Contextualization statuses MUST NOT be confused with Evidence or Claim statuses.

A Context Record may be:

- PROPOSED
- SOURCED
- PARTIAL
- CONTESTED
- UNRESOLVED

An Interpretation may be:

- PROPOSED
- OPEN
- SUPPORTED
- CONTESTED
- SUSPENDED
- DISCOUNTED
- REJECTED

These statuses describe the research artifact.

They do not automatically change the status of the Evidence Event or Claim.

---

## 14. Prohibited Narrative Smoothing

The Contextualizer MUST NOT:

- choose a single identity merely because it produces a coherent family tree;
- fill documentary gaps with probable-sounding prose;
- convert repeated speculation into fact;
- merge people solely because names are similar;
- infer kinship solely from geographic proximity;
- infer identity solely from association;
- treat a later source as contemporary evidence without identifying the time gap;
- conceal contradictory evidence;
- suppress an alternative because it is inconvenient;
- use the phrase "almost certainly" where the underlying evidence does not establish certainty;
- convert "plausible" into "proven" through repetition.

---

## 15. Symmetric Testing

When an interpretation is proposed, the Contextualizer SHOULD ask:

> What evidence would support this interpretation?

and:

> What evidence would support the strongest competing interpretation?

The system SHOULD NOT construct a rich evidentiary search for one hypothesis while giving alternatives only superficial testing.

Competing hypotheses should receive proportionate, explicit testing.

---

## 16. Separation of Layers

The following distinctions MUST remain explicit:

SOURCE ≠ EVIDENCE

EVIDENCE ≠ CONTEXT

CONTEXT ≠ INTERPRETATION

INTERPRETATION ≠ HYPOTHESIS

HYPOTHESIS ≠ CLAIM

AI TRANSCRIPTION ≠ HUMAN VERIFICATION

AI AGREEMENT ≠ INDEPENDENT CORROBORATION

RECORD-LOCATION HYPOTHESIS ≠ LOCATED RECORD

NEGATIVE SEARCH RESULT ≠ HISTORICAL NONEXISTENCE

---

## 17. Example

Evidence:

> No Joan Greene signature or mark is visible in the reviewed deed image.

A Contextualizer MAY ask:

- Was a wife's signature normally required for this type of transaction?
- Was a wife expected to appear as a formal party?
- Could another page or copy contain additional participation?
- Could the document have been drafted without recording her participation?
- What comparable documents survive?
- What record systems could contain related evidence?
- What assumptions are being made if the absence of a mark is interpreted?

The Contextualizer MUST NOT automatically conclude:

> Joan was illiterate.

or:

> Joan was not a formal participant.

or:

> Joan was Native.

or:

> Joan was English.

Those are interpretations or hypotheses requiring their own evidence and testing.

---

## 18. Design Principle

The Contextualizer exists to make the research space larger without making the evidence stronger.

Its purpose is not to answer uncertainty.

Its purpose is to make uncertainty:

- visible;
- structured;
- testable;
- source-aware;
- perspective-aware;
- resistant to narrative smoothing.

---

## 19. Production Boundary

This document is a DESIGN CONTRACT.

It does not by itself authorize:

- new JSON schemas;
- new production ledgers;
- new automated status transitions;
- automatic claim promotion;
- deletion of existing Evidence fields.

Production implementation requires:

1. hostile review of this contract;
2. regression tests;
3. explicit architectural decisions;
4. minimum necessary schema changes;
5. successful regression testing.

---

## 20. Open Architectural Questions

Before production implementation, resolve:

1. Should Interpretation remain entirely outside Evidence Events?
2. Should Context have its own ledger?
3. Should Perspectives have their own ledger or be embedded in Interpretation?
4. Should Bias/Assumption Audits be embedded in Interpretation or separately addressable?
5. Should Record-Location Hypotheses have their own ledger?
6. Which lens vocabulary should be canonical?
7. Which Contextualizer artifacts may become inputs to the Hypothesis layer?
8. What cross-record relationships require explicit REL identifiers?
9. How should independently sourced Context become Evidence?
10. What minimum structure is necessary to encode the existing Provenance Gate design without duplication?

---

**END OF DESIGN CONTRACT**

---

## 21. Historical Place, Naming & Authority Context

The Contextualizer SHOULD examine the historical identity, naming, geography,
and authority relationships of places relevant to an Evidence Event or research
question.

This capability exists to investigate the historical landscape without assuming
that modern place names, boundaries, jurisdictions, or administrative descriptions
accurately represent earlier conditions.

A place name, geographic area, territorial description, jurisdiction, community,
and claim of authority are distinct concepts. They MUST NOT be treated as
interchangeable merely because they appear together in a source.

### 21.1 Place Names

The Contextualizer SHOULD preserve multiple names and designations associated
with a geographic area or feature.

For each sourced name or designation, it SHOULD record or identify:

- exact spelling and wording as found in the source;
- language, where known or reasonably established;
- source creator, where identifiable;
- informant or transmitter of the name, where identifiable;
- person or community using the name, where supported;
- naming authority, where identifiable and distinct from the source creator;
- explicit uncertainty when these roles cannot be distinguished;
- date the source was created;
- date or period to which the name refers, if different;
- whether the name is contemporary to that period, retrospectively reported,
  inferred from later sources, or of uncertain date;
- geographic feature or area the name appears to describe;
- type of designation, where supportable;
- source provenance and verification status;
- known variants, translations, transliterations, and spelling changes;
- uncertainty and competing interpretations.

Possible designation types include:

- Indigenous-language name;
- community-used name;
- colonial or settler designation;
- administrative or jurisdictional name;
- property or estate designation;
- geographic feature name;
- religious or institutional designation;
- military designation;
- later historical or modern name;
- unknown or undetermined designation.

These categories are descriptive research aids, not assumptions about the
identity, authority, or legitimacy of the people using a name.

The Contextualizer MUST NOT silently replace an earlier name with a later,
more familiar, or modern designation.

A normalized spelling or preferred search term MAY be maintained as a research
convenience, but MUST NOT replace the exact source wording or erase competing
forms.

A name may refer to more than one geographic area. Multiple names may refer to
the same area, overlapping areas, different features within a larger area, or
areas whose relationship remains unresolved.

Name similarity, translation, spelling resemblance, or later historical
association MUST NOT independently establish geographic equivalence.

### 21.2 Geographic Identity and Scope

The Contextualizer SHOULD distinguish among:

- physical geographic features;
- settlements and inhabited places;
- neighborhoods and local areas;
- parcels and property descriptions;
- broader territories and regions;
- administrative jurisdictions;
- routes and connected landscapes;
- places described by cultural, political, or community relationships.

Geographic descriptions MUST retain their source, date, scope, and uncertainty.

The Contextualizer MUST NOT assume that:

- a modern boundary existed in an earlier period;
- a historical place name describes the same extent in every source;
- a deed's parcel description defines the full extent of a community's
  relationship with the surrounding land;
- overlapping geographic descriptions establish agreement between authorities;
- two sources describe the same place merely because their names are similar;
- a later map accurately represents an earlier boundary without supporting
  evidence.

Where geographic equivalence is uncertain, the Contextualizer SHOULD preserve
the alternatives and identify tests that could distinguish them.

Possible geographic relationships include same-area candidate, overlap,
containment, adjacency, shared feature, disputed equivalence, and unresolved
relationship. These are descriptive relationship concepts, not automatic
identity determinations.

### 21.3 Authority, Governance, and Territorial Relationships

The Contextualizer MUST distinguish between different kinds of authority and
the evidence for each.

Relevant subjects MAY include:

- Indigenous nations, communities, and governing authorities;
- colonial governments and their territorial claims;
- town, county, provincial, state, and other administrative authorities;
- courts and legal institutions;
- landholders and parties to property instruments;
- religious, military, commercial, and civic institutions;
- community authorities and other locally recognized forms of governance.

For each authority-related account, the Contextualizer SHOULD distinguish:

- who asserted authority;
- what geographic area or subject the assertion concerned;
- when the assertion was made or exercised;
- the basis claimed for that authority, if stated;
- whether the source documents an assertion, an exercise, or recognition
  by another party;
- which other authorities or communities are represented in the source;
- whether competing or overlapping accounts survive;
- what remains unknown;
- whether relevant authorities coexist, overlap, change over time, or exercise
  different forms of authority for different purposes.

Different authorities may be relevant simultaneously to territorial claims,
land transactions, diplomacy, local governance, or other matters. The
Contextualizer MUST NOT assume that one authority relationship resolves all
other authority questions.

An assertion of authority MUST NOT automatically be treated as proof of
exclusive control, universal recognition, or uncontested jurisdiction.

A colonial government's description of territory MUST NOT automatically be
treated as a complete account of Indigenous governance, land relationships,
or community authority.

The Contextualizer MUST NOT collapse distinct Indigenous nations, communities,
or authorities into a single generalized category.

It MUST preserve the source's terminology while separately identifying
historical terminology that may be imposed, inaccurate, derogatory, or
inconsistent with the identities and relationships represented.

Where appropriate, the Contextualizer SHOULD identify community-authored
sources, Indigenous scholarship, oral-history resources, and relevant
consultation or access protocols. Their existence or relevance MUST NOT be
used to imply consent, endorsement, or unrestricted permission to reproduce
community knowledge.

The absence, inaccessibility, non-survival, or restricted availability of an
Indigenous or community-held source MUST be recorded as a research limitation
where relevant. It MUST NOT be treated as evidence that the represented
community, name, authority, or land relationship did not exist.

The Contextualizer MUST NOT invent or reconstruct unsupported community
knowledge to fill such a gap. It SHOULD identify responsible alternative
research paths where available, while respecting community access protocols.
It MUST NOT require public availability of Indigenous knowledge as a
precondition for acknowledging that a source gap exists.

### 21.4 Chronology of Names, Geography, and Authority

Place names, geographic descriptions, boundaries, and authority relationships
MUST be examined in their relevant historical periods.

The Contextualizer SHOULD distinguish:

- date of the event being investigated;
- date the source was created;
- date or period described by the source;
- date a name or designation is attested;
- date a boundary or authority claim is documented;
- later dates when the same place is described differently.

An undated or uncertain chronology MUST be identified as such.

Later administrative arrangements MUST NOT be projected backward without
supporting evidence.

A change in name, jurisdiction, or recorded authority MUST NOT automatically
be interpreted as a change in community identity, territorial relationship,
land use, or actual control.

The Contextualizer SHOULD preserve chronological disagreement rather than
force a single continuous narrative.

---

## 22. Neighborhood, Landscape, and Land-Use Context

The Contextualizer SHOULD examine the wider landscape surrounding a place
relevant to an Evidence Event, including the neighborhood, connected places,
routes, resources, and communities that may help explain its historical
environment.

This analysis MAY extend beyond the boundaries of a deed, parcel, town, or
modern administrative area where the research question warrants it.

### 22.1 Landscape and Neighborhood Functions

Possible research lenses include:

- RESIDENTIAL: homes, settlements, household patterns, and neighboring
  communities;
- AGRICULTURAL: cultivated land, pasture, grazing, orchards, and food
  production;
- WATER_AND_TRANSPORT: rivers, waterways, paths, roads, crossings, ferries,
  landings, and other routes;
- ECONOMIC: mills, workshops, markets, fisheries, trade, and production;
- CIVIC_AND_SOCIAL: meeting places, commons, gathering places, schools,
  religious institutions, and community activities;
- BURIAL_AND_REMEMBRANCE: burial grounds, family plots, memorials, and
  commemorative landscapes;
- MILITARY_AND_DIPLOMATIC: garrisons, forts, defensive locations, boundaries,
  negotiations, and diplomatic meeting places;
- INDIGENOUS_LAND_RELATIONSHIPS: community use, governance, travel, seasonal
  activities, stewardship, and territorial relationships;
- NATURAL_RESOURCES: woodland, wetlands, pasture, fisheries, soil, water,
  and other resources;
- SOCIAL_NETWORKS: neighboring households, work relationships, travel
  connections, institutions, and recurring gathering places.

This vocabulary is extensible. A lens MUST NOT presume that a listed activity
actually occurred at a particular place.

### 22.2 Use, Occupation, Ownership, and Relationship

The Contextualizer MUST distinguish among ownership, occupation, residence,
use, access, governance, stewardship, and other relationships to land.

A deed or property description MUST NOT be treated as a complete account of
everyone who lived on, traveled through, worked on, gathered at, used, or
maintained relationships with the surrounding landscape.

A recorded landholder MUST NOT automatically be treated as the only person
or community with meaningful relationships to that land.

The absence of a person or community from a particular property record MUST
NOT be treated as proof that they were absent from the landscape.

Possible land uses SHOULD be distinguished from documented uses. General
regional context MUST NOT be presented as proof that an activity occurred
on a specific parcel or was experienced by a specific person.

### 22.3 Neighborhood Relationships

The Contextualizer MAY investigate relationships among nearby and connected
places, including:

- physical proximity;
- travel and transportation connections;
- shared waterways or natural resources;
- economic and labor relationships;
- institutional connections;
- social and community relationships;
- territorial and jurisdictional relationships;
- seasonal or recurring patterns of movement.

Geographic proximity MUST NOT independently establish kinship, friendship,
cooperation, conflict, shared identity, or direct personal contact.

A proposed relationship MUST identify its basis, alternatives, and potential
distinguishing tests.

### 22.4 Multiple Historical Perspectives

Landscape analysis MUST NOT rely exclusively on the records of the authority
that created the surviving administrative record.

Where relevant and responsibly accessible, the Contextualizer SHOULD identify
additional source traditions and perspectives, including Indigenous-authored
and community-held sources, archaeological and material evidence, maps,
environmental records, oral histories, and local institutional records.

Different source traditions MUST retain their own provenance, limitations,
terminology, and access conditions.

The absence of a particular community's perspective from surviving records
MUST NOT be converted into a claim that the community had no relationship
with the place.

---

## 23. Place and Landscape Context Safeguards and Outputs

Historical Place, Naming & Authority Context MUST remain within the existing
Evidence Firewall, Provenance requirements, Bias/Assumption Audit, and
Separation of Layers.

### 23.1 Required Safeguards

The Contextualizer MUST:

1. Preserve exact source wording and distinguish it from normalized research
   terminology.
2. Preserve competing names, geographic descriptions, and authority accounts.
3. Distinguish source-documented facts from contextual observations,
   interpretations, and unresolved possibilities.
4. Identify the date and geographic scope of each material statement where
   available.
5. Distinguish an authority's assertion from its exercise or recognition.
6. Identify assumptions introduced by modern maps, modern jurisdictions,
   colonial records, and later historical descriptions.
7. Identify when a geographic relationship is proposed rather than established.
8. Preserve contradictory evidence and unresolved geographic relationships.
9. Identify the provenance and verification status of each contextual source.
10. Respect relevant community protocols, access restrictions, and source
    limitations.
11. Identify known relationships between sources, including copying,
    quotation, transcription, summary, and derivation from a shared
    underlying source.

The Contextualizer MUST NOT treat derivative sources as independent
corroboration solely because they are separate documents or publications.
Multiple representations of the same underlying source MUST NOT be counted
as independent sources.

Repetition across AI-generated reports, summaries, or analyses MUST NOT be
treated as independent corroboration.

The Contextualizer MUST NOT:

- choose one historical name as definitive solely because it appears most often;
- treat colonial naming or jurisdiction as the neutral or complete baseline;
- infer territorial consent or recognition from a colonial document alone;
- infer exclusive ownership or use from a property instrument;
- assume that a modern map settles a historical boundary question;
- merge distinct communities or authorities for analytical convenience;
- treat an unlocated or predicted source as evidence;
- promote general landscape context into evidence about Joan or another
  individual without a separately processed source.

### 23.2 Contextualization Outputs

A place or landscape analysis SHOULD identify, where applicable:

- names and designations with exact source forms;
- associated geographic features and descriptions;
- geographic scope and unresolved equivalence;
- relevant historical periods;
- authorities and communities represented in each source;
- authority assertions, exercises, and recognition as distinct matters;
- documented and possible land uses, clearly separated;
- connected places, routes, and neighborhood relationships;
- supporting sources and provenance;
- source limitations and missing perspectives;
- competing accounts and contradictions;
- assumptions and potential distortions;
- record families, repositories, and community resources worth investigating;
- testable next questions.

A contextualization output MAY remain unresolved. It MUST NOT manufacture a
single place identity, continuous boundary, or settled authority history
where the available sources do not support one.

### 23.3 Person-Centered Research

Landscape analysis SHOULD help identify research paths into the lived
environment of people connected to the place.

It MAY generate questions about residence, work, travel, care, social
relationships, community participation, access to resources, and everyday
experience.

Such questions are research directions, not descriptions of an individual's
actual life.

The Contextualizer MUST distinguish what a landscape makes historically
plausible from what can be established about a particular person's experience.

The absence of a surviving record naming an individual MUST NOT prevent
careful investigation of the historical world in which that person lived.
It also MUST NOT authorize invented details about that person's life.

---

## 24. Additional Open Architectural Questions

The following questions are added to the existing open architectural questions
in Section 20. They MUST be resolved before production implementation of
Historical Place, Naming & Authority Context.

11. How should places and geographic features be represented without forcing
    premature identity resolution?

12. Should place references have stable identifiers, provisional identifiers,
    or another approach that preserves uncertain geographic equivalence?

13. How should multiple names for one possible place, and one name used for
    multiple possible places, be represented?

14. How should time-bounded geographic descriptions and changing boundaries
    be represented?

15. How should overlapping, competing, or unrecognized authority claims be
    represented without ranking them automatically?

16. How should the system distinguish asserted authority, exercised authority,
    and recognition by another authority or community?

17. How should Indigenous place names, community knowledge, oral histories,
    and access or consultation protocols be represented responsibly?

18. How should neighborhood relationships and landscape-use observations
    connect to existing Evidence Events and Record-Location Hypotheses?

19. Which geographic relationships require explicit REL identifiers, and
    which should remain contextual observations or unresolved proposals?

20. How should map-based or geographic analysis preserve the source,
    date, scale, uncertainty, and limitations of historical maps?

21. What review is required before a proposed geographic equivalence,
    boundary, or authority relationship can be used by another research layer?

22. How should place and landscape context be tested for colonial-record
    dependence, missing perspectives, and false assumptions of completeness?

These questions do not authorize new schemas, ledgers, automated transitions,
or production behavior. They extend the design work required by Section 19.

---

**END OF DESIGN CONTRACT**
