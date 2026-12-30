# Evidence reader programme: progress

Single source of truth for status. Design: [PLAN.md](PLAN.md).

## How to work on this (Claude, Codex or a person)

Codex resumed lead on 28 December 2026 after Claude consolidated main. This file is the handoff between sessions.

1. Read this file, then PLAN.md, `CLAUDE.md` and `AGENTS.md`. Fetch main and
   check the open PRs listed under "Current state".
2. Take the first unchecked item under "What to do next". Branch from current main,
   do one step, and keep the PR small.
3. Every reader PR updates this file in the same PR:
   - the phase table;
   - the next actions;
   - one handoff-log line (date, agent, PR, what is half-done).
4. Before stopping mid-task, push the branch and add a handoff line saying
   exactly where you stopped, even if no PR exists yet.
5. Never record a result you did not run. Write "not run" when that is the
   case. Packets A–E, B and the #180/#182 study cases are development
   material, so scores on them are not held-out evidence.

Token economy:

- Read only the files a step names.
- Run focused tests while working and the full gate once per PR.
- Link to large outputs instead of pasting them.

## Current state, 30 December 2026

Codex owns the evidence-first release. Mick approved replacing automatic
verdict headings with questions and passages. Keep #258 on hold. #259 and #260 are in
main. Site v65 retains the v61 assessment method and adds optional selection inspection. Preserve historical records.

| Phase | State | Evidence or next action |
|---|---|---|
| Presentation | Live on owner-private Site v65 | Keep machine labels available as diagnostics only |
| Retrieval | [11-source check](../verification/RETRIEVAL_CHECK.md) | Component ranking found 9/19 targets in the first three. No score or verdict change. |
| Wrapped prose | Verified for retrieval | Wrapped right and following paragraphs recovered from the retained text |
| Authored evidence | [Seven-source audit](../verification/AUTHORED_COMPARISON.md) | 12 of 16 labels coincide. No explicit overlap with the 38 author-selected excerpts |
| #248 | [Compared on Swift](../research/swift-paired-20261228/README.md) | Keep linked operations. The alternative lost 20 correct labels overall |
| Offline evidence | [Inspect and replay](READING_CONTEXT.md) | 248 exports verified. Optional surrounding blocks expose more wording |
| Provision navigation | [PC and private Site v65](PROVISION_REVIEW.md) | [135/184 visible](../research/provision-study-20261228/README.md), 78/184 complete original citations. No change to decisions. |
| Actor and evidence review | [Development results](../research/proof-28b/README.md) | Current 13/16 on fresh transfer, event challenger 8/16. No default change. [Earlier selections](PROVISION_REVIEW.md) available offline. New inspections use v2. |
| Oversight and citation review | [Two collections and three profiles](../research/authority-30/README.md) | 8/12 vs 7/12 on the final blind comparison. Both made two wrong firm calls. Keep the default. [PC review](PROVISION_REVIEW.md) shows missing role wording and surrounding passages. |
| Power and scope | [New transfer and follow-up](../research/scope-follow/README.md) | Final 12, current 5 or 6 correct, explicit choices 9 or 10 and shared wording 8 or 9. No promotion. |
| Qualification | Fresh round sealed, not scored | No new default or sealed scoring without a frozen candidate |


**Lead:** Codex. **Integration branch:** main. Before this consolidation the PC
ran a branch 92 commits ahead of main, with 28 draft PRs open. That branch is now
merged, so start new work from main.

**What runs on the PC**

- Model: standard Swift Qwen4 35B A3B NVFP4 through Basalt 0.12.0, pinned in
  `scripts/laif_swift_backend.py`. It starts on demand and stops when the command
  exits. Nothing should hold PC resources while LAIF is idle.
  [Paired check against 0.11.0](../research/basalt-012-20261230/README.md): 225/248 against 227/248 on disclosed rows.
  Results before 30 December 2026 used 0.11.0.
- The old 27B, the previous 35B GGUF and Ollama are retired. Do not follow older
  instructions that start them. Saved readings from them still replay offline.
- Default for new Swift readings: `checked-linked-operations`.

**How accurate it is**

