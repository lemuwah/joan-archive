# Corrections Log

This archive makes mistakes. When we find them, we document the fix publicly — what was wrong, how we caught it, what changed, and what's still open. This is what peer-reviewed journals do. It's what keeps the archive credible.

---

## Correction #1: Pawtuxet Deed Citation Invalidated

**Date identified:** 2026-08-31  
**Date confirmed:** 2026-09-01  
**Severity:** CRITICAL — affected core evidence claims across the entire archive

### What was wrong

The archive listed a deed dated 19 May 1682 (John Greene → William Carpenter, £10, Joan's "free & voluntary consent") as **Tier 1 — Primary**, citing "Records of RI & Providence Plantations Vol. VII, pp. 177–178."

This was presented as Joan's second legal appearance — making her documentary footprint "two independent legal acts, five weeks apart." The README, live site, source spine, lifecycle matrix, and multiple research files all treated this as proven fact.

### How we caught it

During a Pawtuxet land investigation on 2026-08-31, the verbatim deed text could not be located in any digitized primary source. The citation was then tested directly:

- **Bartlett's Vol. VII covers 1770–1776** (Revolutionary era), not the 1680s
- **Pages 177–178 contain 1773 Gaspee commission records** — Chief Justice Smythe's request and the commissioners' letter to Lord Dartmouth
- **Bates (1918–19)** — the most authoritative secondary source on John Greene of Quidnessett — does not mention a Pawtuxet deed at all

The citation is definitively dead. It points to the wrong century.

### What changed

**Files corrected (13+):**
- `index.html` (live site) — 20 patches: all "two appearances" → "one verified appearance"; Pawtuxet entries marked SUSPENDED; Documents table badge changed
- `README.md` — complete rewrite: "appears twice" → "appears once"
- `theory/source_spine.md` — Pawtuxet entry downgraded from 🟢 to ⚠️ SUSPENDED; new status tag added
- `theory/1682_deed_lifecycle.md` — Node 3 (Pawtuxet) suspended throughout
- `theory/proof_pieces/09_pawtuxet_problem.md` — created (full search documentation)
- `theory/proof_pieces/10_independent_john.md` + addendum — single-appearance analysis
- `primary_sources/index.md` — Pawtuxet entry downgraded
- `primary_sources/source_intake_queue.md` — hero priority flipped to home-place deed
- `research/pawtuxet_deed_investigation.md` — Vol. VII kill documented with page contents
- `research/open_leads.md` — citation killed, status updated
- `contamination/vol_vii_citation_kill.md` — created (full contamination trace)
- `notes/` files — suspension notices added to dated research notes
- `contradictions/warwick-pawtuxet-overlap.md` — C1 suspension notice added
- `primary_sources/greene-certificate-1679.md` — Pawtuxet reference flagged

**What we did NOT change:** Dated agent cycle outputs (`agents/` folder) are preserved as-is. They represent what we believed on that date. Editing them retroactively would be narrative smoothing — a Law 1 violation. The git history shows when the error was introduced and when it was caught.

### What's still open

The Pawtuxet deed is **SUSPENDED, not deleted.** It may still exist in:
1. RI Land Evidences Vol. I original manuscript (FamilySearch Film 564389)
2. A Providence town-level deed book (Pawtuxet was under Providence jurisdiction)
3. Peirce Manuscripts (FamilySearch films 22291–22292)
4. North Kingstown town records (if they survived the fire)

A direct query to RI State Archives would resolve this definitively.

### Follow-up sweep (2026-09-01, second pass)

A repository-wide grep after the first pass found the Pawtuxet deed still stated as fact in places the first pass missed. Corrected without rewriting the surrounding analysis:

- `index.html` — "This Month's Focus" box, the "Places Joan/e should appear" list (Pawtuxet row was still marked *Present*), Question 1 body text, hypothesis stress-test matrix (two cells), Open Question closing paragraph ("appears twice"), and a mojibake `⚠️` left by an earlier automated patch
- `joan-constellation.html` — Joan node and Pawtuxet deed node relabelled SUSPENDED; Bates→Pawtuxet link changed from *connects* to *differs* (Bates does not mention it)
- `data/archive.json`, `data/research/{sources,evidence,claims}.jsonl` — S04 / SRC-1682-PAWT / E03 downgraded from Tier 1 to suspended; C01 restated as one verified appearance; S04 removed from C02's source list
- `theory/` — proof pieces #02, #05, #06, #10; `1672_deed_lifecycle.md` Node 7; `1682_deed_lifecycle.md` GAP-4 (was still "HIGHEST PRIORITY" after the spine had resolved it); `anashuecot_kin_map.md`, `greene_sibling_map.md`, `corpus_map.md`
- `people/john_greene_quidnessett.md`, `people/five_john_primary_source_trail.md`
- Removed the five one-off `workflow_dispatch` patch workflows in `.github/workflows/` whose edits have all landed (one of them is the source of the mojibake and would reintroduce it if re-run)

### The impact on Joan

If the Pawtuxet deed doesn't exist, Joan has **ONE verified legal appearance** — the March 24, 1682 home-place deed. This makes her documentary footprint uniquely thin among comparable Quidnessett wives and strengthens Model A (Indigenous woman who entered the English record system through marriage). See `theory/proof_pieces/10_independent_john_addendum_single_appearance.md`.

---

## Correction #2: "Or to her mother if she survive" — wording not found in any source

**Date identified:** 2026-09-01  
**Severity:** CRITICAL — the phrase was the archive's central documentary anomaly and the basis of the matrilineal-inheritance argument (proof piece #5 Part 2, #06 Part 5, #08, the live-site stress-test matrix)

### What was wrong

The archive quoted the 24 March 1681/82 home-place deed as containing the clause **"or to her mother if she survive"**, read as John Greene naming *Joan's* mother as a contingent beneficiary — which has no parallel in English dower practice.

### How we caught it

While checking the March deed after the Pawtuxet correction, the two sources the archive actually holds were read verbatim:

- **F.L. Greene 1894, p. 10** (archive.org OCR): *"each of said sons to pay thirty shillings annually as long as their father or mother should live."* — a paraphrase; "their mother" is Joan.
- **Worth 1921, RI Land Evidences Vol. I abstracts, pp. 173–174** (the page in `images/1682.jpg`): *"...unto John Green... and after his decease to Joane Greene, his wife"*; *"at the decease of... John and Joane Greene... James Greene... shall have... the Premises forever."* John Greene alone signs.
- **NK Land Records manuscript** (`images/johntodaniel.jpg`, FamilySearch DGS 008204949 img 10): legible fragments read "...John Green dureing his naturall life and [Joane] Green his Wife... dureing her naturall life..."; signature block shows John Green alone.

None contains "her mother." Git history shows the phrase first appeared on the live site on 2026-07-17 (`96a4c2e`) with the label *"Verbatim transcription still required [PENDING]"* and an unresolved citation ("SK Land Evidence Vol. IV"). The PENDING label was later dropped and the phrase was analyzed as fact from 2026-08-30 onward. Most likely vector (inference): a pronoun shift from F.L. Greene's "their mother" to "her mother."

Two adjacent overclaims fell out of the same read: **"Joan's consent was required"** and **"Joan signs with her mark"** on the March deed. In both the abstract and the manuscript signature block, John is the sole grantor and signatory; Joan is a named beneficiary.

### What changed

- `contradictions/mother-clause-wording.md` created — side-by-side readings, git provenance, what survives, what would close it
- Every quotation of the phrase in `README.md`, `index.html`, `joan-constellation.html`, `theory/source_spine.md`, `theory/1682_deed_lifecycle.md`, `theory/joan_firewall.md`, proof pieces #01/#04/#05/#06/#08/#09/#10/#10-addendum, `primary_sources/`, `people/` now carries **⚠️ WORDING UNVERIFIED**. The analyses built on it are left in place, marked conditional (Law 1).
- `primary_sources/homeplace-1682.md` — the archive.org link was mislabelled "Original manuscript — F.L. Greene 1894"; it is Worth 1921. Corrected; both sources now cited separately.
- `research/open_leads.md` — new leads 19b (transcribe DGS 008204949 imgs 9–12) and 19c (F.L. Greene has John Sr. alive in 1686 and 1692, contradicting Bates's pre-1685 death — held open, not resolved).

### Addendum (same day): Bates 1918 p. 77 pulled

Bates's own paraphrase — *"Greene and his wife Joan deeded to their sons ... thirty shillings a year ... so long as either parent lived"* — also lacks "her mother," but names **Joan as co-grantor**, which the abstract and manuscript signature block do not show. That is now a held contradiction (`contradictions/mother-clause-wording.md` §1d), so "Joan as a party to the deed" is downgraded to *contested*, not *refuted*. Page images for Bates pp. 74, 77 and F.L. Greene p. 10 added to `images/`; `primary_sources/bates-1918.md` created (it was linked from `primary_sources/index.md` but did not exist).

### What's still open

The phrase is **unverified, not disproven** (Law 3). Worth's abstracts drop text with ellipses; the manuscript has not been fully transcribed. A full transcription of the two March 1681/82 instruments in the North Kingstown record book is now the single most valuable digitization ask in this archive.

### The impact on Joan

What is verified is smaller and plainer than what the site said: Joan is named as John's wife, and as the person who receives the sons' 30 shillings a year after John dies, for her life. If the manuscript matches the abstract, the "mother clause" is an ordinary provision and the anomaly reduces to the one that was always the strongest — her forty-year silence and the fact that F.L. Greene, writing in 1894, could say *"nothing further is known about her."*

---

## Correction #3: La Mance / Joan Beggarly — Model G Elimination

**Date identified:** 2026-08-30  
**Date confirmed:** 2026-09-01  
**Severity:** HIGH — affected genealogical databases (10,000+ tree entries) and was the only named maiden-name claim for Joan

### What was wrong

Multiple genealogy databases and compiled trees listed Joan Greene of Quidnessett's maiden name as "Beggarly" or "Beggerly," tracing to La Mance's 1904 compilation. This conflated two different women married to two different John Greenes:

- **Alice Daniels** → married Richard Beggarly in England → he refused to come to New England → she came alone → Winthrop called her "the wife of one Beggarly" and thought she was scandalous → she married **Surgeon John Greene of Warwick** December 1638 → died c. January 1643/44
- **Joan (Unknown)** → married **John Greene of Quidnessett** → alive 1682

The timeline is impossible: Alice Daniels Beggerly died 38 years before Joan appears in the 1682 deed. They married different John Greenes (Warwick vs. Quidnessett). La Mance confused the two Johns in 1904, and 10,000+ genealogy tree entries inherited the error.

### How we caught it

During the Aug 30 alternative identity audit (proof piece #04), the Winthrop Papers index confirmed a "Mrs. Beggarly (Beggerly)" exists, and the archive owner identified the full chain: Alice Daniels → Richard Beggarly → Surgeon John of Warwick → death c. 1643/44. Timeline eliminates the connection completely.

### What changed

- Model G in `theory/joan_ancestry_shadow_models.md` — status changed to 🔴 ELIMINATED
- `theory/proof_pieces/04_alternative_identity_audit.md` — Model C (Beggarly) closed with full evidence chain
- This correction serves as the canonical elimination record that `analysis.html` Model G should link to

### The impact on Joan

The only specific maiden-name claim for Joan is dead. Her maiden name is unknown. Every genealogy database entry listing "Joan Beggarly" or "Joan Beggerly" as wife of John Greene of Quidnessett is a La Mance error from 1904.

---

## Correction #4: Living-Person Data File Removed (Privacy Protection)

**Date identified:** 2026-11-30  
**Type:** Privacy protection — not an evidentiary correction  
**Severity:** Not applicable — concerns personal data, not the documentary record

### What was wrong

A data file containing information about living individuals was present in the public repository tree, publicly accessible since 2026-07-29. Its contents concerned personal data, not historical evidence, and continued public availability was not appropriate.

### How we caught it

During a rights, consent, and sensitivity audit of the archive, the file was identified as living-person data exposed on the public branch. The audit did not read or reproduce its contents.

### What changed

The file was removed from the current public tree. No historical claim is retracted and no research analysis is affected — this is a privacy-protection action, not an evidentiary correction. Under the archive's no-rewrite policy, Git history is preserved and unchanged; the removal stops current public access only.

### What's still open

Historical commits, any forks, and cached copies retain the material. Full remediation (history rewrite, cached-view purging, fork cleanup) is tracked separately and was not performed here. The removal concerns personal data alone and does not change any conclusion about Joane Greene or the documentary record.

---

*This log is maintained under the 7 Laws of the Joan Archive.*  
*If you find an error in this archive, please report it via [GitHub Issues](https://github.com/lemuwah/joan-archive/issues).*
