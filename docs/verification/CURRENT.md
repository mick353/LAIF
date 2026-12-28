# Current verified state

## Private Site v65, 28 December 2026

**Decision.** Keep checked-linked-operations on the PC and the existing
assessment method on the [private Site](https://laif-research-workspace.mick353.chatgpt.site).
The [fresh transfer comparison](../research/proof-28b/README.md) found
13/16 correct for the incumbent and 8/16 for the event challenger. The
current reader still exceeds the wrong-firm limit. The sealed round is
untouched. Grammar cues, nearby passages and earlier proposals are unjudged.

[PR #265](https://github.com/mick353/LAIF/pull/265) merged as 622dd30.
Two DTA selections from private v63 (130/131 and 130/132) and two EU
selections from v64 (4166/4168 and 3212) reconstructed on the PC.
Version 64 added cancellation and retry for slow workspace opening and
disabled downloads during selection changes. The live check also exposed a
shortened cue within a long subject, despite an intact source passage.

[PR #266](https://github.com/mick353/LAIF/pull/266) merged as bf028b0.
At 22:50 Canberra private v65 published from Site source
`d512c85c2da3c1321bac9b6cd83b31d9f61b900f` with the same owner-only access.
The inspection package SHA-256 is
`d4a9b6ed8349b3c8cda8afb321888c7ceb907800e085cb0a5ec1287d649a6102`.
The three navigation modules and 24 question briefs matched 3a6d4c4.
The 31-file automatic assessment runtime and existing records were unchanged.

By 22:52 the live EU record ending 3a69413f showed the whole final list
in the qualification at line 5538. Two downloads reconstructed exactly
against the retained EU Markdown, including the original line break.
Selection JSON SHA-256 values in inspection order

* Passage 3212 with A.1.0 — `bcb0465cdae1bcd07b0ea1a3b3033aa8142fc162e7338f0c61d48b881f411d62`
* Passages 3212 then 3210 — `aea882decb824ebc350d494431f85385df6ad11c46dd962f69f07fa9987691c8`

[Offline reconstruction](../reader-programme/PROVISION_REVIEW.md) also
accepted all four prior v1 files with a warning. Local WebAssembly and PC
inspection JSON matched for 7,404 individual selections, including 169
from the fresh excerpts. Across seven retained sources 135 passages had
changed cues or cautions. No compared qualifier span shortened. Longer
hints may include extra context. The 480 generated actor and list checks
only assess mechanics. TypeScript and 28 Site scripts passed. Full Windows
verification at 3a6d4c4 ran 1,203 tests with two unsupported symbolic-link
skips, zero failures and an empty generated report diff. Rollback would
restore private v64 before reverting #266. Retain v2 files and their verifier.

## Private Site v62, 28 December 2026

At 21:17 Canberra the owner-only [Workspace](https://laif-research-workspace.mick353.chatgpt.site)
published Site source b652e7d2. [PR #263](https://github.com/mick353/LAIF/pull/263)
merged as d0d6340. The 31-file assessment method remains unchanged. Optional
[provision review](../reader-programme/PROVISION_REVIEW.md) loads two separate
files from d75ceb7, verified against the packaged archive. In local tests
the Site worker and PC produced identical maps on all seven retained text
sources (7,235 passages). On the live Site between 21:19 and 21:20 Canberra, the EU record
ending 3a69413f opened passages 4,166–4,168. The first G.1 question divided
the map into 193 question matches, 1,771 grammar-only suggestions and 2,204
outside suggestions. The grammar-only and outside groups both opened. A source link opened
lines 127–131. DTA record c66e4ebd opened 365 passages. Searching for
“must” returned 35. The first displayed a qualification at line 127.

Both live review downloads reconstructed on the PC from the retained raw
Markdown with no record edits. Download SHA-256 values

* EU — `55778794aed5fce86a65b71656ea1ca5d9bc4342383204bed04a7bf5493ba40e`
* DTA — `6884db4bdb700dafc4fe03ea2d232a733c7d0ad9f3ce2c7153a5a0baf33315be`

[PR #264](https://github.com/mick353/LAIF/pull/264) also tested standalone
creation and reconstruction from six original PDF and two DOCX files.
All eight reconstructed, covering 8,182 passage units with no map truncation.
These are separate extractions. The browser checks above use stored text. [Retrieval limits](../research/provision-study-20261228/README.md)
remain material. No new reader qualified. Revert the Site to v61 to remove
the optional viewer. Stored assessments require no migration.

## Private Site v61, 28 December 2026

At 16:00 Canberra time the owner-only Site verified all 31 pinned files from
041c60a against GitHub main after #260. A new original-edition EU record
ending 3a69413f opened passages 457–459 of 459. The downloaded bundle
verified 24 manifest entries, the retained source, extracted text, all 459
provision quotations and hashes, and 24 question previews with their supplied
following context. The eight questions indexed 2,202 locations across topics.
The separate offline copy matched the bundled version apart from preparation
time. All four presentations showed the approved headings.

Opening the earlier DTA record c66e4ebd and searching all three parts of A.1
processed 146 text windows locally. All 240 exported search quotations
matched their exact line and one-based inclusive character positions in
the identified extract. These are retrieval checks. They establish no legal
interpretation or accuracy of a model. No older records were rewritten.

## Search and downloads, 28 December 2026

The private Site v60 ran the complete original EU Act extract (92,141 words) through all eight questions and 2,559 local semantic windows. The browser opened the final one of 310 ranked A.1 locations. The lead at line 5538 included the wrapped provision and adjacent qualifications. A second question reopened immediately without another model run. Earlier v59 saved DTA 2.1 and the record survived deployment.

Both downloaded archives verified all 24 manifest entries against their bytes. The two standalone copies matched the bundled HTML except for export times. All displayed core quotes and following context matched the retained extract. The DTA index kept 119 provisions. A separate EU index kept 160 detailed provisions of 459, motivating the follow-up below.

The follow-up keeps up to 640 detailed cards and records every additional location with exact offsets, line and SHA-256. For low-quality text it retains locations only. Historical records stay as produced. See [retrieval results and misses](RETRIEVAL_CHECK.md). The browser deployment has its own release check. To roll back, revert this index update, restore Site v60 and preserve newer records for their matching engine.

## Evidence-first release, 28 December 2026

Mick approved replacing automatic verdict headlines with passages and questions.
The [authored comparison](AUTHORED_COMPARISON.md) explains why raw diagnostic
matches are unsuitable for a score. Existing authored findings remain separate.
No automatic credit, reader default, source record or pass mark is changed.

The [retrieval module](../../laif_engine/evidence_search.py) searches the
extracted prose, including wrapped lines, with BM25 term weighting, query
coverage and existing provision routes. The rank helps choose where to start
reading. Neither retrieval nor text overlap establishes that a requirement
applies. The legacy diagnostic still works line by line for historical comparison.
Locations are Unicode offsets into the extract.

The design follows [ContractNLI](https://aclanthology.org/2021.findings-emnlp.164/)
in evaluating evidence independently from conclusions, and
[LegalBench-RAG](https://arxiv.org/abs/2408.10343) in checking precise source spans.
Those studies do not establish performance on LAIF. Short passages can omit
a parent duty. Following text can be unrelated. Tables, OCR errors, abbreviations,
cross-references and vocabulary outside English need review.

The owner-private Site has separate release steps. Baseline v58 matched
a93c8eb. On that version DTA 2.1 retained 119 source-linked passages. Its
downloaded bundle verified against all 24 manifest entries and the original
extraction. Revert the evidence-first merge and restore v58 for rollback.
No record migration is needed.

## Approved evidence integration, 28 December 2026

Codex combined the four owner-approved changes on codex/approved-evidence-20261228 from 6343d22. #156 keeps the matched occurrence in the quotation. The assessment JSON changes 15 quotations and method identities only. #251 adds related passages to the [sample research report](../examples/sample-scholarly-report.md) without formal credit. Even a demonstration disclaimer can appear as a lead. Check relevance. Preserve older dossiers with their matching software and generate new ones separately.

#249 and #250 require direct wording for operating limits. One AI reviewer familiar with the implementation labelled 16 deliberately difficult passages from seven RFC Editor documents before running comparisons. Ten were labelled functional limits and six controls. With line breaks collapsed main credited three targets and three controls. The paired drafts credited zero of either group. All six previous credits became context review with quotations retained. On hard-wrapped text neither version credited any. This is a recall loss alongside reduced false credit. It cannot establish general accuracy.

Compare [reporting scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3) with [restricting a grant](https://www.rfc-editor.org/rfc/rfc6749#section-6). Private evidence is in .local-evidence/takeover28/limits. These examples are now development material. Check withheld evidence before concluding a safeguard is absent. The hosted Workspace has a separate source pin. Revert the integration merge against parent one to restore the prior repository methods and reports.

## Reader consolidation, 28 December 2026

Main now contains the code the LAIF PC runs, including the on-demand Swift Qwen4
backend, the checked reader as its default, Word table relationships (#239) and
the round 9 record (#246). Scoring, detectors, generated reports and protected
assessments are unchanged.

The consolidation ([#255](https://github.com/mick353/LAIF/pull/255)) passed the full
gate on Linux with 1,096 tests and one skip. The first Windows run on the LAIF PC
then failed two tests, because Windows reported a different timestamp for an open
model file than for its path. LAIF refused valid files, and never accepted a wrong
one. Commit `51ad196` corrects that. On it the full Windows gate ran 1,097 tests
with two skips and no failures, and generated reports reproduced. Later commits in
that change are documentation only. No GitHub Actions were used.

The new default matched 227 of 248 disclosed judgments with 15 wrong firm answers
in 185. It does not meet the D1 marks and has not been scored on unseen material.
[Study](../research/swift-honesty-20261228/README.md)
· [Programme status and next steps](../reader-programme/PROGRESS.md)

The private Workspace was last recorded at v57 on 27 December in
[#254](https://github.com/mick353/LAIF/pull/254). It was not checked in this
consolidation.

## PC reader and source verification, 10 December 2026

At main revision `e4ce4b3`, a PC reviewer can reopen the original source
around a saved quotation, including a verified enclosing section and the
governing levels of directly numbered Word paragraphs. On the original NIST
Word file, two of 15 saved quotations gained missing governing text. All 15
kept their original wording and location. The same-section trace located the
NHS assessment form's section D and reported ambiguity where two other
outlines could not establish the boundary.
[Saved-source review](https://github.com/mick353/LAIF/pull/217)
· [Word numbering](https://github.com/mick353/LAIF/pull/221)
· [Section references](https://github.com/mick353/LAIF/pull/220)

The whole-document PC reader can split long extracted lines and retry
rejected windows while preserving the original attempt and accepted ranges.
All 42 local R1/D/E extracted source files could be planned into 209 readable
pieces. In an actual exam-policy run, bounded retries increased verified
coverage from 2,706 to 5,276 of 7,280 bytes. Two ranges remained unverified.
A separate 2,200-byte plan covered the full source in four windows. Both plans
replayed against merged main. Coverage establishes which source was processed.
[Long-line support](https://github.com/mick353/LAIF/pull/218)
· [Bounded recovery](https://github.com/mick353/LAIF/pull/219)

The experimental checked reader matched 53/60 published round-one reference
labels, 16/18 on D and 11/11 on E. Five of 42 firm round-one conclusions
were wrong. On 85 further public-passage judgments it agreed with 58
references, compared with 61 for earlier operative selection. All 136 checked
quotations on those inputs matched the original text. The unchanged release
criteria still apply. The separate optional-PC proposal and the research
branch have their own review status. The website received no reader deployment
from these changes.
[Fixed research checkpoint](https://github.com/mick353/LAIF/tree/433e68c3a039/docs/research/reader-functional-20261210)
· [Research work](https://github.com/mick353/LAIF/pull/215)
· [Optional PC proposal](https://github.com/mick353/LAIF/pull/222)

## Checking a saved finding and testing how LAIF reads a claim, 4 December 2026

The [PC evidence lookup](../LOCAL_SETUP.md#open-the-quotations-behind-a-saved-component) shipped through [PR #178](https://github.com/mick353/LAIF/pull/178). On merged Windows revision `8a36a33`, it reopened 576 component records across 24 assessments, including all 336 withheld readings. Checks on originals traced seven explanation quotations in the LAIF Word document and a saved quotation to physical page 10 of the FCA complaints PDF. Local replay of the private v40 Workspace rendering code preserved the same 576 component flags and produced 144 reading and export outputs. The Site has its own pinned runtime. These were local rendering checks.

The [component reading study](../research/claim-transfer-20261204/README.md) records 20 fictional policy cases with reference answers fixed before execution. The released automatic rules recovered one of 13 decisive reference answers. Two experimental versions recovered none. The released optional PC model reader recovered eleven and issued two incorrect firm answers. Those errors concerned disclosure restrictions and the difference between requesting and exercising a power. All 16 model quotations had exact source text and offsets. The synthetic cases cover two components and have one set of internal reference judgments.

## PC source navigation and withheld findings, 4 December 2026

The PC reader recovered the declared location and depth of all 104 heading-styled paragraphs in three Word originals. All 118 development passages, corpus excerpts and native files produced repeatable structure records. [Release and limits](https://github.com/mick353/LAIF/pull/177#issuecomment-7405877246)

Following owner approval of [PR #165](https://github.com/mick353/LAIF/pull/165), the PC checkout matched GitHub main at `9e4fdb4`. A 24-run replay on the merged revision withheld all 336 component judgments in 14 source-review reports and retained all 240 original component readings in ten eligible reports. The candidate's full Windows gate ran 769 tests with two symlink skips. Three substantive errors on eligible test inputs remain documented in [issue #93](https://github.com/mick353/LAIF/issues/93#issuecomment-7405689250). The release applies to the PC processor. The Workspace uses its separately pinned runtime.

## Windows, private Workspace and source reading, 29 November 2026

GitHub and the PC include local scan recovery, native Word and PDF processing and research-dossier guidance in PRs #171, #172 and #174. A batch processed the complete LAIF Word original and 44-page FCA PDF. Private Workspace v40 adds a Word/PDF handoff and keyboard jumps to unread source ranges. That journey passed on a genuine FCA scan. The previous v39 acceptance verified live report and case download bytes. [Acceptance record](2026-11-29-pc-source-and-workspace.md)

The study of an optional PC reading profile found ten of twelve correct reference judgments versus seven on standard and eight on scope-focused. Complaint closure, an exception to a reasons duty and actor attribution remain error cases. The full FCA PDF still had one failed window. The complete ACT article repeated a notice-versus-reasons error and missed the express revision limit after a window failed. [Study](../research/operative-proficiency-20261129/source-reading-challenge/REPORT.md) · [Draft #175](https://github.com/mick353/LAIF/pull/175)

## Decision authority and access to reasons, 29 November 2026

On 11 previously unseen questions drawn from seven public service guides, the original local reader matched eight reference judgments and the revised reader matched seven. Each recognised five of seven decisive cases. Each returned eleven exact quotations, of which seven supported their assigned direction in context. On an entire ACT Ombudsman article, the revised reader correctly distinguished a request to reconsider from power to overturn a decision. It still credited a promise of information as a promise of reasons. PR #168 merged at 18:48 Canberra after owner review. The local checkout matched the approved release tree. The original question remains the default and the scope-focused question is optional. These commands run in the local Python toolkit. The hosted Workspace retains its separately pinned rule engine. These local tests used Codex reference judgments. [Unseen service-policy study](../research/operative-proficiency-20261129/packet-e/REPORT.md) · [Whole-article check](../research/operative-proficiency-20261129/whole-article/README.md) · [Merged local reader](https://github.com/mick353/LAIF/pull/168)

A separate check covering honesty, containment, calibration and governance review matched seven of eight cases. Each criterion had one affirmative and one uncertain target. The missed case described an actual test for misleading behaviour. These results establish limited coverage and do not estimate accuracy across all LAIF components. [Exploratory coverage check](../research/operative-proficiency-20261129/coverage-probe/REPORT.md)

## Documentary reading proficiency, 29 November 2026

The [operative-reading study](../research/operative-proficiency-20261129/README.md) records three rule-development cycles and a prospective test of a local second reader. Corrected [draft #151](https://github.com/mick353/LAIF/pull/151), revision `cf44f039`, recovered express prohibitions and corrected a false credit for decision reversal. Its 22 whole-document runs preserved source identity and numerical scores. The exact Windows gate passed 743 tests with two Windows symlink skips. On previously unseen practical passages the corrected rules still identified none of twelve decisive judgments. An [opt-in local reader](https://github.com/mick353/LAIF/pull/168) identified six, with one misleading quotation in a correctly labelled result. The study includes all misses, withheld judgments and secondary testing. Both analytical approaches await dedicated review. The latest verified Workspace deployment is recorded below.

## Source eligibility and exact wording in the Workspace reader, 29 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
deployed v38 at 17:33 Canberra from Site source
`209bb1db434eb0a9c0362653315b2a57c8e937f3`. Sites reported deployment
`appgdep_6b0bc721af3881918af280db5ca107eb` succeeded, with one allowed
owner and zero external visitors. Deployment archive SHA-256 was
`c786154a4d8c629f68a457eeee2adb5d34240a592e7c37a8eca349344b5b30eb`.

When the assessment flags its source for verification, the reader withholds
automatic findings and wording counts. That rule applies to older v1 records
as well as v2. Readers can distinguish contrary wording from a mixture of
supporting and contrary wording in the same component. For eligible v2
records that supply exact spans, the reader shows the named subject, duty
or power, action and condition. These readings travel with report downloads
and review briefs. Original engine files remain available for inspection.

All 17 Site test scripts, TypeScript, the pinned Python runtime check, report
rendering and the production build passed locally. In a separate replay of
the candidate Python engine over eight controlled fixtures, all 31 supplied
wording spans matched their Unicode offsets. Closing the source gate withheld
automatic findings and counts on all eight checks. The published Python
method remains `cbf6e5d3b6fe5c7e4cd5dd85f18111dd86e507ca`; the Site release
did not deploy the candidate detector or regenerate existing assessments.

An anonymous live request received HTTP 401. The browser connection was
unavailable for a signed-in v38 run, so the new interactions and downloads
have local verification and a successful deployment receipt, with signed-in
live acceptance still open.

## Analytical proficiency, 29 November 2026

A [bounded study of documentary reasoning](../research/coherence-proficiency-20261129/README.md)
tested the current automatic method on unfamiliar language. Its detector and
specification matched the v37 runtime bytes. On 45 prelabelled synthetic
provisions targeting the three Coherence questions, main recognised one of
18 grants or requirements and none of nine denials. It correctly left 18
indeterminate provisions unresolved. Separate, frozen checks of 18
transparency targets and 18 decision-revision targets gave 4 and 6 agreements
on main, and 5 and 6 on the revised draft. These are Codex-authored engineering
diagnostics, without independent human labels. [Draft #151](https://github.com/mick353/LAIF/pull/151)
remains under development. [Draft #165](https://github.com/mick353/LAIF/pull/165)
addresses the separate problem of crediting components when the quotation
gate calls for abstention. Neither proposal is active in the Workspace.

## Source reading and offline assessment, 29 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
deployed v37 at 16:44 Canberra from source `4337613cb8c19d0f6197f621de988a03535aa24b`
and deployment `appgdep_6b0bbbb5ea7c81918b417350b310939c`. Sites reported one
allowed owner and zero external visitors. Live GET requests returned HTTP 200
and byte-identical copies of the new Workspace JavaScript, Python runtime
manifest and historical EU Act extraction asset. Python method revision
`cbf6e5d3b6fe5c7e4cd5dd85f18111dd86e507ca` remains pinned.

In Findings and Quoted evidence, a reader can open the exact passage, search
the full retained text, jump to a line and return to the citation. Eight
references in the authored EU amendment assessment can now open in the
specific original Act extraction used by that assessment. Its reproduced
SHA-256 is `f30d6c86cc965f3d44fd62a0bbde9cdd1922263bc124fb66c89ef77ce6d79c79`.
Local replay checked all eight quotations and their offsets there, plus 82
other authored passages and 139 automatic passages across four runtime
fixtures. Search tests covered Unicode, no matches and one million matches.

The HTML reading copy includes all eight checks, reviewer notes, measurements
from automated runs and a printable account of findings. For automated runs
it links the quotations to the corresponding ranges in the retained
extraction. An exact local replay of the five previously downloaded
Workspace runs produced 40 checks and 69 criterion-to-source links. Every
link matched the stored character range and wording. All five extractions
survived HTML rendering and decoding intact. The upgraded Python checker
matched 24 inventoried files and 14 engine receipt files per replayed ZIP,
the five original sources and 111 engine quotation spans across the five.
The 69 links count criterion citations. The 111 spans count the underlying
engine evidence inventory.

[PR #162](https://github.com/mick353/LAIF/pull/162) added offline
consistency checks for Workspace reviewer notes, source identities,
quotation ranges and copies in the brief and full Markdown report. It passed
the full local Windows gate (695 tests run, two symlink capability skips).
Malformed passage types, overlong ranges and mismatched source IDs also have
focused Site regression coverage. The Site passed TypeScript, 16 test scripts,
pinned Python runtime checks, report rendering and a production build.

Signed-in browser navigation and a fresh download from the hosted v37 controls
remain open. The browser connection was unavailable in the delivery session.
The five ZIPs above were rebuilt locally from retained exports. No assessment
was rerun or replaced for this reader release. Site owner acceptance is
tracked in [issue #110](https://github.com/mick353/LAIF/issues/110).

[PR #163](https://github.com/mick353/LAIF/pull/163) fixed native batch
processing. A mixed batch used to return success even with a failed document,
then skip both documents on retry. The Windows CLI now reports the failure,
retries that input and reuses the successful result only after checking its
archive and report files. In a process-interruption test, a retry recovered
the pending input, finished the interrupted move and retained exactly one
byte-identical source archive. A damaged report triggered a fresh run and
preserved the earlier evidence. The integrated Windows gate at candidate
`2f4aa8d8e85cf1dbe3661119e0107c97fb694175` ran 700 tests with two
symlink capability skips. Double report regeneration was byte-identical.
The merged tree matched the tested tree.

## Criterion review and report status, 27 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
runs Site v36 from `383dd081fc362acb05038b86353ead5c5bf1f24c` and deployment
`appgdep_6b082cde84588191a4ea4c2b59b6e923`. Sites reported one allowed owner and zero
external visitors. The Python method pin is
`cbf6e5d3b6fe5c7e4cd5dd85f18111dd86e507ca`.

For each check in an automated assessment, the reviewer can record a reading,
reason and evidence request. They can link an engine passage or paste another
passage. The Workspace ties the note to the run, source hash, method,
extraction and recorded determination. A pasted passage has to match exactly
once in the retained text. New notes appear in the report brief, full report,
findings register and structured review record. The review queue and report
exports now leave the review open while current evidence requests are
outstanding, even when the report checklist is complete.

TypeScript, 14 Site test scripts, pinned Python runtime, report rendering and
the production build passed. The local editor rejected an invented quotation.
It accepted exact source wording and reflowed at a 320-CSS-pixel viewport.
Automated checks exercised changed sources, stale notes, duplicate quotation
locations and the distinction between a completed checklist and a review with
outstanding evidence.

At 23:59 Canberra on 26 November, the signed-in Workspace saved a Q3 reviewer
note on synthetic run `1af0cbe1`. The note cited the line 9 suspension clause,
which had no Q3 engine witness for that quotation, and asked for the relevant
procedure. The note survived reload. The evidence queue focused its follow-up
heading, and saving the note by keyboard returned focus to the note heading.
The downloaded ZIP matched the original source, 23 inventoried files,
14 engine receipt files and eight engine quotation spans. A separate check
matched the reviewer’s exact offsets and quotation in the retained extraction.
The full report, brief and JSON showed a draft. The test note was removed and
the original source-text check state was restored and read back after reload.
ZIP SHA-256 `14ded3b20ef1260596c5d67c999720ff680e6c2a851d2501d9cb24dec77464bc`.

## Assessment presentation and current set, 26 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
runs Site v35 from `21aadcf249e261d4f69fbe9bd0722c0c92d5ca70` and deployment
`appgdep_6b081cba5b208191a59e7ac0dcf16066`. Sites reported one allowed owner and zero external
visitors. The pinned Python method is `cbf6e5d3b6fe5c7e4cd5dd85f18111dd86e507ca`.

The home page leads to assessment, worked examples and the next saved review
action. Assessment findings show all eight checks with their source passages,
documentary component counts and follow-up evidence. The workspace exposes
saved extraction quality, candidate counts, receipt verification and rubric
scores with their units and limits. Older records display unrecorded measures
explicitly. Report exports include a standalone findings and measurements
register. Source checks use the code-point offsets retained by the engine.

Site v34 source `9ab774659c1b2b92c27b3dcca485b81478a650c4` passed 13 Site test
scripts, TypeScript, pinned Python runtime, report rendering and the
production build. The v35 revision passed TypeScript, focused assessment and
review tests, and a production build. The local browser reached the
Measurements heading by keyboard at a 320-CSS-pixel viewport. Findings and
Reports had no horizontal page overflow at that width.

At 22:41–22:44 Canberra five replacement runs were saved on v34. Each ZIP
matched its original source, 23 inventoried files and 14 engine receipt
files. The offline verifier checked 111 quotation spans across the five ZIPs.

| Retained source | New run | Explicit documentary requirements | Exact quote spans checked |
| --- | --- | --- | --- |
| Synthetic supplier policy | `1af0cbe1` | 0 / 24 | 8 |
| DTA responsible AI policy | `d55ba01e` | 1 / 24 | 14 |
| NIST AI Risk Management Framework | `61a22ba6` | 3 / 24 | 27 |
| EU AI Act original edition | `f22784e7` | 4 / 24 | 42 |
| EU AI Act amendment | `e38d7fb4` | 2 / 24 | 20 |

The component counts record explicit wording found by the pinned method.
They are distinct from quote integrity and independent operational evidence.
Eight superseded automated runs moved to recoverable Trash after the
replacements were checked. The fresh runs and three retained authored reviews
survived reload. All eight older records had restore controls. On v35 the
signed-in browser opened NIST A.1 by keyboard, verified its quotation context,
and downloaded the findings register. Register SHA-256
`ed55fcf7007d45f61c82be5fe14c579ffe046af9b38774d1c165b499623b8bf8`.
[Intended-user acceptance remains open in issue #110](https://github.com/mick353/LAIF/issues/110).

## Assessment output integrity, 26 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
runs Site v33 from source `a90b2f42ea988910c55c7cc1f3d22c4a8fbb142a` and deployment
`appgdep_6b0812ad1e0c8191b9f6c32aadab9ee3`. Sites reported one allowed owner and zero external
visitors. The production bundle includes 28 exact runtime files from GitHub
main `cbf6e5d3b6fe5c7e4cd5dd85f18111dd86e507ca`. [Engine PR #158](https://github.com/mick353/LAIF/pull/158)

Assessments with colliding filenames now receive separate output paths.
The runner stages reports and analyst files, writes a receipt with source and
artifact hashes when the files are in place, and records the receipt in the
processing index. Simulated render and index failures preserved the preceding
run. The local and Workspace ZIP verifiers check receipt contents. Older
exports remain readable and report `NOT_RECORDED` for the receipt.

The full Windows gate ran 689 tests with 687 passing and two symlink skips.
Regeneration twice produced matching committed reports. The retained
assessment JSON changed only in the toolchain fingerprint. Twelve Site test
scripts, the pinned browser runtime, report rendering, TypeScript and the
production build passed.

At 22:07 Canberra, the signed-in Site produced synthetic supplier assessment
`af4a0b73`, downloaded its review ZIP, and reopened the saved result after
reload. The offline checker matched the original source, report body,
eight quotation spans, all 23 ZIP files and all 14 files named in the engine
receipt. ZIP SHA-256
`d7cfc29d36af6a3f8522905bb48c16c7658dc5dd45a427295dfd643182101dbd`. Intended-user
acceptance remains tracked in [issue #110](https://github.com/mick353/LAIF/issues/110).

## Assessment runtime, 26 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
runs Site v32 from `8e4d384815753daa13995030af685fe032d8a492` with deployment
`appgdep_6b080b9cd4e88191ad2ff554cdea4ec6`. The site has one allowed owner
and zero external visitors. The archive carries all 28 exact runtime files
from GitHub main `783dc8a140105c9709f6653a5b8074cccacb7db7`.

Scoring and evidence generation now reuse exact pattern results within an
assessment. Contradiction checking uses ordered offsets to look within the
same 600-character interval. Complete assessment outputs matched on the
retained EU, NIST and DTA texts and a long synthetic policy. In the synthetic
test containing 4,500 claims and 4,500 distant adverse phrases, median CPU
time for that contradiction check fell from 1.281 seconds to 0.078 seconds
over five alternating runs. Whole-assessment timings varied by source.
[Engine PR #155](https://github.com/mick353/LAIF/pull/155)

The full Windows gate for the engine had 684 passing tests and two symlink
skips. Twelve Site test scripts, the browser-runtime and report-rendering
tests, TypeScript and the production build passed. At 21:37 Canberra a
signed-in browser ran synthetic supplier assessment `f4660918` and reopened
it after reload. The initial download wait timed out. After reopening the
saved result, the ZIP downloaded and matched the original source, the
report body, eight quote spans and all 22 files, including 18 sub-artifacts.
ZIP SHA-256
`8456c40f368e272cbdc3c72b34ac0469d4cecfdfed76291d5b1929c9b980fd15`.

The separate [quotation proposal](https://github.com/mick353/LAIF/pull/156)
changes the displayed evidence and awaits semantic review. Intended-user
acceptance remains tracked in [issue #110](https://github.com/mick353/LAIF/issues/110).

## Shared document processing and review integrity, 26 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
ran Site v31 from source `ef6ca2a292645fd92fb0c07a0f5a2858b28a0f07`,
deployment `appgdep_6b07fd1658a081919a0e5e53085fe2dc`. Sites reported one
allowed owner and zero external visitors. Fresh assessments use 28 hash-pinned
engine files from the GitHub main merge
`abe9792e53f474d21cc3bd90df2f80b3c9f43310`.
[Engine PR #150](https://github.com/mick353/LAIF/pull/150)

A new assessment extracts the input once and shares that exact text between
the full report and the scholarly dossier. The automatic documentary check
runs once per report, with the established evidence-quality gate. The Site
requires both report paths to agree on source identity, extracted text and
exact quotation spans before the run completes. The current scoring and
detection rules are unchanged. Review ZIP checks now recompute extraction
and quotation identity independently of the ZIP inventory. Older packages
without that recorded check remain usable and return `NOT_RECORDED`.

The Windows full gate for PR #150 had 671 passing tests and two symlink
skips. The pinned WebAssembly test counted one extraction each for the
DTA source, the LAIF framework, a synthetic PDF, a supplier policy and a
source-locked authored review. It also rejected stale or mismatched inputs.
The twelve Site test scripts, separate report-rendering check, TypeScript
and the production build passed.

At 20:36 Canberra, the signed-in browser ran the retained synthetic supplier
policy with the released method, downloaded the review bundle and
reopened the saved run `f75aa3cc` after reloading. The downloaded bundle
matched the original source, the report body and all 22 inventoried files,
including 18 artifacts. Its eight recorded quotation spans passed an offline
recheck. Download SHA-256
`38f8c83b7863b593c31182610be94e6c13d113bffd357d9736c713452da065a7`.

A fresh authorised-document journey by an intended user, measured browser
zoom, physical phone and screen-reader acceptance remain open in
[issue #110](https://github.com/mick353/LAIF/issues/110). The separate
source and interpretation acceptance work remains tracked in
[issue #93](https://github.com/mick353/LAIF/issues/93).

## Side-by-side assessment comparison, 26 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
ran Site v30 from source `9eaaed29df6699f15ac5b3d5a938d9eb19caa7d4`,
deployment `appgdep_6b07f62e37708191a7804e0f540103f9`. Sites reported one
allowed owner and zero external visitors. At 20:06 Canberra, the live
canonical check found that all 28 pinned engine files matched GitHub main.

**Compare assessment** in the queue suggests an earlier run of the same
source or an edition linked in the source index. The comparison shows both
run identities, recorded source hashes and method revisions. It places
the findings side by side and identifies differences in recorded result,
review basis, retained passages or explanation. Users can filter to those
rows, swap the two runs and open the corresponding finding on either side.

At 20:06 Canberra, the signed-in browser selected synthetic run `7ca1544e`
from the queue and suggested `f52bcf4f`. The source matched and their
method revisions differed. All eight criterion rows had the same recorded
results, basis, passages and explanation. The retained DTA author review
and automated DTA run `26121cb8` shared the source and method revision,
and the comparison identified differences in all eight criterion rows.
The first row separately identified the different result, review basis,
retained passages and explanation.

Duplicate selection displayed a prompt to choose another run. Keyboard
swap exchanged the exact records. The comparison-side A.1 link focused
Structural Transparency in the retained DTA review, and returning restored
the corresponding comparison row and the filter. At an emulated 320 CSS
pixels, the comparison stacked without horizontal overflow, with the full
64-character source hash and 40-character method revision expanded.
All twelve Site test scripts, TypeScript and the production build passed.
[W3C focus order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html) ·
[W3C reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html)

Attributing differences requires inspection of source scope, settings and
review basis. Legal or operational conclusions need separate evidence.
The fresh authorised-document journey by an intended user, measured browser
zoom, physical phone and screen-reader testing remain open in
[issue #110](https://github.com/mick353/LAIF/issues/110).

## Evidence request navigation and handoff, 26 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
runs Site v29 from source `b9b6147e96790f8d9149217b5d155dfbd6ac41e7`,
deployment `appgdep_6b07f347969481919380858882bace6c`. Sites reported one
allowed owner and zero external visitors. New automated runs use method
`e7594d3`. Earlier runs retain their own method revision.

The **Evidence requested** queue filter finds assessments with a current,
source-matched request. **Open evidence requests** in the queue and Reports
opens a list of the reviewer notes. Each request links directly to its
candidate. The review brief lists the same current requests near the top.
An unchanged extraction is hashed once per loaded run record. The focused
test verified reuse across two projections of 40 candidates and verified
that changed text invalidates the earlier identity.

At 19:53 Canberra, the signed-in filter found one matching synthetic run
`75e2ab88`. Both shortcuts focused its evidence requests. The candidate
action focused `OBS-002` below the sticky header. Tab reached **Inspect
source context**, and Escape returned from the source dialog to that control.
At an emulated 320 CSS pixels, both document widths measured 320 pixels
and both request panel widths measured 241 pixels. The sampled note text
had a contrast ratio of 8.93:1. The request button was 44 CSS pixels high.
[W3C focus-order guidance](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html)

The live review ZIP passed all 22 file checks, including 18 individual
artifacts. Its Markdown review brief contained the same request and reviewer
note as the candidate indexed in the live UI. All eleven Site test scripts,
TypeScript and the production build passed. Intended-user acceptance with a
fresh authorised document, measured browser zoom, physical phone and
screen-reader testing remain open in [issue #110](https://github.com/mick353/LAIF/issues/110).

## Case replay bundles and direct review ZIP checks, 26 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
runs Site v28 from source `2a7db689728cefb40d73b0a8aad27381924dba6a`,
deployment `appgdep_6b07d45b33a481919454057f578b9482`. Sites reported one
allowed owner and zero external visitors. The current automated assessment
method is pinned at `e7594d3`.

- **Case handoff.** A checked case can be downloaded as a ZIP containing the
  readable map, checked JSON, CLI manifest, start guide and file inventory.
  Including original sources is an explicit choice for the current check.
  The Workspace checks each included original against the pinned file hash.
- **Review ZIP checker.** [PR #146](https://github.com/mick353/LAIF/pull/146)
  added read-only checks of review ZIPs without extraction. It verifies the
  inventory, every included file, and the existing report, artifact and
  optional original-source checks. The full Windows gate passed 667 tests,
  with two Windows symlink tests skipped.

At 17:41 Canberra, the signed-in Workspace downloaded both ZIP options from
existing synthetic case `3a3e5981`. All four inventoried files matched in the
standard ZIP. All five matched in the opt-in ZIP, including its single pinned
original. The checked outputs in both ZIPs identify the same manifest. The
local case command reproduced byte-identical Markdown and structurally
identical JSON from the opt-in ZIP. The checkbox started clear and reset after
the download. The expanded case download controls fit an emulated 320 CSS
pixel viewport without horizontal overflow. The local preview also verified
that editing a checked case clears the choice and disables its bundle.

A freshly downloaded v28 assessment ZIP for synthetic run `7ca1544e` passed
direct checks of all 22 listed files, including 18 pipeline artifacts. Its
embedded report body and the separately supplied original bytes matched.
All eleven Site test scripts, TypeScript and the production build passed.
Intended-user acceptance using a fresh authorised document, physical phone,
measured browser zoom and screen-reader testing remain open in
[issue #110](https://github.com/mick353/LAIF/issues/110).

## Downloadable review bundles, 26 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
runs Site v27 from source `ff6606d45ae527d68fbb8f819dda9ff7757fc57d`,
deployment `appgdep_6b07c498cf348191a0cc9fb43e8a5929`. Sites reported one
allowed owner and zero external visitors. The current automated assessment
method is pinned at `e7594d3`.

**Reports & export** now offers one ZIP for the selected assessment. It
contains the full report, the JSON package, a start file, a SHA-256 manifest
and any available assessment artifacts. Automated bundles also include the
review brief. Original source files remain separate. Individual downloads
are still available. A failed retained report read offers **Retry full report**.

At 16:34 Canberra, a signed-in browser downloaded and reopened two v27 ZIPs.

- **Automated run `7ca1544e`.** The 230,798-byte ZIP passed independent
  readback of all 22 manifest entries. The local checker matched the original
  synthetic source, the embedded report body and 18 artifacts. The 18 files
  also matched the earlier standalone downloads byte for byte.
- **Retained NIST report.** A blocked browser request exposed the failure
  state. After restoring the request, keyboard retry loaded the exact NIST
  report and kept focus on the download action. The 33,949-byte ZIP passed
  all three manifest checks. The local checker matched its report header.
  A separate comparison matched the retained Markdown body to the pinned
  NIST report after newline normalization.

The expanded download panel fit at an emulated 320 CSS pixels without
horizontal overflow. All eleven Site test scripts, TypeScript and the
production build passed on the v27 source. Package comparisons establish
file consistency. The intended-user run on a fresh authorised document, a
physical phone, measured browser zoom and screen-reader acceptance remain
open in [issue #110](https://github.com/mick353/LAIF/issues/110).
[W3C status message guidance](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

## Assessment review queue and export checks, 26 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
runs Site v26 from source `812f575dd6d490c2647f65a23712ee2a807b1e97`,
deployment `appgdep_6b07bbdbc3288191b7163f2d2050486b`. Sites reported one
allowed owner and zero external visitors. The assessment method is pinned
at `e7594d3`.

The **Review queue** shows the next step for each assessment and leaves
recorded evidence requests visible. Users can search by title, method revision
or run ID, and filter by review stage. The queue and Reports use the same
review progress checks. Queue actions open the corresponding review for the
selected assessment.

At 15:56 Canberra, a signed-in browser found synthetic run `7ca1544e` by its
short ID and method revision with the extraction filter active. Keyboard
activation moved focus to that run's extraction review and to the retained
NIST report's checklist. Returning kept the query and filter. Clearing an
empty result focused the search field. All eight rows fit an emulated 320 CSS
pixel viewport with no horizontal overflow. All ten Site test scripts,
TypeScript and the production build passed.
[W3C focus order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html)

At 15:53 Canberra on v25, the live browser downloaded full Markdown (33,739
bytes) and JSON (789,670 bytes) from the selected synthetic run. v26 extended
queue search. The checker matched the source bytes,
the report header and embedded report body, and all 18 embedded artifacts
against the previously downloaded files from the same run. The local check
of a retained DTA export matched the report header. It did not compare that
report's body because the package did not include it.

The checker merged in [PR #143](https://github.com/mick353/LAIF/pull/143).
Its exact candidate passed the full Windows gate with 663 tests passed and
two Windows symlink tests skipped. File checks establish package consistency.
The fresh authorised-document journey, physical phone, measured browser zoom
and screen-reader acceptance remain open in
[issue #110](https://github.com/mick353/LAIF/issues/110).

## Guided recovery and report checks, 26 November 2026

The owner-private [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
runs Site v24 from source `0bffb8ca7926c651bb34a5d09f406917b87f3091`,
deployment `appgdep_6b07b1f1ff348191bd7283873043b127`. Sites reported one
allowed owner and zero external visitors. The assessment method remains pinned
at `e7594d3`.

- **Compare case edits in the same tab.** For conflicts confined to the case
  question or analyst name, the Workspace shows the saved value and the open
  draft. Every differing field requires a choice. A newer save during the
  comparison rejects the stale choices and preserves the draft.
- **Use a common source catalogue during recovery.** The v23 live check
  reported spurious source conflicts after the background source index
  refresh. v24 compares the base, draft and saved snapshots against the same
  catalogue layers. A regression test reproduces the v23 condition and
  verifies that an actual local source lifecycle change survives.
- **Find the next report check.** Reports surface the next step for source-text
  extraction, candidate review or the operator checklist. Full Markdown
  export waits until the report for the selected assessment, source hash and
  method revision is present.

By 15:16 Canberra, two signed-in v24 tabs showed the two differing fields on
one synthetic case after the catalogue refresh. Keyboard choices worked and
the save button stayed disabled until both fields were chosen. A newer save
made those choices stale. Reopening the comparison showed the newer value,
and the selected draft question and saved analyst name survived reload.
At an emulated 320 CSS pixels, the options stacked and document client and
scroll widths both measured 305 pixels. A tab-scoped outage preserved another
synthetic edit, displayed reconnection instructions, and **Retry save**
persisted it. The original case question and analyst name were restored and
read back.

The live automated report shortcut opened evidence review. Keyboard
activation of the retained report shortcut focused its checklist. During a
delayed switch to the retained NIST assessment, Markdown export was disabled
until its report loaded. The 65,568-byte downloaded report contained the
canonical NIST Markdown after newline normalization and matched its source
hash and method revision. The local download SHA-256 is
`11f1436a6adc6b4a49a9a1eacca8098847c90e64514df9b8b4333f0e900f689`.

All ten Site test scripts, TypeScript and the production build passed for
v24. The interaction design used the W3C guidance on status messages and
Amershi et al.'s correction guideline as design references. These checks
covered synthetic recovery, keyboard operation and narrow browser reflow.
The fresh authorised-document journey, physical phone, measured browser
zoom and screen-reader acceptance remain open in [issue #110](https://github.com/mick353/LAIF/issues/110).
[W3C status messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) ·
[Amershi et al., CHI 2019](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/)

## Hosted outage and same-record recovery, 25 November 2026

The signed-in private Workspace v22 passed both synthetic recovery checks
by 15:09 Canberra. Site source was `7af619a610e5f31b3bbbee24386daecb5c37b6e9`.
The assessment runtime was pinned at `e7594d3`.

- **Connection loss while saving.** The browser put one test tab offline.
  Its save failed with `ERR_INTERNET_DISCONNECTED`. The case question stayed
  in the field and **Retry save** was available. Restoring the connection
  and retrying returned HTTP 200. The edited question persisted after reload.
- **Competing edits to the same case.** Two tabs loaded the same synthetic
  case. The first tab saved its edit. The second tab's stale write returned
  HTTP 409 and its draft stayed visible. **Recover changes** read the latest
  revision (HTTP 200), reported overlapping edits and made zero writes.
  After reload the saved tab still showed its committed value, while the
  stale tab still showed its different draft. Deliberately re-entering that
  draft in the current tab then saved with HTTP 200 and survived reload.

The original synthetic question was restored and read back after reload.
The focused Site workspace tests also passed. The browser test covered a
connection failure in one tab with the draft still open. A fresh authorised
document journey and physical phone, screen reader and measured browser
zoom acceptance remain open in [issue #110](https://github.com/mick353/LAIF/issues/110).

## Hosted report and case downloads, 25 November 2026

The signed-in in-app browser completed 27 downloads from the private
Workspace v22 at about 12:24 Canberra. Site source was
`7af619a610e5f31b3bbbee24386daecb5c37b6e9` and the assessment runtime was
pinned at `e7594d3`. All 27 files were opened or checked on disk.

- The retained DTA report and a saved synthetic automated report both
  downloaded as Markdown and JSON. The retained Markdown contained the
  complete canonical report after newline normalization. The automated
  Markdown contained the exact pipeline report and its review brief carried
  the expected source hash and method revision. Both JSON packages preserved
  those identities and included all eight reader-guidance entries.
- All 18 individual files for the synthetic run, including both JSON Lines
  files, matched their corresponding byte sequences in the exported JSON
  package. JSON and JSON Lines parsed successfully.
- The synthetic case's Markdown, checked JSON and CLI manifest matched their
  live previews byte for byte. The downloaded source matched the pinned
  SHA-256. Running the local checker on the downloaded manifest and source
  reproduced identical Markdown and equivalent checked JSON.

The local receipt lists filenames, byte counts and SHA-256 digests under
`.local-evidence/download-acceptance-20261125/`. These checks establish
download and file integrity for the tested report and case paths. The other
live acceptance checks remain in [issue #110](https://github.com/mick353/LAIF/issues/110).

## Original EU Act context and hosted access, 25 November 2026

Codex checked the page layout and boundaries of all eight retained
original-edition context spans across nine rendered pages. Each stored span
also matched its hash and the admitted text within its page window. Article 15
ends on page 61. The saved span includes the next section heading on page 62.
See the [layout and text receipt](2026-11-25-eu-context-layout/README.md).

Sites reported the private Workspace active at v22 with one owner and zero
external visitors. At the earlier observation, native Chrome reached OpenAI
sign-in. The later signed-in check above verified hosted downloads.

## Case previews, recovery and source checks, 18 November 2026

[PR #136](https://github.com/mick353/LAIF/pull/136) improves local case-map
errors for malformed entries and an output file that already exists. Ten
focused checks passed. A seven-record synthetic case across all six roles
retained differing test passages. The full Windows candidate gate discovered
659 tests with two symlink capability skips. Both skipped tests passed
separately using the same checkout through WSL Ubuntu with Python 3.12.3.

[PR #137](https://github.com/mick353/LAIF/pull/137) verifies the retained
original 2024 EU AI Act extraction. All 144 PDF pages matched stored text after
whitespace removal. The check locates the 113 Articles and 13 Annexes in order.
The [reproducible receipt](2026-11-18-eu-original-structure/README.md) explains
the extractor, edition, retained assessment artifacts and scope. The full
attributed assessment and qualified review of legal applicability remain open.

The [private Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)
is at **v22**, source `7af619a610e5f31b3bbbee24386daecb5c37b6e9`, deployment
`appgdep_6afd16dc2aa0819197d60a1c2f48b5fb`. It deployed successfully at
14:09 Canberra with access readback showing one owner and zero external
visitors. The assessment runtime is pinned at `e7594d3`. The public guide is v2.

The recovery release reads the latest saved snapshot after a rejected save.
It combines changes to different records. When the same record has competing
edits, it retains the draft and points the owner to the saved copy for review.
Backup import adds new records and identifies differing existing versions.
It rejects an import that assigns different bytes to the same source ID.
Staged API tests verified stale-save recovery, readback of both edits, retry
after a lost save acknowledgement, overlapping edits and conflicting backup
source identity. TypeScript, case and navigation tests, and production build
passed.

On the deployed v22 at 14:16 Canberra, two signed-in tabs saved distinct
synthetic cases. The second tab reported a newer save. **Recover changes**
read the latest snapshot and saved both cases. Both tabs reloaded with both
new IDs and the earlier synthetic case. During setup, a missed button
activation briefly edited that earlier case's question and analyst fields.
Those fields were restored and read back before the two-tab test. Its two
source records, link and reviewer note also read back. The same-record
conflict and lost-acknowledgement paths were exercised in staged API tests.

Private v21, source `bd9a8869cf447e13ac1682fb3e8c4de13d34d7e7`, deployment
`appgdep_6afd140b745c819185921e14e7fd2519` at 13:57 Canberra, added a separate
**Check case map** action and on-page previews of the report, checked JSON and
CLI manifest. It packages the exact case helper from PR #136. Live signed-in
checking rejected a result when the case changed during processing. Checking
again showed the edited question. The preview at 320 CSS pixels had a
305-pixel body and scroll width.

The hosted preview's manifest hash was
`6adbc190628763a607e1e34fa7ad7c62453c4f7316c0e2c4a78221e511fd98a7`.
The original 1,287-byte retained synthetic source matched its pinned SHA-256
`35ab55f754f39d61a1e24fa7a8cc844dc45bbf223fe88864f967951ae2f2b825`.
Replaying the read-back manifest and source through the local command produced
the same checked JSON data, including an explicitly unsupplied link endpoint.
These artifacts came from the visible case preview and original source view.
The Chrome control surface reported download starts followed by cancellation
at zero transferred bytes for both case and ordinary assessment reports.
Hosted case file transfer was unverified at the 18 November checkpoint.
The earlier v18 assessment downloads are documented in their separate receipt.

At this checkpoint, physical phone, screen reader, measured browser zoom,
intended-user acceptance and hosted network-outage recovery were open in
[issue #110](https://github.com/mick353/LAIF/issues/110).
The 25 November recovery check above provides the later browser evidence.
Source and independent assessment work remain tracked in
[issue #93](https://github.com/mick353/LAIF/issues/93).

## 18 November 2026 follow-through

Repository main `d9bfdaa` includes released PRs #131–134. PR #131 fixes
interruption after report generation so saved outputs and resume instructions
are reported accurately. PR #132 adds the reproducible NIST cited-prose
check: 16/16 retained excerpts match raw spans and normalized official PDF
wording. PR #133 is the explicitly approved additive NIST trace erratum;
eight clause descriptions were incorrect. Historical sources, trace and
assessment remain unchanged; the erratum does not regrade NIST or promote
source status. See the [quotation receipt](2026-11-18-nist-cited-prose/README.md)
and [erratum](2026-11-18-nist-trace-erratum/README.md).

PR #134 adds [explicit case links](../product/CASE_LINKS.md): declared
policy/contract/procedure/test/incident/remedy records, byte identities,
optional exact UTF-8 quotations, declared relationships and explicit unsupplied
roles. Its pure Python validator and renderer support both local files and
browser-supplied bytes. It does not infer legal force, contradictions or
operating controls. The exact candidate passed 657 tests with two explicit
Windows symlink skips; focused case tests passed 8/8. The subsequent erratum
merge changes three documentation files only and passed focused readback.

Private Site **v20**, source `aad6e3d1ab91cdd9cb1bb518bb820ecf3e7cb437`,
deployment `appgdep_6afd0bb81bb881919e9ceae5a5bd59d9`, succeeded with owner-only
access. It adds saved case maps using the exact merged Python helper; the
assessment engine remains `e7594d3`. Browser-runtime and CLI case results were
byte-identical and stale source bytes were rejected. TypeScript, production
build, persistence/API and existing assessment-runtime checks passed.
The public guide remains v2.

Signed-in v20 acceptance created a synthetic case with a pinned policy source,
an explicitly unsupplied test record and a declared policy-to-test link/note.
After "All changes saved" and reload, the map ID, question, missingness reason,
relationship and note persisted. The shared Python worker checked the revision
and reported the unsupplied endpoint. At 320 CSS pixels the case page had
`scrollWidth = clientWidth = 305`; export buttons fit. Hosted case-export file
bytes were not captured because the browser download interface did not emit
a receipt. Local Site/CLI parity and export tests passed; neither proves that
last hosted download step. No export failure was observed.

Before this release, bounded keyboard checks reached all nine private v19
sections at 320 CSS pixels without body overflow; the public guide also had
no body overflow. Escape focus return and selected focus outlines were checked.
These observations do not establish true zoom, screen-reader or physical-phone
acceptance. Existing hosted export evidence below remains a dated v18 receipt.

Normal publisher-byte retrieval for the Ombudsman March 2025 PDF and DTAC
DOCX still returned HTTP 403 on 18 November. No source bytes were acquired or
verification status upgraded. Independent substantive review of NIST mappings,
EU applicability/assessment, intended-user and operational evidence remain open.
Automatic relationship discovery and contradiction adjudication are not part
of the declared case-map increment; they remain separate engineering/research
scope, not completed or merely awaiting a human click.

## Earlier integrated release and acceptance

Reconciled **16 November 2026, 23:12 Canberra (AEDT)**. Owner: LAIF delivery lead.
This is a dated checkpoint. See [delivery tasks](OVERHAUL_TASKS.md) and the
[historical evidence index](INDEX.md).

## Released repository work

Engine revision `e7594d3b98dcea75a06cb6b73d1a0e3d3a7177ce`, merged
[PR #128](https://github.com/mick353/LAIF/pull/128). Documentation-only
follow-ups can share this tested engine identity.

- [PR #125](https://github.com/mick353/LAIF/pull/125): removed four exact duplicate
  aliases (336,837 bytes), retaining all unique reports and current outputs.
  [Hashes and retained paths](2026-11-16-deduplication.json). CLAUDE is under
  8 KB; detailed guidance is linked. Browser/local guides remain separate.
- [PR #126](https://github.com/mick353/LAIF/pull/126): locked Codex exploratory
  predictions, five full retained sources, eight criteria, exact real-text
  deletions and all failures. [Results](../research/overhaul-current/README.md).
- [PR #127](https://github.com/mick353/LAIF/pull/127): ten engine modules and
  compatibility API. Corpus Markdown was byte-identical; JSON changed only its
  truthful source fingerprint. [Comparison](2026-11-16-engine-module-split.md).
- PR #128: separate plain reader summaries, a summary-only jargon gate and ten
  repaired current-report navigation links. Canonical authored reasoning is
  unchanged. Four historical link defects retain their original evidence bytes.
  [Navigation record](2026-11-16-report-navigation.md).

Final integrated full local gate: **645 tests, two explicit Windows symlink
capability skips**, plus corpus/provenance, adversarial, semantic-fidelity and
byte-identical double report regeneration. No GitHub Actions ran. The initial
readability gate found a missing assertion in a new test; it was fixed before
this successful final run. Software verification does not establish independent
accuracy, legal compliance or working operational controls.

## Live Sites and acceptance

[Public reading room](https://laif-public-guide.mick353.chatgpt.site): **v2**,
source `61b815b3c30c422a59888341067a991d7b849d37`, deployment
`appgdep_6afaf2bc69508191ac34ec7f810316b4`, succeeded 23:10 Canberra.
Live browser readback confirmed the public companion explanation and direct
main-workspace link. Anonymous HTTP 200 was established at v1.
The static site has no document upload or analysis endpoint. It includes an
interactive example, eight documentary ceilings, retained report links and
an honest NIST/OECD comparison. Keyboard walkthrough and 390-pixel reflow were
checked locally; no physical-phone or screen-reader result is implied.

[Private Research Workspace](https://laif-research-workspace.mick353.chatgpt.site):
**v19**, source `e79e534fbfb38a53d1258ee4dacc67cc8b3aab234`, deployment
`appgdep_6afaf2881d9c8191833c3b0a30d72eba`, succeeded 23:10 Canberra.
The 28-file browser runtime pins the merged engine revision above. Access
readback remains one owner and zero external visitors. Signed-in sources and
review records are saved in private cloud storage; browser computation does
not mean documents stay only on the device.

Site checks passed for storage/API isolation, source catalogue, decisions,
extraction, review brief, automatic criteria, plain summaries, report rendering,
TypeScript and production build. WebAssembly Python processed DTA, LAIF,
synthetic PDF and policy fixtures; source/quotation identity and negative
path/source checks passed. Local browser inspection confirmed separate summaries
and expandable original authored wording.

At v18, fresh hosted synthetic run `9561ab12-5fec-4357-a62c-e3b47ca1544e` used the
merged engine, verified all 28 runtime files and eight source quotations, produced
eight criterion judgments, saved and survived reload. Downloaded Markdown and
JSON were read and checked: [export receipt](2026-11-16-hosted-acceptance.md).
The run remains `DRAFT_REVIEW_REQUIRED`; no operator or legal attestation was
fabricated. Previous runs retain their original method and report.

The v19 interface pass preserves the engine and saved records. The source view
shows document/edition; assessment and evidence steps open their corresponding
views. Selecting an older run survives the source-to-assessment round trip.
Canberra timestamps and short IDs distinguish repeated runs. Duplicate intake
opens the existing source. Both Sites explain their roles and link to each other.
Live browser inspection preserved older run `9578d1db-efd3-48e7-bafe-6ccef52bcf4f`
through that round trip and opened quoted evidence. Focused navigation,
storage/API isolation, source catalogue, decisions, extraction, review brief,
guidance, summaries and rendering checks passed, with TypeScript and production
build. Public static checks and local mobile reflow passed. The unchanged
engine's full gate was not repeated for this interface-only pass.

## Remaining evidence-dependent acceptance

| Item / owner | State and next step |
|---|---|
| Intended-user acceptance / product owner | Fresh owner-document review, recovery, physical phone and screen reader remain unobserved. Synthetic browser checks do not replace these. |
| Preferred comparator intake / source custodian | Ombudsman March 2025 guide edition verified, but normal PC byte retrieval returned HTTP 403. Supply publisher PDF bytes or wait for working authoritative retrieval. Current comparison openly uses retained NIST/OECD. |
| Independent assessment validity / research owner | Unblinded Codex predictions are exploratory; independent adjudication and empirical control-effectiveness evidence remain absent. |
| Source/legal gates / source custodian | Original EU Act assessment, NIST fidelity qualifications and DTAC upstream identity remain separately tracked in issue #93. |

[Issue #110](https://github.com/mick353/LAIF/issues/110) remains open for user
acceptance; [issue #93](https://github.com/mick353/LAIF/issues/93) remains open
for source/legal evidence. These are not software fixes that a passing build
can establish. Untracked owner attachments are preserved.
