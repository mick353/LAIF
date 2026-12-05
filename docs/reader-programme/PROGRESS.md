# Evidence reader programme: progress

Single source of truth for status. Design: [PLAN.md](PLAN.md).

## How to work on this (Claude, Codex or a person)

Claude and Codex alternate on this programme, depending on usage limits. This
file is the handoff. It lives on main so that every session sees it.

1. Read this file, then PLAN.md, `CLAUDE.md` and `AGENTS.md`. Fetch main and
   check the open PRs listed under "Current state".
2. Take the first unchecked item in "Next actions". Branch from current main,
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

## Current state

As of 2026-12-05. Main is at `d68535d`. #183, #184 and #185 are merged.

- **Active agent:** Claude, from 2026-12-05, until handed back.
- **Open reader PRs:**
  - #182: local whole-document reader, Codex. Awaits owner semantic review.
  - #176: provision-reader rules, Claude draft. Not recommended for merge.
  - #179, #175, #151: research drafts.
- **Phase status against PLAN section 6:**

| Phase | State | Evidence |
|---|---|---|
| P0 | Done | Held-out replay (#176); this plan |
| P1 Structure | Partly done on main | #177: heading and list-introduction chain for TXT/MD/DOCX/PDF quotations, as a review navigation tool. Unmarked clause captions, Word auto-numbering and visual PDF hierarchy are open. Not yet feeding the reader as L0. |
| P2 Candidates and coverage | Partly done in #182 (open) | `laif_llm_passages.py`, `laif_llm_remedy_index.py`: indexed source units, remedy/exclusion index. Remedy-focused; no per-component searched-coverage record yet. |
| P3 Reader interface and replay | Partly done | Released optional local reader (Ollama, `qwen3.8:27b-q8_0` pinned by digest). #182 adds `consult`/`consult-replay` with byte-identical offline replay of 12–15 report pairs. Local backend only; no hosted or generic OpenAI-compatible adapter. |
| P3 backend interface | Done for the single-passage reader (#185) | `scripts/laif_model_backend.py`: Ollama (unchanged default path), any chat-completions server on this machine (llama.cpp, LM Studio, vLLM; loopback only), sealed reading records and replay. `laif_local_read.py --backend/--records`. Tested against a stub server only; no real non-Ollama model has been run. The scan tool and #182 still call Ollama directly. |
| P4 Verifier and result | Partly done in #182 (open) | Exact citation IDs, independent link verification, review holds. 1,026 quotation occurrences matched source. Results are opt-in PC consultation only and do not change released scoring. The status set from PLAN section 3 is not adopted. |
| P5 Model selection | Not started | Only one model has been tried (27B, workstation-class). |
| P6 Held-out round | Not started | Codex studies are small and internally adjudicated. #180: 20 fictional policies; released local reader 17/20 against rules 6/20, 2 wrong firm answers. #182: 11 internal cases, 5 matched, 6 held for review, 0 wrong firm. No dual annotation and no pass marks sealed in advance. |
| P6 tooling | Done (#184) | `scripts/laif_reader_eval.py` scores any reader against a sealed packet with pass marks, intervals, strata and annotator agreement ([guide](EVALUATION.md)). Reproduces the published D/E held-out counts exactly. |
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

## Next actions

- [x] P0: Held-out replay of baseline, #151 and candidate
  ([report](../research/operative-proficiency-20261129/provision-reader/heldout/REPORT.md)).
- [x] P0: Plan and progress files.
- [ ] Owner: answer decisions D1–D4 below. Work can start before then, but P4
  and P6 cannot end without the answers.
- [x] Put the plan and tracker on main (#183).
- [x] P6 tooling: common scorer with sealed pass marks (`laif_reader_eval.py`).
- [x] P3: backend interface and replay for `laif_local_read.py`.
- [ ] **Next step.** Move `laif_scan_local_readings.py` onto `laif_model_backend`. Notes from the 2026-12-05 inspection:
  - `scan()` calls `reader.assess(...)` per window. Switch it to `reader.assess_with_backend(...)` when a backend is given. Keep the Ollama path byte-identical, so existing scans and resume (#171) are unaffected.
  - `runtime_identity(port, model)` and the post-run identity check must use `backend.identity()`.
  - `verify_request()` recomputes the Ollama payload hash with `make_payload`. Backend readings record `request_sha256` over `{system, prompt, schema}`, so add a matching branch keyed on `method["backend"]`.
  - `verify_receipt()` compares `runtime` and `version`. Backend receipts carry these, but `version` is `None` for local servers, so check that `None` round-trips.
  - `scripts/laif_review_local_scan.py::verify` and `laif_scan_checkpoint.py` replay checks need the same branch.
  - Tests: extend `tests/test_scan_local_readings.py` with a stub server (see `tests/test_model_backend.py::StubServer`), plus a record/replay round trip of a two-window scan.
- [ ] Then: the #182 session (`laif_llm_session.py`, on the `codex/whole-document-evidence-reader` branch) calls Ollama through `reader.request`. Route its `_request` and generation through a backend after #182 is reviewed or merged.
- [ ] PC: run one real reading through `--backend server` (llama.cpp or LM Studio) and record the result here.
- [ ] P6 prep: assemble held-out round 1 sources and annotator-1 labels. Seal them before any run, and leave the second-annotator slot open (D3).
- [ ] PC (needs the model): score #182 and the released local reader on the development pool with `laif_reader_eval.py`, after converting their outputs.
- [ ] Semantic review of #182 at `17b0f6c` (owner). It is the closest existing implementation of L2/L3.
- [ ] P1: Inventory what `document_units.py`, `source_spans.py` and
  `provision_reader.py` already provide for structure (lists, lead-ins,
  headings), and write the L0 data model (`laif_engine/structure.py`
  proposal) in PLAN.md section 3 before coding.
- [ ] P1: Implement the section tree for TXT, with tests on packets A–E
  development inputs. Then DOCX, then PDF.
- [ ] P2–P8: see PLAN.md section 6.

## Decisions

| ID | Question | Recommendation | Status |
|---|---|---|---|
| D1 | Pass marks (PLAN §4) | As proposed | Open |
| D2 | Default reader backend | Local (Ollama or a local chat-completions server). A hosted option would break an existing repository invariant: `test_phase_3z_no_external_ai_api_network_patterns_added` forbids external AI API code. It needs an explicit owner decision before anyone adds it. | Open |
| D3 | Second annotator source | Owner to name | Open |
| D4 | Domains for held-out round 1 | AI governance, public administration, finance/consumer, health, organisational policy | Open |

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

| Date | Agent | Change | Half-done | Branch @ commit |
|---|---|---|---|---|
| 2026-11-30 | Claude | Held-out replay of three revisions on packets A, C, D, E | — | `claude/provision-reader-heldout` @ `ed3ec14` |
| 2026-12-01 | Claude | Plan and progress files; entry-doc links | — | `claude/provision-reader-heldout` (this commit) |
| 2026-12-05 | Claude | Caught up on Codex work (#165, #177, #178, #180, #181 merged; #182 open); updated phase table | Tracker still not on main | `claude/provision-reader-heldout` (this commit) |
| 2026-12-05 | Claude | Took over; plan, tracker and held-out replay moved to main in a docs-only PR | Next: P3 backend interface | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Common reader scorer and importer, tests, EVALUATION.md | Next: P3 backend interface | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Model backend interface (Ollama, OpenAI-compatible, replay, sealed records) for the single-passage reader | Scan and #182 still Ollama-only | `claude/provision-reader-heldout` |
| 2026-12-05 | Claude | Merged #184 (scorer) and #185 (backend interface); wrote scan-migration notes | Scan migration not started; notes under Next actions | main @ `d68535d` |
