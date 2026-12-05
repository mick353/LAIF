# Overhaul delivery record

## Evidence reader programme

The whole-document reader continues [Claude's evidence-first design](https://github.com/mick353/LAIF/blob/f20eb2d42a88634f9717cdabdc29f3573e2cb4da/docs/reader-programme/PLAN.md). Its current PC route runs the existing local reader over every readable window for every requested component and replays verified receipts against the original. [Command and limits](../LOCAL_SETUP.md#read-an-entire-document-using-the-local-model)

The PC draft adds a document-level LLM reading and a second call challenging the proposal. Larger inputs use source-wide model selection and exact excerpts. The report preserves disagreements, unselected passages and incomplete calls. Engineering owns local implementation and verification in PR #182. Unfamiliar-source evaluation, semantic review and the hosted integration have separate evidence and release decisions.

## 4 December reading work

| Work | Owner | Status and next check |
|---|---|---|
| Trace document structure on the PC | Source reading | The local structure reader exposes exact line offsets, native Word outline levels, list introductions and reference candidates. The [local guide](../LOCAL_SETUP.md#trace-a-passage-to-its-heading-and-list-introduction) describes the command. Clause captions, automatic Word numbering and PDF visual hierarchy remain open. |
| Withheld-source reports | Reporting | [PR #165](https://github.com/mick353/LAIF/pull/165) merged after owner approval. The released Windows processor withheld 336 component readings on 14 gated sources and preserved all 240 readings on ten eligible sources in the 24-run replay. The hosted engine has its own revision. |
| Evidence reader programme | Claude and Codex, alternating | [Plan](../reader-programme/PLAN.md) and [progress](../reader-programme/PROGRESS.md), which carries phase status, next actions and the handoff log. |
| Component-specific evidence | Assessment research | [Issue #93](https://github.com/mick353/LAIF/issues/93#issuecomment-7405689250) records wrong judgments after unrelated records text opened the evidence gate. The [20-case study](../research/claim-transfer-20261204/README.md) tested actor, power and exception scope. Experimental rules missed all 13 decisive cases. The optional local reader recovered eleven and made two wrong firm calls. The remaining work is to catch those unsupported claims while preserving correct readings on fresh material. |

## 29 November follow-through

| Work | Owner | Status and dependency |
|---|---|---|
| PC scan recovery | Engineering | #171 merged, Windows interruption and exact archive recovery observed. |
| Word and PDF intake | Engineering | #172 merged, both ordinary batch originals processed and reopened. |
| Dossier holds and line review | Reporting | #174 merged, public source replays and full Windows gate passed. |
| Hosted PC reading and downloads | Workspace owner | v40 live, keyboard jump to unread source and narrow reflow checked. v39 report and case download bytes checked. Device, zoom and screen reader observations tracked in #110. |
| Optional evidence-first reading | Research | Draft #175 with sealed passages and two whole-source scans. Explanation and revision regressions remain open. |

[Release and acceptance details](2026-11-29-pc-source-and-workspace.md)

## Earlier workstreams

Updated 18 November 2026, Canberra. See [current checkpoint](CURRENT.md)
for exact revisions, deployments and acceptance evidence.

| Work | Owner | State | Evidence / next dependency |
|---|---|---|---|
| Local cancellation/recovery | Engineering owner | Released | PR #131; accurate saved-output/resume messages; 26 focused checks and 649-test full gate, two skips |
| NIST cited-prose fidelity | Source owner | Released, bounded evidence | PR #132; 16/16 raw and normalized PDF quotation matches; no provenance promotion |
| NIST historical citation erratum | Research owner | Approved and merged | PR #133; eight incorrect descriptions identified; original trace/report retained; substantive reassessment remains open |
| Explicit multi-document case map | Product owner | Local and private Site workflow released | PR #134 adds the shared Python checker. PR #136 clarifies input and output errors. The Site preview replay matched the local checker. Chrome canceled file transfers, so hosted case download verification stays open |
| Recover after competing saves | Site owner | Private v22 deployed and read back | Two live tabs saved different cases and both survived reload. Staged overlap and lost-acknowledgement checks passed. Hosted network-outage recovery remains unobserved |
| Original EU Act extraction | Source owner | Reproducible receipt merged | PR #137 compares all 144 original-edition PDF pages after whitespace removal and locates the Articles and Annexes. Attributed assessment and legal applicability review stay open |
| Keyboard and narrow reflow | Site owner | Bounded checks observed | Private v19 all nine sections/public v2 at 320 CSS px without body overflow; focus return checked; true zoom, screen reader and physical phone remain unobserved |
| Publisher byte acquisition | Source owner | External retrieval blocked | Ordinary Ombudsman PDF and DTAC DOCX GETs returned HTTP403 again on 18 November; no bytes/source-status promotion |
| Automatic relationship discovery | Engineering/research owners | Separate unimplemented scope | Declared case links do not infer contradictions, governing authority or control operation; requires designed and reviewed semantics |
| Extractor fallback | Delivery lead | Merged previously | PR #118; latest full gate passes |
| Redundant-file removal | Delivery lead | Released | PR #125; four exact aliases removed, all unique evidence retained; [manifest](2026-11-16-deduplication.json) |
| Strong/weak comparison | Research owner | Exploratory release complete | PR #126; 40 predictions, 29 matches and 11 failures; preferred comparator intake still HTTP403 |
| Engine modules | Engineering owner | Merged and live | PR #127; behavior comparison, full gate; Site v19 bundles all modules |
| Reader summaries | Reporting owner | Merged and live | PR #128; separate summaries and jargon gate, original reasoning preserved |
| Current-report navigation | Reporting owner | Released | Ten current links fixed; four historical defects retained with evidence hashes |
| Shorter documentation | Delivery lead | Released | Site and Python guides separate; CLAUDE below8KB, detailed reference linked; public guide routes added |
| Public read-only Site | Site owner | Live and read back | Public guide v2; main-workspace link and companion explanation; v1 anonymous HTTP200, v2 browser observation; no upload endpoint |
| Main workspace journey | Site owner | Live and read back | Private v19; selected older run preserved, correct source/findings/evidence steps, distinct run labels; focused tests/build and live navigation passed |
| Hosted engine/export acceptance | Delivery lead | Observed | Private v18 fresh synthetic run, downloads parsed, save/reload; [receipt](2026-11-16-hosted-acceptance.md) |
| User/device acceptance | Product owner | Open | Fresh owner document, recovery and physical phone/screen reader observations needed; issue #110 |
| Independent/source/legal evidence | Research/source owners | Open | Independent adjudication, real operational evidence and issue #93; not closed by software checks |

Historical generated assessments were distinct source/processing evidence, so
none was deleted merely for age. Local packaging archives are rebuildable;
retention decisions and kept release archives are recorded separately.
