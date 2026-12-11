# Daily Discovery and Four-Role Review

`orchestrate.py` is the discovery-report stage of the daily research workflow. It
consumes the dated JSONL output from `tools/daily_research/sweep.py`.
Completed findings use `tools/findings_pipeline/route_findings.py` for the
separate ordered findings process below.

## Four-role discovery reports

The orchestrator generates four role reports in this operational order:

1. **Explorer** — carries discovery leads forward and identifies sideways context.
2. **Archivist** — checks stable identifiers, page/image anchors, and deduplication.
3. **Hostile Review** — challenges identity, date, OCR, circular-citation, and access assumptions.
4. **Synthesizer** — groups results into bounded lead proposals; it does not create facts.

The separate completed-findings process uses this canonical order:
**Archivist -> Hostile Review -> Synthesizer -> Explorer**.

The former A–H origin-model profile pass is retired. New runs do not load
`model_profiles.json` or generate model-specific reports. The profile file and
previously generated reports are retained as historical artifacts; their presence
does not make those profiles active research directions.

## Outputs

- Dated role reports: `research_queue/agent_runs/YYYY-MM-DD/`
- Replaceable role logic snapshots: `agents/*/daily_logic.md`
- Run summary: `research_queue/agent_runs/YYYY-MM-DD/run_summary.json`
- Deferred leads: `research_queue/agent_runs/YYYY-MM-DD/deferred_leads.json`

The static `agents/*/README.md` files are role contracts. Findings do not rewrite
the instructions that govern their own review. `daily_logic.md` is the
transparent, replaceable findings-based update that the next run can read.

## Safety rules

- The input sweep is discovery, not verification.
- Agent agreement is not independent corroboration.
- Search metadata, OCR, and snippets are not quotations.
- Discovery reports propose leads; they do not establish historical facts.
- Original-source inspection and the archive's evidence controls govern whether
  a record can support an evidence claim.
- This reporting workflow does not itself approve evidence or publish pages.

The GitHub workflow runs the sweep and orchestrator daily, then opens a PR
containing the outputs. It never auto-merges.