| Evidence | Exact | Wrong firm answers |
|---|---:|---:|
| Swift, disclosed rounds 3, 4, 5 and 9 (development) | 227/248 (92%) | 15/185 (8%) |
| Previous 35B, round 5 when fresh | 59/71 (83%) | 6/47 (13%) |
| Previous 35B, round 9 when fresh | 43/60 (72%) | 9/46 (20%), [record](QWEN4_REPLACEMENT.md#round-9-replacement-qualification) |

The D1 marks allow 2% wrong firm answers. **D1 is not met.** The 92% comes from
material the reader was improved on. Expect less on unseen documents until a
fresh sealed round says otherwise. Reader output does not change LAIF scores.

**Reader work and approved integration**

| PR | State | Needs |
|---|---|---|
| [#248](https://github.com/mick353/LAIF/pull/248) | Rejected for promotion | 207/248 correct, 15/166 wrong firm, 85/184 complete against 78/184 for default. |
| #156, #249, #250, #251 | Combined in #257 | See [review and limitations](../verification/CURRENT.md). Hosted pin is separate. |

**Closed on 28 December without merging.** Branches are kept and any PR can be reopened.

| PR | Why |
|---|---|
| #247 | Superseded by the Swift default |
| #222, #223, #227, #175 | Earlier reader designs, overtaken by linked operations |
| #151, #176 | Rule-based detectors that did not hold up on unseen passages |
| #252 | Trial score failed on all seven fresh targets |
| #253 | Experimental CPU instruction reader. The private Site carries an opt-in copy, so its branch must stay. |

## What to do next

- [x] Retain qualifiers embedded within the subject in the optional inspector. Reconstruct prior v1 records.

- [x] Verify maps across all seven retained text files and test PC review on eight original PDF and DOCX sources.

- [x] Test provision links, actor matching and compact CPU inference on disclosed data. Test retrieval on two fresh samples.
- [x] Test role and exception reasoning with matched-length controls. [Results](../research/proof-28b/README.md).
- [x] Share an [actor and target brief](../research/authority-30/brief.json) with separate development annotators. Compare scrutiny, challenge and disclosure on two new samples.
- [x] Test role evidence separately from the procedure and rerun the T07 charter with earlier context. Keep original judgments intact.
- [ ] Codex owns unproven authority, scope and missing qualifications. Test whether role evidence establishes a power over others, not just an investigation of the party. Verify the operation affected by each exception. Keep the 36 new cases as disclosed material and D3 for Mick. No qualification run.


- [x] Run #248's reader and the current default on Swift over the same disclosed
  rounds. Kept linked operations. #248 closed after #261.
- [ ] Work on the known errors: wrong MIXED findings and governing-body (G.1) findings.
- [x] Build a new sealed round. Independent AI labelling sessions agreed on 58 of 60 before adjudication. Owner spot check remains outstanding. Rounds 1 to 5 and 9 have been scored. Use separate
  annotator, second annotator and adjudicator sessions that do not build the reader.
- [ ] Freeze the reader, score that round once on the PC and publish the result
  whether it passes or fails.
- [ ] Return to the strong versus weak document comparison
  ([exploratory result](../research/overhaul-current): 29 of 40 predictions matched).
  The preferred strong comparator returned HTTP 403, so find another source or ask
  the owner to download it.
- [x] Owner approved #156, #249 with #250, and #251.
- [ ] Test indirect operating limits and hard-wrapped requirements on fresh publisher groups.

Issues [#93](https://github.com/mick353/LAIF/issues/93) (sources and interpretation)
and [#110](https://github.com/mick353/LAIF/issues/110) (Site acceptance) stay open.

## Earlier handoff, 11 December 2026 (historical)

Model names, defaults and open-PR lists from here down describe that date.

The installed 35B with low thinking is the target for replacing the PC reader.
The checked scope profile adds two source checks. For an existing denial it
checks whether the actor, effect and object match the function. For a reading
already held for review it requests an independent reading before arbitrating.
The 35B reached 81/89 versus 80/89 for the checked 27B, with 4/58 versus 6/60
wrong firm answers. It also led the separate 24-item transfer set. The
fresh PC command repeated an incorrect denial under the measured settings.
See the [comparison and retirement status](QWEN4_REPLACEMENT.md).

| Current phase | Owner | Acceptance evidence and next action |
|---|---|---|
| P6 round 3 independent comparison | Reader builder and separate adjudicator | Frozen 35B 50/60 versus checked 27B 47/60 on 13 new source documents. The 35B made 5/39 wrong firm findings and reached 34/42 decisive recall. Both miss D1. Both predictions replayed on all 60 inputs. A 57-judgment reserve was independently annotated and adjudicated and remains unseen by the builder. |
| P2 matched provisions | Codex | The optional matched-provisions reader selects the clauses that grant a function and the clauses that remove it in a stated case. A second reading checks the actor, object and operative scope without seeing the proposed direction. A disagreement over direction can receive an independent tie-break. Both directions require distinct, exact source words. |
| P2 evidence presentation and mixed provisions | Codex | The report explanation uses the independently retained evidence. A search for a missing opposite direction corrected one development reading and introduced one wrong mixed reading. In the paired study, the checked 27B got 48/60 against 50/60 for the 35B operation check, with better recall and more wrong firm findings. Neither qualifies. Leave the experimental search out of the candidate. |
| P3 whole-document consultation | Codex | The live 27B and 35B each matched five of six authored Word and PDF control outcomes. Both missed one side of the same mixed provision. Every session replayed. Keep consultation in the promotion checks. |
| P2 operation classification | Codex | Optional `checked-effect-types` verifies the operation described by each provisional witness without giving the checker the original decision. On the now-disclosed round 2 material, it improved 43/60 to 50/60 and reduced wrong firm answers from 14/50 to 5/40. Remaining wrong firm answers missed a direction of a mixed provision. This is development evidence. |
| P2 source-effect discovery and P6 qualification | Codex | The optional `checked-source-effects` candidate matched 85/89 on disclosed round 1, D and E and met every D1 mark on each packet. The checked 27B matched 80/89. The prospectively frozen 35B matched 43/60 on the separately scored round 2 and failed D1. Keep the current default. Review the wrong firm decisions before registering another blind round. |
| P1 source coverage and P2 evidence checks | Codex | Development candidate `codex/reader-source-boundaries` preserves primary windows and reads across narrow cuts. The complete operative statement was available in 144/144 controlled layout variants versus 94/144 under the previous planner. The optional `checked-anchored-cases` profile binds the relation check to exact numbered source items and allows repeated valid selections to proceed through the usual validation. Correct initial evidence can still be rejected on semantic grounds, and missing initial candidate evidence needs a separate discovery fix. |
| P3 local runtime migration | Codex (reader), Claude (PC server) | [Workstation acceptance](LLAMA_CPP_ACCEPTANCE.md). With Ollama physically stopped, the text-only plain llama.cpp preset reproduced all 11 archived decisions and every quotation, direction and source location. The final Windows code gate ran 983 tests: 981 passed and two Windows symlink checks were skipped. |
| P3 research compatibility | Codex | Draft [#230](https://github.com/mick353/LAIF/pull/230) retains all #215 profiles and reproduced all 85 historical files (2,414 predictions). The research CLI independently replayed 77 fresh predictions from seven 11-question runs, including repeat runs of the plain and fast configurations, byte for byte. With Ollama physically stopped, the Windows gate on `dc0d835` ran 1,014 tests, with 1,012 passes and two skips, and reproduced the generated reports. [#228](https://github.com/mick353/LAIF/pull/228) records the paired runtime comparison. |
| P6 rounds 4 and 5 | Reader builder and separate adjudicator | Both frozen rounds have been scored. Round 5 linked operations reached 59/71 versus 55/71, with 41/49 versus 37/49 decisive recall and 6/47 versus 7/44 wrong firm findings. Mixed recall was 4/6 versus 5/6. Both miss D1. The staged 35B-default branch has passed its software gate. Fresh default-route model smoke tests were deferred so the owner could use the GPU. |
| P2 linked operations | Codex | The optional profile asks separately which clauses supply and which expressly remove the function. The verifier can select the governing clauses and reassess a disagreement over direction. The native route recovered both sides of the failing Word control and a fresh Word control with distinct authorities. Both replayed exactly. Round 5 exposed two one-sided findings that skipped the missing-direction search. The search now runs for any component, with focused regression tests and fresh evaluation pending. |
| Browser evidence review, 16 December | Codex | Private Site v44 exposes exact topic leads, surrounding wording, source-matched earlier reviews and citation cautions. [Operating limits draft](../verification/OPERATING_LIMITS_20261216.md) changes the automatic reader separately. Semantic approval remains outstanding. |
| Standard provision review | Codex | [Research report extension](../verification/STANDARD_PROVISION_REVIEW.md) proposed. Separate from model qualification and formal scoring. |
| P3 optional sentence reader | Codex | The v6 request schema specifies the same eight-choice maximum that the reader enforces. Exact v5 records retain their original protocol during offline replay. The optional profile is available from the [single-passage command](../LOCAL_SETUP.md#use-the-35b-model-on-one-passage). |
| P1 PDF consult coverage | Codex | New PDF consult plans identify textless pages with possible visible content. Incomplete reports retain exact findings from extracted pages for review. Blank pages and pre-existing consult archives replay under their respective plans. OCR and mixed image/text page coverage remain open. |
| P1 Word table reading | Codex | New local consult sessions carry exact cell locations and associate text with its neighbouring row and column labels in regular tables. With the live 35B, moving a permission from licence reversal to an unrelated action changed the finding from an explicit review power to unresolved. Both sessions replayed exactly. Merged layouts only supply stored coordinates. |

The Windows fixture fix and step 4 results are on main through
[#214](https://github.com/mick353/LAIF/pull/214) and
[#213](https://github.com/mick353/LAIF/pull/213). Reader development continues
in [draft #215](https://github.com/mick353/LAIF/pull/215). The draft owns
the latest experiment and its evidence. The 2% wrong-firm ceiling and the
other D1 requirements apply. A reader still needs to pass on all three
development packets before the round 2 freeze. The PC runbook identifies
the completed December 6 assignment as historical.

Codex owns the reader correction in draft #215. The PC passage reader follows
governing lines and internal references. On 21 authored document checks the
selected line alone gave 8 correct readings; supplying verified governing
text gave 19. Checking what the provision regulates raised this to 21/21;
the same check scored 15/16 and 8/10 on two further authored sets. On the
60 published development passages, checking whether
the claimed function has the required source facts corrected two more wrong
firm answers, from 7/44 to 5/42 (53/60 exact). On D the same method scored
16/18 and on E 11/11. The separate two-step reader scored 18/18 on D but
43/60 on round one. Round 2 stays sealed. The [study](../research/reader-functional-20261210/README.md)
contains denominators and regressions. The [reference audit](../research/reader-functional-20261210/REFERENCE_AUDIT.md)
examines all seven remaining misses and 28 correctly read controls.

The whole-document PC path can now plan and read long single-line extracts
in source-bound pieces. Existing saved plans retain their original layout.
This closes a coverage failure independently of the semantic research in #215.

PC source review can show the original lines outside a saved passage and
identify a clearly bounded section incorporated by reference. The saved
opinion keeps its original request and conclusion.
Reader accuracy and D1 qualification remain with draft #215.

## Historical phase snapshot

As of 2026-12-06. #182 (owner-approved), #183–#196, #198–#201 and #203–#210 are merged; reader v2 steps 1–3 are #208–#210.

- **Active agent:** Claude, from 2026-12-05, until handed back.
- **Open reader PRs:**
  - #182 merged 2026-12-05 with owner approval in chat. The full gate on the merged tree passed with 907 tests.
  - #176: provision-reader rules, Claude draft. Not recommended for merge.
  - #179, #175, #151: research drafts.
- **Phase status against PLAN section 6:**

| Phase | State | Evidence |
|---|---|---|
| P0 | Done | Held-out replay (#176); this plan |
| P1 Structure | Partly implemented | The PC structure trace locates headings, printed items and Word paragraphs with a directly declared, verified list instance and level. The Word trace recovered both governing paragraphs around an unchanged quotation and original offset. Style-inherited numbering, rendered labels, unmarked captions and visual PDF hierarchy remain open. |
| P2 Candidates and coverage | Partly done in #182 (open) | `laif_llm_passages.py`, `laif_llm_remedy_index.py`: indexed source units, remedy/exclusion index. Remedy-focused; no per-component searched-coverage record yet. |
| P3 Reader interface and replay | Partly done | Released optional local reader (Ollama, `qwen3.8:27b-q8_0` pinned by digest). #182 adds `consult`/`consult-replay` with byte-identical offline replay of 12–15 report pairs. Local backend only; no hosted or generic OpenAI-compatible adapter. |
| P3 backend interface | Local runtime migration in [#228](https://github.com/mick353/LAIF/pull/228) | The original shared backend shipped in #185. The merged migration routes the passage, scan, whole-document and benchmark commands through local llama-server. Existing readers and saved records can be replayed offline. Live workstation acceptance is tracked above. |
| P4 Verifier and result | Partly done in #182 (open) | Exact citation IDs, independent link verification, review holds. 1,026 quotation occurrences matched source. Results are opt-in PC consultation only and do not change released scoring. The status set from PLAN section 3 is not adopted. |
| P5 Model selection | Not started | Only one model has been tried (27B, workstation-class). |
| P4/P6 clause-level development | Evaluated in draft #215 on 10 December | Exact short quotations can separate opposing provisions within one sentence. On disclosed round 1 the new reader grounded 28/42 stated answers versus 35/42 for the earlier one-call reader. Scope qualification remains open. |
| P6 Held-out round | Round 1 scored once on 2026-12-06: **all three readers fail D1** ([results](../research/heldout-round-1-results/README.md)) | Round 1 packet adjudicated and sealed (#198–#200). Reader configuration frozen on 2026-12-06 ([FREEZE](../research/heldout-round-1-freeze/FREEZE.md)). Primary `directed`: exact match 32/60 (0.53), stated-provision recall 17/42 (0.40), wrong firm 6/23 (0.26), not-stated precision 15/37 (0.41), exact quotes 27/27. `standard`: 30/60, recall 19/42, wrong firm 9/28. Rules baseline: 19/60, recall 1/42. MIXED recall for `directed` is 0/8. The packet is now development material. Earlier: Codex studies are small and internally adjudicated. #180: 20 fictional policies; released local reader 17/20 against rules 6/20, 2 wrong firm answers. #182: 11 internal cases, 5 matched, 6 held for review, 0 wrong firm. No dual annotation and no pass marks sealed in advance. |
| P6 tooling | Done (#184) | `scripts/laif_reader_eval.py` scores any reader against a sealed packet with pass marks, intervals, strata and annotator agreement ([guide](EVALUATION.md)). Reproduces the published D/E held-out counts exactly. |
| P1 offline source navigation | Printed section citations | The review identifies exact citation positions and candidate headings. Four standard-reader records reopened offline against their original documents, retaining all four saved opinions. |
| P7 Ship | Not started | — |

- **Main gaps against the goal:**
  - Review holds are frequent: 6 of 11 cases in #182.
  - Most work covers remedies (Q1.2) and a few components, not all twelve.
  - No laptop-sized model has been tested.
  - No independent held-out round has been run.
- **Environment limit:** the Claude cloud sandbox cannot reach Hugging Face,
  Ollama or other model hosts. Model runs happen on the owner's PC, through
  Codex or the owner.
- **Gate:** Codex reports a full Windows gate on `17b0f6c` (#182), with 889
  tests passing and 2 skipped. This was not rerun here.

## Earlier next actions (historical)

The current list is under "What to do next" above.

- [x] Replay the matched-provisions development run and independently score both frozen readers on the 57-judgment reserve.
- [x] Correct the scope of excluded remedies and disclosures, preserve governing wording, and then run both frozen configurations on the 71-judgment reserve.
- [x] Run the expanded missing-direction search on a short blind diagnostic packet. The 35B got 6/8 against the 27B's 2/8, including 3/4 versus 0/4 mixed findings. Two recoveries trace directly to the new search.
- [ ] Resolve the remaining exclusion errors and verify a separate qualification packet before changing the workstation default. The short diagnostic still had one wrong firm finding.
- [x] Check the exception-list and self-contained waiver repair. Both original misses now replay correctly. On seven fresh judgments the 35B scored 6/7 against the 27B's 4/7. The new check changed neither the label nor evidence on the fresh packet.
- [x] Check the live-test scope clarification against the disclosed broadcast example and a separate short blind packet. The broadcast requirement and earlier road-test waiver replayed correctly. The 35B scored 6/7 against the 27B's 3/7.

- [x] Replay the existing checked research profiles through the new CLI on the workstation. Keep the compatibility branch in draft pending the canonical migration and #215 review.

- [x] Compared the frozen clause-level profile and earlier one-call reader on 12 new authored pairs and all three disclosed packets with the same installed model and runtime. [Results, inputs and replay evidence](../research/reader-clause-scope-20261210/README.md).
- [x] Retain governing wording around a precise citation, check the regulated object, and reopen the original source at the recorded offsets. Four published cases reproduced from the original files, including a surviving error.
- [x] Meet D1 on all three disclosed packets with one procedure. The local `checked-source-effects` candidate passed separately on round 1, D and E. Keep the previous default until release acceptance.
- [x] Reconstruct source introductions and verified in-document references. Exercise original files, record/replay, and offline review at the normal PC entry point on 21 authored cases.
- [x] Complete the registered source-entailment and relationship runs, then assess firm errors, missed provisions and regressions separately on each packet.
- [ ] Review the proposed operating-limit and negative-duty changes on `codex/operating-limit-evidence`. Rebuild the hosted pin only after acceptance and repeat source checks on a new run. No workstation reader qualification follows from this work.
- [ ] Review the standard provision extension for relevance and scope on fresh sources. Confirm the separate private Workspace after sign-in.
- [x] Make the optional sentence reader specify its existing evidence-choice limit in the request and verify replay of the earlier format.
- [x] Expose the existing numbered reader for a selected passage, with sealed live answers and offline replay.

- [x] Recover a rejected passage reading using smaller, source-bound ranges while preserving the accepted windows and the original failed attempt.
- [x] Show enclosing section references and unresolved relative references in offline passage review.
- [x] Reopen saved backend readings and locate printed section-sign citations, including ambiguous or missing headings, in the original source.

- [x] Recover readable text previously withheld solely because a source line exceeded the model window.

- [x] Show the original introductions and referenced subsections in offline PC review.

- [x] P0: Held-out replay of baseline, #151 and candidate
  ([report](../research/operative-proficiency-20261129/provision-reader/heldout/REPORT.md)).
- [x] P0: Plan and progress files.
- [x] Decisions D1–D5 recorded (2026-12-05).
- [x] Put the plan and tracker on main (#183).
- [x] P6 tooling: common scorer with sealed pass marks (`laif_reader_eval.py`).
- [x] P3: backend interface and replay for `laif_local_read.py`.
- [x] P3: whole-document scan, offline scan review and checkpoint use the backend layer (local server, records, replay). The Ollama path is unchanged.
- [x] P3: #182 consult sessions accept `--backend server`. Their call records and offline replay are unchanged.
- [x] PC: verified default live reads and sealed replay on the installed router. Strict schema and model identity checks are recorded in the [acceptance report](LLAMA_CPP_ACCEPTANCE.md).
- [x] P6 prep: held-out round 1 built by separate annotator and adjudicator sessions so that reader builders stay blind (#198, #199, #200). Reader builders must not open its labels.
- [ ] P6 prep: assemble held-out round 1 under D3/D4.
  - [x] Claude selects the sources and writes annotator-1 labels (2026-12-05: 60 judgments, 27 sources, sealed; eval-packet digest in [seal.json](../research/heldout-round-1/seal.json)). Not yet scored.
  - [x] Annotator 2 labels blind (a fresh Claude session since D6; was Codex): follow [HELDOUT_R1_ANNOTATOR2.md](HELDOUT_R1_ANNOTATOR2.md). Done 2026-12-06 (#199, `annotator-2.jsonl`, 60 labels).
  - [x] Owner adjudicates disagreements (`combine_labels.py combine --adjudication`), then seals the adjudicated packet (2026-12-06: delegated to a Claude adjudicator under D6; 6 rows adjudicated; digest in [seal-adjudicated.json](../research/heldout-round-1/seal-adjudicated.json)).
  - [x] Reader builders freeze the exact configuration to be scored before the single scoring run (2026-12-06, [FREEZE.json](../research/heldout-round-1-freeze/FREEZE.json), [rationale](../research/heldout-round-1-freeze/FREEZE.md), freeze commit `19fa641`). Three readers: keyword-rules baseline (`laif_reader_rules_baseline.py`, new), local model `directed` (primary) and `standard`, all on `qwen3.8:27b-q8_0` (Ollama digest `8f5fb6b7…`, Ollama 0.40.19). Reader code commit `1ca5724`. `check_freeze.py` verifies the checkout, runtime and prediction files. Chosen without opening held-out labels.
  - [x] **PC: single scoring run** (2026-12-06, [results](../research/heldout-round-1-results/README.md); freeze and prediction checks PASS; one drifted source verified under #203; no restarts, no reader errors; model replays byte-identical). Original request: `Do docs/reader-programme/PC_TASK.md` (current request). All three prediction files first, then score each once against the adjudicated digest `0c6b2ba7…afe6`. Publish result JSON only, with per-stratum intervals and failures.
  - The packet is sealed before any run.
  - **Builder rule:** no session may read `docs/research/heldout-round-1/` labels while changing reader code, until the round is scored.
- [x] **PC benchmark** on packets D and E with `qwen3.8:27b-q8_0`, standard and scope-focused profiles (2026-12-05, [results](../research/reader-benchmark-20261205/README.md)). No run meets the D1 pass marks. Stated-provision recall was 0.50–0.86. Wrong firm rate on E was 0.25–0.29. Exact quotes were 100%. These are development packets, not held-out evidence. The laptop-sized model was not run, because no LM Studio or llama.cpp server was serving one; see the `--backend server` item above.
- [x] Error analysis of round 1 (#194). Misses are mostly UNRESOLVED on plain express refusals ("not able to change", "unable to accept", "no legal powers to overturn") and plain powers ("may … decide"). Wrong MIXED answers come from reading a neighbouring protection (telling someone the outcome, the applicant's own withdrawal) as the opposite direction.
- [x] New opt-in reading profile `directed` (`laif_local_read.DIRECTED_INSTRUCTION`): denial, then grant, then same-object MIXED, then unresolved. Earlier profiles are byte-identical, and saved readings still verify.
- [x] **Reader v2 step 1: row-by-row error analysis** of all three round 1 readers and the D/E benchmark ([ERROR_ANALYSIS.md](../research/heldout-round-1-results/ERROR_ANALYSIS.md), generated by `error_analysis.py`). 22 of `directed`'s 28 misses are UNRESOLVED on a stated provision. Classes: denial not recognised (F1), function named in other words (F2), plain grant missed (F3), both directions given one answer (F4), neighbouring object read as the function (F5), direction inverted (F6), format failure (F7). The `directed` MIXED rule ("same people") contradicts the shared annotation guideline.
- [x] **Reader v2 step 2:** opt-in profile `decomposed` (`scripts/laif_decomposed_read.py`, protocol `decomposed-reading-v4`). The model lists PROVIDES quotes and RULES-OUT quotes separately against a 24-component function guide, and tags each quote as this function / neighbouring object / mention, and operative / condition on a grant / not operative. Code derives the label: only exact, once-occurring, operative quotes about this function count; both directions give MIXED (the annotation guideline's rule, including different actors); REVIEW only when every quote claimed for a direction fails verification or opposite quotes overlap. Earlier profiles untouched (frozen instruction hashes tested). Runs through the backend layer only, so readings replay. **The component guide is reader guidance paraphrasing `LAIF_v1.2.txt` and needs semantic review before any default or report use.** Not yet run on any real model.
- [x] **Reader v2 step 3:** opt-in bring-your-own cloud backend (D2): `--backend cloud --allow-external-ai` loads `scripts/laif_cloud_backend.py` (Anthropic Messages API, default model `claude-opus-5-5`, `--model` to change, `--cloud-effort` default `high`). Key from `ANTHROPIC_API_KEY` only and never recorded; notice on every run that text leaves the machine; answers sealed through `RecordingBackend` and replayed byte for byte offline; refusals and truncation are unfinished answers, not readings. The no-external-AI test now exempts exactly that adapter and its loopback-stub test, and only for the provider's name. Off by default, not imported by the gate. Transport checked once against the real host with a dummy key (HTTP 401, no document text sent); **no real reading has been made: no key is available to this session**. No provider or model is supported until scored against the pass marks.
- [x] **Reader v2 step 4:** development evaluation of `sentences` and `decomposed` on round 1, D and E, reported separately. Runner: `scripts/laif_reader_dev_eval.py`. **Run on the PC with `qwen3.8:27b-q8_0`** (`decomposed` on 2026-12-06, `sentences` on 2026-12-07; [results](../research/reader-v2-dev/README.md)). **No profile meets every D1 mark on any packet.**
  - **`sentences`** (the better of the two on all three packets):
    - r1: 46/60 exact, recall 31/42 (0.74), wrong firm 9/40 (0.23), not-stated precision 15/19 (0.79), review 1/60.
    - D: 16/18 exact, recall 10/12, wrong firm 1/11, not-stated precision 6/7.
    - E: 10/11 exact, recall 6/7, wrong firm 0/6, not-stated precision 4/4, review 1/11. E fails recall only.
  - **`decomposed`:**
    - r1: 42/60 exact, recall 0.79, wrong firm 15/48 (0.31).
    - D: 14/18 exact, wrong firm 4/15.
    - E: 9/11 exact, wrong firm 2/7.
  - Exact quotes were 100% and there were no unavailable rows. All six replays were byte-identical. The `decomposed` records were also replayed on post-#212 main, byte-identical, so that run stands on current code.
  - The remaining blockers are wrong firm answers on round 1 and stated-provision recall everywhere.
  - Rows that both profiles misread (r1: H003, H006, H025, H044, H045; D: D15) are a concrete target list for the next design iteration.
  - A rule that holds disagreements for review would exceed the 10% review mark on round 1, because the profiles disagree on 19 of 60 rows.
  - `sentences-small` was not run: no smaller model is served on the PC.
  - Hosted: **not pursued.** A scheduled note from the owner's orchestration session on 2026-12-06 said the owner declines separate API charges: no API key and no paid hosted backend; all model runs go through the PC. The opt-in adapter merged in #210 stays off by default, needs a key that will not be provided, and is not used by any run or the gate. Whether to remove it is left to the owner.
  - Local: requested in [PC_TASK.md](PC_TASK.md) (current request): profiles `sentences` and `decomposed` on `qwen3.8:27b-q8_0`, round 1, D and E separately.
  - New profile `sentences` (`scripts/laif_sentence_read.py`, protocol `sentence-choice-v5`) for small local models: the passage is split into numbered segments in code; the model answers two narrow questions (which segments provide the function, which rule it out) with segment numbers and relevance/force tags; witnesses are the exact segment text, so quotes cannot be mis-copied; the label is derived in code. On the development packets 55 of 57 round 1 gold spans and all D/E gold spans fall inside one segment. Not yet run on a real model.
- [x] **Reader evidence selection experiment (2026-12-08):** tested one-call clause selection and a second same-model source check on disclosed round 1, D and E. One call improved round 1 to 51/60 and passed E (11/11). D stayed at 16/18. The second check reduced round 1 to 49/60. Both still fail D1 on round 1 and D. All six output files replay byte for byte. See the [results and limits](../research/reader-selection-20261208/README.md).
- [ ] **Reader development:** verify that the reader distinguishes the authority, affected object and conditional scope of a grant or exclusion across sources. Assess evidence coverage and wrong firm answers as well as label agreement. Do this before proposing another default reader or a held-out run.
- [ ] **Reader development:** test candidate discovery on unfamiliar instruments when the first pass selects no operative evidence. Check both directions and whether newly retrieved items improve recall without increasing wrong firm results. Treat the source-coverage tests and targeted diagnostics as engineering evidence.
- [x] **Reader v2 step 5:** prospectively freeze the D1-qualified candidate and score round 2 once. The source-effects reader failed D1. See the [freeze](HELDOUT_R2_FREEZE.json) and the [measured result](QWEN4_REPLACEMENT.md#independent-round-2-result).
- [ ] **Next blind evaluation:** use a new sealed packet after changing the reader. Round 2 is now development material. The next reader has to check support for every provisional finding and distinguish genuinely missing evidence from a stated exclusion.
- [ ] **PC round 2** (deferred until after the held-out run): packets D and E with `directed`. If recall improves without new wrong firm answers, the next step is a sealed held-out round. Packets D and E informed this change, so their scores are now development fit only.
- [x] Owner approval of #182 (given in chat 2026-12-05; merged).
- [x] P2: coverage record from verified scans (`laif_coverage_record.py`), with outcomes STATED / EXPRESSLY_WITHHELD / QUALIFIED_NEEDS_REVIEW / NOT_STATED_IN_DOCUMENT / INCOMPLETE. It is opt-in and not used by scoring. Wording approved for records (D5); report use gated on held-out precision.
- [x] P2: 24-component roll-up across scans (`laif_coverage_summary.py`). Unscanned components are shown as NOT_SCANNED.
- [ ] P2: coverage record for consult sessions (#182 outputs). Mapping consult statuses to outcomes is a semantic decision. Proposal: PROVISIONAL readings map to STATED/WITHHELD/QUALIFIED by label; READERS_DISAGREE, EVIDENCE_NOT_UPHELD and EVIDENCE_NEEDS_REVIEW map to QUALIFIED_NEEDS_REVIEW; anything incomplete maps to INCOMPLETE. NOT_STATED is used only when every block was examined and no passage was selected.
- [ ] P1: Resolve style-inherited Word list definitions, displayed labels and unmarked clause captions in the structure trace (`laif_reading_structure.py`). Native list ancestry currently covers explicit paragraph-level declarations. Local navigation identified 43 such items in the DTAC Word form and 67 in the NIST Word original. Seven NIST paragraphs expressly cancel numbering. Existing reading-text digests and archived paragraph locations verified. PDF visual hierarchy remains open.
- [ ] P4: adopt the PLAN section 3 status set (established, excluded, qualified, not stated, needs review) for consult and scan outputs. This needs semantic review.
- [ ] P2–P8: see PLAN.md section 6.

## Decisions

| ID | Question | Recommendation | Status |
|---|---|---|---|
| D1 | Pass marks | **Adopted 2026-12-05** (Claude, under the owner's delegation "make the decisions"). Marks: stated-provision recall ≥ 0.90, wrong firm answers ≤ 2%, exact quotes 100%, "not stated" precision ≥ 0.95, review holds ≤ 10% (added because the owner rejects "can't tell" as an outcome). File: `pass-marks.json`. Each held-out packet seals a copy. | Decided |
| D2 | Default reader backend | **Decided 2026-12-05 by the owner.** Local by default: Ollama or a local chat-completions server. Once the core reader works, add an opt-in bring-your-own cloud AI backend with these rules: the user's key in an environment variable; an explicit per-run notice that the document leaves the machine; sealed records; each provider and model scored against the pass marks before it is called supported. The no-external-AI-API test is then narrowed to that one adapter, off by default and never used by the gate. | Decided |
| D3 | Annotators | **Decided 2026-12-05** (Claude, delegated). Annotator 1 is Claude. Annotator 2 is Codex, working blind to annotator 1's labels. The owner adjudicates disagreements, or spot-checks them when unavailable. Reports must say these are AI annotators. Agreement figures are AI–AI agreement, not human reliability. An independent human annotator remains desirable before any external accuracy claim. | Decided |
| D4 | Held-out round 1 domains | **Decided 2026-12-05** (Claude, delegated). Six domains: AI governance (organisational AI policies, frameworks, model or system cards); public-service decision and appeal procedures; consumer finance and complaints; health and care governance; employment and workplace policy; privacy notices. Several jurisdictions, English only in round 1. About 60 passage–component judgments, balanced across stated, withheld, mixed and not stated. | Decided |
| D5 | "Not stated" wording in coverage records | **Approved for coverage records 2026-12-05** (Claude, delegated), with the boundary sentence unchanged. It appears in LAIF's main reports only after a held-out round shows "not stated" precision ≥ 0.95. | Decided |
| D6 | Annotator 2 for held-out round 1 | **Decided 2026-12-06 by the owner** ("progress without Codex"). Annotator 2 becomes a fresh Claude session that never sees annotator 1's labels and does not build the reader. Reports must say both annotators are Claude sessions, so agreement is same-model AI–AI agreement and weaker evidence than a cross-model or human check. | Decided |

## Known risks

- **Model size.** A local model that performs well may need workstation
  hardware. P5 must test a laptop-sized model honestly.
- **Determinism.** Model output can differ across runtimes and hardware even
  with seed 0 and temperature 0. Reading records, not reruns, are the source
  of reproducibility.
- **Packet exposure.** Packets A–E are now development material. Any score on
  them is not held-out evidence.
- **Unreachable source.** One packet C source (Services Australia) was
  unreachable from the cloud environment on 30 November.

## Handoff log

30 December 2026 · Claude (PC session, by owner instruction) · claude/basalt-012-20261230. Moves the PC reader from Basalt 0.11.0 to 0.12.0. [Paired check](../research/basalt-012-20261230/README.md) on 248 disclosed rows: 225 against 227 correct, 14/181 against 15/185 wrong firm, ten labels changed. Saved 0.11.0 readings still open. No reader, scorer, threshold, Site or sealed-round change. Codex keeps the lead. Freeze the engine with the reader before qualification. Not done: the private Site companion on the PC still uses 0.11.0, so keep that folder.

30 December · Codex · codex/scope-follow. [Power and scope](../research/scope-follow/README.md). Five local methods and a directional combination tested. Better citation coverage did not satisfy qualification. The PC comparison is optional research, the Site and default are unchanged. W04 and W08 remain open.

30 December · Codex · codex/authority-30. [Recorded results](../research/authority-30/README.md). The decision-first development reader recovered two mixed cases on the final twelve but introduced a scrutiny error. No promotion. Verified offline pages for 248 records and two saved Site selections. The 28 excerpts are now disclosed development material. No Site change.

28 December · Codex · codex/inspection-acceptance-28. #265 and #266 merged. [Private v65 checked live](../verification/CURRENT.md), including both export formats on PC. The next research task is an actor and target brief shared with independent reviewers. D3 adjudication still belongs to Mick. No qualification run.

28 December · Codex · codex/reasoning-release-28b. After #265, a live long document check exposed an embedded list cut at a comma. The v2 inspection format retains the whole pre-modal qualification with a caution. The verifier still reconstructs v1. Follow release PR for the live recheck. No change to automated assessment or qualification.

28 December 2026 · Codex · codex/reasoning-28b. Replayed 248 receipts and 105 fresh model outputs across disclosed and transfer work. [Stage losses](../research/attrition-28b/README.md) and [retrieval](../research/semantic-candidates-28b/README.md). Optional PC and browser navigation only. #265 merged as 622dd30. The v63 and v64 live exports reconstructed. Default and qualification unchanged. Independent adjudication remains open.

28 December 2026 · Codex · #264 on codex/review-ingestion-20261228. [EU and DTA live exports verified](../verification/CURRENT.md). #263 merged, owner-only v62 deployed. The optional PC reviewer now selects local readers directly to avoid mistaking unavailable optional converters for source defects. Six PDFs and two Word files read, unread page and omitted content checks retained. No change to the assessment runner. Reader accuracy and owner adjudication remain open.

28 December 2026 · Codex · #263 on codex/document-reasoning-20261228. Optional provision review and receipt replay. Two new 12-passage tests. Exact actor matching lost 29 correct mixed readings. Compact inference failed. Neither promoted. Full gate, merge and private Site acceptance tracked separately.

28 December · Codex · #261 merged. Closed #248 without removing its branch. Offline context follow-up on codex/inspect-citation-context-20261228. On 184 decisive development rows, 115 have the required text available around an otherwise correct reading, including 78 with complete original citations. Context never changes a decision. Keep the new sealed set closed to reader builders.

28 December · Codex · Swift comparison and replay branch. [Results](../research/swift-paired-20261228/RESULTS.md) separate exact decisions, complete evidence, deferrals and reference sensitivity. #260 verified live on private Site v61. New PC evidence view preserves linked context and restores a truncated operation. No change to the production reader, formal checks or thresholds. Do not spend the new sealed set until development results justify qualification.

28 December · Codex · Verified #259 on real DTA and EU exports. Site v60 completed 2,559 windows and reused results without keeping a model loaded. Extending the provision index and question retrieval. Paired Swift run continues separately. Fresh round sealed, unscored.

28 December · Codex · Audited all seven retained sources. The retrieval index covers all matching locations with a short ranked display and separate following context. Report generation and PC/browser integration are under release verification. The paired comparison is running against a93c8eb. No fresh labels opened.

28 December · Codex · Evidence-first report wording approved. The new search ranks questions across the full extracted document. Legacy diagnostic output is retained. Only retrieval combines wrapped prose, avoiding new credits from combined text. Paired development measurements are separate.

28 December 2026 · Codex resumed lead. Combined approved #156, #249, #250 and #251 after #256. #248 remains separate pending Swift qualification. No change to the default reader or D1 marks.

28 December 2026 · Claude (cloud session, lead by owner instruction) · branch `claude/consolidate-20261228`. Merged the PC branch (#254) with #239 and #246 onto main, closed superseded drafts and rewrote the current state and next actions above. No scoring, detector, report or Site change. No model was run and no sealed labels were opened. A Windows-only false refusal of model files was fixed (`claude/windows-file-stamp`) and the full Windows gate passed. The PC checkout is on main. Nineteen older local branches on the PC hold a few commits that were never pushed. They were left alone and need sorting. Nothing else is half-done. Next: compare #248 with the current default on Swift.

28 December 2026 · Claude (PC session, lead by owner instruction) · branch `claude/swift-honesty-20261228`, stacked on #254. First accuracy measurement on Swift: `checked-linked-operations` 227/248 on disclosed rounds 3, 4, 5 and 9, with 15/185 wrong firm; `standard` 149/248 with 35/131. New Swift readings now default to the checked reader; other routes are unchanged and earlier captures stay verifiable. Honesty test: LAIF's text with a short checklist cut confident wrong answers on obscure facts from 28.9% to 17.8%; standard and abliterated Swift did not differ measurably. D1 is still not met and no held-out labels were opened. [Study](../research/swift-honesty-20261228/README.md). Next: a fresh sealed packet for the new default, then the remaining wrong mixed and governing-body (G.1) findings.

27 December 2026 · Codex · PC branch codex/laif-swift-pc-20261227. Standard Swift Qwen4 NVFP4 with managed Basalt replaces the live workstation GGUF default. See LOCAL_SETUP.md. A synthetic revision-power smoke reading captured both parties with exact evidence. No accuracy qualification, score change or holdout access. Prior model comparisons remain historical. Roll back the workstation branch to b119d42 only while its GGUF is retained. Codex owns CLI, private companion and shutdown verification in .local-evidence/swift-20261227.

12 December 2026, Codex. The owner selected the isolated Qwen4 35B as the workstation base and requested retirement of the 27B weights. The live CLI defaults now select the pinned 35B preset with low thinking. Historical offline records retain their original model identities. The earlier blind qualification remains a failed accuracy result. Workstation route acceptance and model retirement are tracked separately.

12 December 2026, Codex. Round 9 rejected 35B replacement. The final linked reading scored 43/60 versus the 27B's 48/60 despite recovering 8/10 mixed readings. The next research revision rechecks changed readings against their actual source operations, keeps an anchor from each discovered direction and distinguishes a condition on delivery from an express release from an accommodation. It reached 54/60 on disclosed round 9, including 47/50 decisive and 8/10 mixed, with seven wrong firm judgments. The 60 disclosed predictions replayed. A fresh independent diagnostic is pending. The 27B remains the PC default.

12 December 2026, Codex. Assembled a local integration of the frozen optional reader and current main. The 27B plain preset and standard route remain the PC defaults. This preserves the ordinary numbered reader and its earlier exact replay path, the Windows report path fix and the recorded assessments. The archived experimental linked Word control replayed byte for byte from revision `adb1847`. Reuse that revision for the archived fingerprint. Promotion still depends on the independent paired qualification and live checks of the final package.

12 December 2026, Codex. [Round 9 replacement qualification](QWEN4_REPLACEMENT.md#round-9-replacement-qualification) scored the sealed 60-judgment pair once. The 35B obtained 43/60 against 48/60 for the 27B. Both missed recall, wrong-firm and not-stated precision. The 35B recovered both effects in 8/10 mixed cases against 6/10. The 35B's prior matched pass scored 49/60 before the final linked checks. Reconcile disputed effects against the operative function and scope before changing a prior reading. The integrated build retained the 27B default, reproduced the full paired predictions, and verified both live test controls and the native Word replay. No model promotion.

12 December 2026, Codex. Preparing a broader replacement qualification with separately sealed source judgments. The linked reader now checks whether overlapping contrary words actually release the verified operation or require it under a different route or timing. The research comparison keeps the installed 27B baseline, the candidate's isolated 35B preset, and the adopted D1 thresholds. Workstation promotion awaits the paired results and integrated acceptance.

12 December 2026, Codex. The linked reader now recognises a mandatory test of the operational path when it uses a marked signal or replaces scheduled exercises. The short A.2.1 packet produced four correct decisive judgments out of five for the 35B versus one for the 27B. Overlapping citations still caused the candidate to hold an explicit steering-drill test for review. The 27B remains the workstation default.

11 December 2026, Codex. Fixed two disclosed misses and verified the exact follow-up on seven new judgments. The 35B produced no wrong firm findings in five attempts. Both models missed one live-path emergency broadcast test requirement. The short run does not supersede the prior replacement results. The 27B remains the default.

11 December 2026, Codex. The follow-up search recovered two missed exclusions on an eight-judgment blind diagnostic. The 35B still missed one exception and sent one waiver for review. The staged default package passed the full Windows gate, and live Word consultation selected the 35B without model flags, recovered both directions, and replayed exactly. The 27B remains the default.

11 December 2026, Codex. The independently scored linked 35B beat the checked 27B by four on round 5 and missed one more mixed case. It failed the recall, wrong-firm and not-stated precision gates. Both readers replayed all 71 records. Removed the omitted-side search bypass after the study, ran focused regression tests and left that change unqualified. The 35B model was unloaded for the owner's use of the workstation GPU.

11 December 2026, Codex. Separated source discovery by effect, preserved exact offsets when a publisher concatenates numbered provisions, and allowed the independent verifier to link original source clauses to a claim. An incomplete scope check is marked for review. The next paired reserve remains sealed.

11 December 2026, Codex. The independent round 4 produced 51/57 exact matches for the matched-provisions 35B and 50/57 for the checked 27B. The 35B made three wrong firm judgments and omitted two mixed exclusions. It also lost six grounded findings relative to the 27B. Both miss D1. A separate 71-judgment reference is sealed for the next candidate.

11 December 2026, Codex. Added separate source evidence for grants and exclusions, exact source recovery for equivalent quotation typography, and checks that distinguish a rule's effect from its grammatical polarity. The paired runner now binds the independent intake hash and requires a replayed prediction for every frozen row. The matched-provisions profile is optional.

11 December 2026, Codex. Tested a general extra source-quote check after round 2. It reduced the number of wrong firm decisions by discarding too many correct findings and matched 36/60, so it was excluded. A separate blind classification of the cited operation for seven scope-sensitive components matched 50/60 on the same disclosed material. It preserved the 11/12 result on synthetic multilingual controls. Five wrong firm decisions and ten missed decisive findings remain. A fresh blind packet is required for any promotion claim.

11 December 2026, Codex. Froze the D1-qualified source-effects candidate before inference. Recovered five original source snapshots from public archives and reproduced the exact input seal for all 60 passages. All model receipts replayed offline. The separately run scorer returned 43/60 exact and 14/50 wrong firm decisions. Eleven of the 14 wrong firm decisions were already present before added discovery. A fixed profile must pass on a new blind packet before release promotion.

11 December 2026, Codex. The source-effects reader tests missed evidence independently, keeps list introductions with their objects, and distinguishes separate exclusions from general rules and their exceptions. New passage receipts and native-document reports verify independently of the server. All 113 development and English transfer predictions replayed exactly. The candidate meets D1 on the three development packets. The separate multilingual probe matched 11/12 synthetic cases, with one incorrect firm answer. The round 2 configuration must be pinned before generating or scoring predictions.

11 December 2026, Codex. Traced 14 development misses to individual reader stages. Nine occurred after the initial selection and proof, three began with no selected evidence, one unsupported initial positive was held for review, and one failed because a valid source number was repeated. Added source-anchored checking, one bounded recheck for explicit classification contradictions, source windows across narrow cuts and honest partial-PDF status for new document runs. Historical plans retain their recorded method. The second evaluation round stays sealed and the 35B default decision remains open.

11 December 2026, Codex. The bounded 35B source-case reader scored 18/18 on D, 11/11 on E and 24/24 on the transfer packet. It scored 46/60 on published round 1. Fresh mediator readings agreed with the corrected batch result. Source-fact validation, local failure replay and cache-isolated settings are in the [replacement record](QWEN4_REPLACEMENT.md#source-facts-and-bounded-local-reasoning).

11 December 2026, Codex. The dedicated text-only 35B preset and source-sealed scan and document commands passed the live workstation route checks. The 35B scored 76/89 on the published development questions and 24/24 on the separate transfer set. Repeat inference still differed on the mediator question. [Settings, differences and remaining work](QWEN4_REPLACEMENT.md#dedicated-preset-and-workstation-trial).

11 December 2026, Codex. Evaluated the 35B checked scope profile and saved the
source-sealed comparison. Follow the [replacement record](QWEN4_REPLACEMENT.md)
for release dependencies across the PC reader routes and the still-sealed
second evaluation round.

11 December 2026, Codex. PDF consult coverage now distinguishes a blank page from a page with a visible drawing and no extractable text. A model response citing page 1 retains its exact quotation and location in both cases. The report marks scope incomplete and withholds the document-level finding for the drawing case. Offline replay reproduced both new reports and an earlier-format report. No OCR was run.

11 December 2026, Codex. A live 35B test showed that cell positions alone did not establish the reading of a regular Word matrix. Supplying the row–column relationships and their source items let the reader distinguish two tables with identical flattened text. It found the permission when it was under licence reversal and left it unresolved under a different action. The reports replayed byte for byte. Rendered interpretation of merged cells remains open.
17 December 2026 · Codex · `codex/standard-functional-evidence-20261217`. [Standard provision review](../verification/STANDARD_PROVISION_REVIEW.md) adds source-bound questions and quotation context without model inference. Native and WebAssembly review outputs agreed across 12 public excerpts. Three NZ targets remain inspection-only. Development coverage is broad and gives no accuracy guarantee. Awaiting human review. No reader promotion or held-out scoring.

11 December 2026, Codex. [Qwen4 thinking comparison](LLAMA_CPP_ACCEPTANCE.md#qwen4-with-thinking-enabled). With the same checked research reader, Qwen4 at low effort improved from 65/89 to 77/89 with 8/59 wrong firm. The pinned 27B scored 80/89 with 6/60 wrong firm. Low thinking is the strongest measured 35B research option across the three sets. The PC default remains the 27B.

11 December 2026, Codex. The 35B numbered passage reader scored 59/89 on the three previously exposed English development sets. The research checked reader scored 80/89 on the 27B and 65/89 on the 35B in matched llama.cpp runs. Both checked readers scored 10/11 on the separate US Code questions. Every new prediction file replayed exactly. [Per-packet results, evidence requirements and unresolved errors](LLAMA_CPP_ACCEPTANCE.md#installed-35b-as-an-optional-passage-reader).

11 December 2026, Codex. The one-passage command accepts the optional numbered profile and preserves source lines, offsets and historical replay.

11 December 2026, Codex. The optional sentence reader now requests at most eight choices in each direction. Historical v5 records for 11 questions on each of the two models replayed byte for byte, including the two recorded 35B failures.

11 December 2026, Codex. The default PC reader and acceptance command now select the pinned plain preset. With no model override, all eleven predictions reproduced the prior plain run byte for byte. The two wording differences from the Ollama archive remain E02 and E11.

10–11 December 2026, Codex. [Runtime migration measurements](LLAMA_CPP_ACCEPTANCE.md) document the physical Windows run, comparison against the original sealed predictions and the limits of the packet. The second evaluation round remains sealed.

10 December 2026, Codex, #215. The PC can trace a selected list item to its
actor and resolve unique incorporated subsections. Distinct exact clauses
can support opposite effects in one sentence. D passed with the two-step
reader. Its 43/60 on round one ruled it out for release. Source-proof checks and targeted governing-context experiments are in #215.

10 December 2026, Codex. Offline PC review traced “this section” in the NHS
DTAC source at extracted line 152 to lines 150–169. On the EU AI Act extract
at line 3009 and Australia's responsible-use policy extract at line 342, the
outline left the section boundary unresolved. These checks concern source
navigation. Reader predictions and D1 qualification remain with draft #215.

10 December 2026, Codex. The whole-document PC command now retries eligible
quotation failures at up to two successively smaller scopes. Repeating a partial recovery
resumes the missing smaller ranges. Offline replay verifies the source,
the original failed attempt and the earlier accepted receipts. On the exam
review source, the original run left 4,574 of 7,280 extracted bytes unread.
Two rounds of subdivision reduced that to 2,004 bytes. Two ranges still
failed the quotation check. A separate 2,200-byte plan covered the same
source in four verified passages. Both results replayed exactly. Interpretation
accuracy remains with draft #215.

10 December 2026, Codex. Source-bound windowing covers flattened documents
and preserves original offsets in partial scans, resumed scans and offline
review. Semantic qualification remains with draft #215.

10 December 2026, Codex. PC review displays verified surrounding source for
saved opinions. The research branch continues to address wrong firm readings.

| Date | Agent | Change | Half-done | Branch @ commit |
|---|---|---|---|---|
| 2026-11-30 | Claude | Held-out replay of three revisions on packets A, C, D, E | — | `claude/provision-reader-heldout` @ `ed3ec14` |
| 2026-12-01 | Claude | Plan and progress files; entry-doc links | — | `claude/provision-reader-heldout` (this commit) |
| 2026-12-05 | Claude | Caught up on Codex work (#165, #177, #178, #180, #181 merged; #182 open); updated phase table | Tracker still not on main | `claude/provision-reader-heldout` (this commit) |
| 2026-12-05 | Claude | Took over; plan, tracker and held-out replay moved to main in a docs-only PR | Next: P3 backend interface | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Common reader scorer and importer, tests, EVALUATION.md | Next: P3 backend interface | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Model backend interface (Ollama, OpenAI-compatible, replay, sealed records) for the single-passage reader | Scan and #182 still Ollama-only | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Merged #184 (scorer) and #185 (backend interface); wrote scan-migration notes | Scan migration not started; notes under Next actions | main @ `d68535d` |
| 2026-12-05 | Claude | D2 recorded (local default, bring-your-own cloud AI later); scan, review and checkpoint moved onto the backend layer | #182 session still Ollama-only | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Merged #187 (scan on backend layer); checked #182 against main (clean merge, tests pass) | #182 awaits owner review; next model-free step is the per-component coverage record (P2) | main @ `3dcf239` |
| 2026-12-05 | Claude | Merged #182 after full gate (907 OK); consult sessions run through local servers | Next: per-component coverage record (P2) | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Merged #189 (consult via local servers); added coverage record from scans | Consult coverage record; owner sign-off on NOT_STATED wording | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Merged #190 (coverage record); added one-command benchmark and PC runbook | Real-model benchmark must run on the PC | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Decided D1, D3, D4, D5 under owner delegation; adopted pass marks | PC run blocked: no LAIF Remote Control folder | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | PC job saved as `PC_TASK.md`. The cloud session cannot start PC sessions: the trust approval from the desktop app was not recorded, twice ('elevate_not_confirmed'). The bridge environment `GOBBOSPC:Z:\LAIF` exists and is active. | PC benchmark not yet run | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude (PC session) | PC benchmark: D and E × standard and scope-focused on `qwen3.8:27b-q8_0` (digest `8f5fb6b7`). All four runs fail the D1 marks. Result JSON is in `docs/research/reader-benchmark-20261205/`. D standard replay was byte-identical. | Laptop-sized model not run, because no local server was serving one | `claude/pc-benchmark-20261205` |
| 2026-12-05 | Claude | Merged PC round 1 (#194); error analysis; added `directed` reading profile; PC_TASK round 2 request | Needs PC round 2 run | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Started the separate held-out annotator session; added the 24-component coverage summary | Waiting on PC round 2 and the annotator session | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Held-out round 1 annotator-1 packet built and sealed (`docs/research/heldout-round-1/`); scorer accepts it with every row unavailable | Codex blind annotation (annotator 2), then owner adjudication, then scoring | `claude/heldout-round-1` |
| 2026-12-05 | Claude (annotator session) | Merged main into `claude/heldout-round-1`; added `combine_labels.py` (blind check, combine, adjudication) and the annotator-2 brief | Codex annotation, adjudication, reader freeze, scoring | `claude/heldout-round-1` |
| 2026-12-06 | Claude (annotator 2 session) | annotator 2 (Claude, blind) labelled 60 rows (`docs/research/heldout-round-1/annotator-2.jsonl`, 60 labels valid). Normalized text matched the receipt for 27/27 sources; raw page bytes matched for 8/27 | Owner adjudication, reader freeze, scoring | `claude/heldout-round-1-annotator-2` |
| 2026-12-06 | Claude (adjudicator session, delegated under D6) | Adjudicated 6 disagreements (3 to annotator 1, 3 to annotator 2, 0 third label); pre-adjudication AI–AI agreement 54/60 (0.90), Cohen's kappa 0.8578, same-model, not human reliability. Adjudicated packet sealed (`seal-adjudicated.json`, sha256 0c6b2ba7…afe6). Normalized text matched for 27/27 sources. Full local gate (`--full --base-ref origin/main`) PASS, 923 tests, after unshallowing the clone (a shallow clone fails one historical-comparison test) | Reader freeze, single scoring run | `claude/heldout-round-1-adjudication` |
| 2026-12-06 | Claude (reader builder, blind to round-1 labels) | Froze the round-1 reader configuration (`docs/research/heldout-round-1-freeze/`); added the keyword-rules baseline adapter and `laif_reader_benchmark.py --no-score`, tested on synthetic rows and dev packets D/E only (D rules labels match the committed replay 18/18); PC_TASK current request is now the held-out scoring run | Held-out scoring run on the PC; no reader was run on held-out passages | `claude/heldout-r1-freeze` |
| 2026-12-06 | Claude (annotator session) | PC scoring stopped at step 3: legislation.gov.uk moved the date banner on `uk_cca_s157` (section 157 unchanged). Added `retrieve.py --keep-changed` and `materialize_inputs.py --allow-source-drift` (passages must match their sealed hashes byte for byte; output must equal the sealed texts hash), re-sealed `seal.json` with an amendment record, updated PC_TASK step 3. Packet digests, labels and freeze unchanged | PC rerun from step 1 | `claude/heldout-r1-source-drift` |
| 2026-12-06 | Claude (PC session) | Held-out round 1 scored once (rules baseline, `directed`, `standard`). All fail D1. Primary `directed`: 32/60 exact, recall 0.40, wrong firm 0.26, not-stated precision 0.41. Results, per-stratum tables and file hashes in `docs/research/heldout-round-1-results/`. `uk_cca_s157` drifted (banner date) and all 4 passages verified. | Error analysis on the now-development packet; new held-out round needed for any later claim. PC round 2 (D/E directed) is on unmerged `claude/pc-benchmark-20261206` | `claude/heldout-r1-scoring` |
| 2026-12-06 | Claude (annotator session) | Verified the round 1 scoring against the adjudicated packet (figures recomputed from per-row results, all match); added generated `LABEL_SENSITIVITY.md`: all readers fail the same marks on the 54 rows where both annotators agreed, but half of model-directed's wrong firm answers are on adjudicated borderline rows | Round 1 is development material; next held-out claim needs a new sealed round | `claude/heldout-r1-scoring-review` |
| 2026-12-06 | Claude (annotation session) | Network opened by the owner; built and sealed held-out round 2 (`docs/research/heldout-round-2/`): 60 judgments, 36 new sources, Canada/Ontario/Ireland/NZ/UK/Scotland/US/company policies; scorer accepts it. Annotator 1 had seen round 1 results (disclosed) | Blind annotator 2, adjudication, freeze, scoring | `claude/heldout-round-2` |
| 2026-12-06 | Claude (annotator 2, blind) | Annotator 2 (Claude, blind) labelled 60 round 2 rows (`docs/research/heldout-round-2/annotator-2.jsonl`, offsets and hashes only). All 36 sources matched on normalized text (20 with raw-byte drift); materialized inputs hash equals `seal.json`. No reader, model or keyword rule run; packet labels not opened | Adjudication by a separate session, then freeze and scoring | `claude/heldout-round-2-annotator-2` |
| 2026-12-06 | Claude (reader v2 builder; round 2 labels not opened) | Step 1: error analysis of round 1 (all three readers) and packets D/E, every miss classified | Step 2 profile, step 3 cloud backend | `claude/reader-v2` |
| 2026-12-06 | Claude (reader v2 builder; round 2 labels not opened) | Step 2: `decomposed` profile, tests with a stub server and replay | Step 3 cloud backend; no real model run yet | `claude/reader-v2` |
| 2026-12-06 | Claude (reader v2 builder; round 2 labels not opened) | Step 3: opt-in cloud backend, guard test narrowed to the adapter | Step 4 needs a key (environment variable) or the PC | `claude/reader-v2` |
| 2026-12-06 | Claude (reader v2 builder; round 2 labels not opened) | Step 4 prepared: dev runner, PC_TASK request; no real model run (no key here, no local model) | Needs a key in the environment or the PC run; then iterate on dev, then freeze | `claude/reader-v2` |
| 2026-12-06 | Claude (reader v2 builder; round 2 labels not opened) | Owner declined API charges (relayed note): hosted route dropped; added `sentences` profile for local models; PC_TASK runs both profiles | PC run of `sentences` and `decomposed` | `claude/reader-v2` |
| 2026-12-06 | Claude (PC session; round 2 not opened) | Reader v2 step 4 run on the PC: `decomposed` on r1, D and E with `qwen3.8:27b-q8_0` (digest `8f5fb6b7`, Ollama 0.40.19, started with `ollama serve`). r1 42/60 exact, wrong firm 15/48; D 14/18, wrong firm 4/15; E 9/11, wrong firm 2/7. All fail D1. Replay byte-identical. Result JSON is in `docs/research/reader-v2-dev/decomposed-qwen27b/` | Reduce wrong firm answers on dev material before step 5 freeze. **The full gate fails on Windows: 1 of 946 tests.** `test_cloud_backend` writes `live.jsonl` with `write_text` (CRLF) while replay writes LF. This test-only bug arrived with #210 and is not fixed here, because the task forbids code changes. | `claude/reader-v2-dev-pc` |
| 2026-12-07 | Claude (PC session; round 2 not opened) | Reader v2 step 4 finished on the PC. `sentences` on r1, D and E with `qwen3.8:27b-q8_0`: r1 46/60, wrong firm 9/40; D 16/18; E 10/11. All fail D1, but it is ahead of `decomposed` everywhere. Merged main (#212) into this branch, moved both runs to `docs/research/reader-v2-dev/<run>/<packet>-result.json` with one README and a row-level comparison. All replays byte-identical, including `decomposed` on post-#212 code. Full gate 950 tests, 1 Windows-only failure (#210 test CRLF), not fixed (no code changes) | Next design iteration on the rows both profiles miss; fix the #210 test line endings; step 5 not reached | `claude/reader-v2-dev-pc` |
| 2026-12-08 | Claude (PC session; round 2 not opened) | Development analysis of step 4 (`docs/research/reader-v2-dev/ANALYSIS.md`, generated). Round 1 label sensitivity: 5 of `sentences`' 9 wrong firm answers are on the 6 contested rows; on the 54 agreed rows it gives 4 wrong firm in 35 firm answers (D1 allows none at that size). Model-free re-derivation from sealed records under six tag-counting rules: none moves any packet near the marks, so the limit is segment choice, not counting. Codex checked: no activity since 2026-12-06 03:43 | Next design iteration should change what the model is asked or how a choice is checked; owner may wish to review whether the 2% wrong firm mark is attainable with same-model AI labels (D1 is the owner's decision) | `claude/reader-v2-dev-pc` |
| 2026-12-08 | Codex (PC session; round 2 unopened) | Reviewed and integrated the Windows fixture fix (#214) and Claude's step 4 evidence (#213). Tested `operative-evidence` and `operative-reviewed` on disclosed round 1, D and E with the existing local Qwen model. One-call wrong firm 7/44 on round 1, 1/11 on D and 0/7 on E. The second call did not reduce those counts. Source offsets and all six offline prediction replays verified. | Development profiles only. Scope and referent errors remain. The D1 prerequisite for the round 2 freeze is unmet. | `codex/reader-evidence-selection-20261208` |
| 2026-12-10 | Codex, PC | Draft #215 compared clause-level citations and the prior reader on 113 inputs each. All eight offline replays matched. Both solved eight of twelve complete synthetic pairs. Round 1 favoured the prior reader, 51/60 versus 48/60. | Context and object errors remain. No freeze or deployment. | codex/reader-evidence-selection-20261208 |

| 2026-12-10 | Codex, Windows | Bound claims to exact original evidence and exercised the checked PC workflow. On published R1 53/60 matched, with 5/42 wrong firm, on D 16/18 and on E 11/11. The set of 21 complete authored documents reached 21/21. Four original-source excerpt reads reproduced; one remains wrong. | Optional passage review and document integration have separate owners. No default deployment or round-2 score. | codex/reader-evidence-selection-20261208 |

| 2026-12-06 | Claude (adjudicator; wrote neither annotation, does not build the reader) | Adjudicated held-out round 2 under D6: 53/60 agreed (kappa 0.832, same-model AI-AI); 7 rows resolved 6 to annotator 1, 1 to annotator 2, 0 third labels; adjudicated packet `d2c25119…` sealed in `seal-adjudicated.json`; scorer accepts it. Texts re-materialized with source drift allowed; digest equals `seal.json` | Annotation session verifies and merges; then freeze reader v2 and score once | `claude/heldout-round-2-adjudication` |
| 2026-12-10 | Codex | Prepared the llama.cpp workstation migration and checked the historical freeze on `819009b`. The original round-1 packet and model manifest matched, three reader files had changed, and the installed legacy runtime version differed. | Verify the live server and paired readings before retiring the old service. Preserve both round-1 results and the round-2 blind. | `codex/llama-server-default` |
| 2026-12-10 | Codex | Replayed four archived standard-model requests and reopened the results against the original files. The CFPB § 1005.11 source review identified the § 1005.6 citation at characters [5603, 5611) and reported the missing heading. The flattened § 1002.9 file still lacks an enclosing outline. | Consult the cited edition before using any externally incorporated provision. This change supplies navigation only. | `codex/reader-incorporated-text-20261210` |
| 2026-12-10 | Codex | Stacked local runtime compatibility on #215. The 113 checked and 18 medium-thinking predictions matched their historical files exactly. The normal passage reader and offline review reproduced 51 original-source cases and the archived review verified four standard opinions. | Engineering compatibility only. No new quality score, model, release or freeze. | `codex/llama-research-compat` |
| 2026-12-16 | Codex | Verified the private Site v44 findings and downloaded DTA bundle. Tested a separate automatic rule correction on seven development inputs. | Review scope, lost paraphrases and the two withheld positive matches before promotion. | `codex/operating-limit-evidence` |
