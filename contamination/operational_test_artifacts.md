# Operational Test Artifact Quarantine

## ARTIFACT-456481

**Classification:** Test-fixture-matched operational artifact
**Active-ledger status:** Withdrawn
**Historical evidentiary status:** No historical evidentiary value established
**Correction:** CORR-000001

### Original record

The following is the original ledger row, preserved verbatim:

    {"artifact_id": "ARTIFACT-456481", "discovery": {"description": "Returned by the search source.", "matched_terms": [], "title": ""}, "found_at": "2026-11-06T00:35:14.024867+00:00", "locator": {"record_identifier": "REC-IA-2"}, "person_slots": [], "provenance": {"actor": "SEARCH_EXECUTOR", "actor_type": "SYSTEM", "platform": "joan-archive", "recorded_at": "2026-11-06T00:35:14.024867+00:00"}, "search_ref": {"execution_event_id": "EVT-PARTIAL-TEST", "search_id": "SEARCH-077456", "target_id": "ST-PARTIAL-TEST"}, "source": {"access_method": "DATABASE", "name": "internet_archive"}}

### Fingerprint

SHA-256 of the original JSONL row, including its terminating newline:

`4284e65bf0b35e3105a8d0535f7ffec9d664a444c02252862e24b354dff8dba2`

### Basis for quarantine

The artifact ID exactly matches the ID calculated from the partial-results test fixture using the repository's deterministic artifact-ID function.

The associated search, target, event, and record identifiers also match that fixture.

Git history places the row's appearance after the November 5 checkpoint and before the November 6 stash snapshot. It is absent from the November 9 committed ledger.

### Limits of the finding

The exact process that wrote the row remains unknown.

The fixture match supports a test-related origin, but does not prove which execution wrote it.

No retrieved historical source has been established from this row. It must not be cited, treated as a discovery, or promoted into historical evidence.

### Preservation rule

This record preserves the original row and the reasoning for its withdrawal. Do not delete or silently rewrite this quarantine record. If new evidence identifies the exact writer or establishes an independent source retrieval, append a review rather than erasing this history.

---

## ARTIFACT-603183

**Classification:** Test-fixture-matched operational artifact
**Active-ledger status:** Withdrawn
**Historical evidentiary status:** No historical evidentiary value established
**Correction:** CORR-000002

### Original record

The following is the original ledger row, preserved verbatim:

    {"artifact_id": "ARTIFACT-603183", "discovery": {"description": "Returned by the search source.", "matched_terms": [], "title": "Synthetic IA result"}, "found_at": "2026-09-25T00:59:56.086400+00:00", "locator": {"record_identifier": "SYNTH-IA-001"}, "person_slots": [], "provenance": {"actor": "SEARCH_EXECUTOR", "actor_type": "SYSTEM", "platform": "joan-archive", "recorded_at": "2026-09-25T00:59:56.086400+00:00"}, "search_ref": {"execution_event_id": "EVT-EXEC-ARRIVAL-001", "search_id": "SEARCH-864255", "target_id": "ST-EXEC-ARRIVAL"}, "source": {"access_method": "DATABASE", "name": "internet_archive"}}

### Fingerprint

SHA-256 of the original JSONL row, including its terminating newline:

`19e0b28367765d8aa5146cb77d3a33921bfb945b7a2d6de27f3631b6c92632f3`

### Basis for quarantine

The original September 25, 2026 regression test,
`research_control/regression_tests/test_search_executor_arrival_integration.py`,
uses a synthetic Internet Archive result with record ID `SYNTH-IA-001`
and title `Synthetic IA result`, under target `ST-EXEC-ARRIVAL`.

Its synthetic execution event is `EVT-EXEC-ARRIVAL-001`.
The repository's deterministic search-arrival ID function produces
`SEARCH-864255` from that target, source, and event.
The Found Artifact ID function produces `ARTIFACT-603183`
from that search ID, the exact synthetic result, and result index zero.

The original test redirected the target, result, event, and search-arrival
outputs to temporary locations, but did not redirect the Found Artifact
writer. The executor called that writer for each located source result,
and the writer defaulted to the production Found Artifact ledger.

The November 9, 2026 change added explicit temporary-ledger isolation
and a byte-for-byte check of the production Found Artifact ledger.

Together, these facts establish a strong test-fixture match and a concrete
test-isolation defect capable of writing this synthetic result to the
operational ledger.

### Limits of the finding

The exact process invocation that wrote this row remains unidentified.
The repository history does not establish that a particular CI run
executed the test and wrote this row.

No independent historical source retrieval has been established.
This row must not be cited, treated as a historical discovery, or
promoted into historical evidence.

### Preservation rule

Retain the original row, its fingerprint, and this reasoning.
Do not delete or silently rewrite this quarantine record.
If execution logs or independent source evidence are recovered,
append a review rather than erasing this history.
