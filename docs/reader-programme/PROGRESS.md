# Evidence reader programme: progress

Single source of truth for status. Design: [PLAN.md](PLAN.md).

## How to work on this (any agent or person)

1. Read this file, then PLAN.md, `CLAUDE.md` and `AGENTS.md`. Check open PRs
   and the branch below with `git fetch`.
2. Take the first unchecked item in "Next actions". Do one phase step per
   session. Keep commits small.
3. Before stopping, even mid-task, update this file:
   - the "Current state" lines;
   - tick or add items in "Next actions";
   - one line in the handoff log (date, agent, what changed, what is
     half-done, exact branch and commit).
4. Push. Never leave unpushed work: the next agent may be on another machine.
5. Never record a result you did not run. Write "not run" when that is the
   case.

Token economy:

- Read only the files a step names.
- Prefer focused tests during work and run the full gate once per phase exit.
- Do not paste large outputs into this file. Link to them instead.

## Current state

As of 2026-12-05. Main is at `42b3cdc`.

- **This tracker is not on main.** It lives on `claude/provision-reader-heldout`
  (provision-reader candidate `c1b7352` plus the held-out replay, PR #176
  draft). Codex has been working from main and has not seen it. Until a
  docs-only PR lands it on main, record Codex progress here by hand.
- **Phase status against PLAN section 6:**

| Phase | State | Evidence |
|---|---|---|
| P0 | Done | Held-out replay (#176); this plan |
| P1 Structure | Partly done on main | #177: heading and list-introduction chain for TXT/MD/DOCX/PDF quotations, as a review navigation tool. Unmarked clause captions, Word auto-numbering and visual PDF hierarchy are open. Not yet feeding the reader as L0. |
| P2 Candidates and coverage | Partly done in #182 (open) | `laif_llm_passages.py`, `laif_llm_remedy_index.py`: indexed source units, remedy/exclusion index. Remedy-focused; no per-component searched-coverage record yet. |
| P3 Reader interface and replay | Partly done | Released optional local reader (Ollama, `qwen3.8:27b-q8_0` pinned by digest). #182 adds `consult`/`consult-replay` with byte-identical offline replay of 12–15 report pairs. Local backend only; no hosted or generic OpenAI-compatible adapter. |
| P4 Verifier and result | Partly done in #182 (open) | Exact citation IDs, independent link verification, review holds. 1,026 quotation occurrences matched source. Results are opt-in PC consultation only and do not change released scoring. The status set from PLAN section 3 is not adopted. |
| P5 Model selection | Not started | Only one model has been tried (27B, workstation-class). |
| P6 Held-out round | Not started | Codex studies are small and internally adjudicated. #180: 20 fictional policies; released local reader 17/20 against rules 6/20, 2 wrong firm answers. #182: 11 internal cases, 5 matched, 6 held for review, 0 wrong firm. No dual annotation and no pass marks sealed in advance. |
| P7 Ship | Not started | — |

- **Main gaps against the goal:**
  - Review holds are frequent: 6 of 11 cases in #182.
  - Most work covers remedies (Q1.2) and a few components, not all twelve.
  - No laptop-sized model has been tested.
  - No independent held-out round has been run.
- **Gate:** Codex reports a full Windows gate on `17b0f6c` (#182), with 889
  tests passing and 2 skipped. This was not rerun here.

## Next actions

- [x] P0: Held-out replay of baseline, #151 and candidate
  ([report](../research/operative-proficiency-20261129/provision-reader/heldout/REPORT.md)).
- [x] P0: Plan and progress files.
- [ ] Owner: answer decisions D1–D4 below. Work can start before then, but P4
  and P6 cannot end without the answers.
- [ ] Owner: allow a docs-only PR so this plan and tracker reach main and Codex sees them.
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
| D2 | Default reader backend | Local (Ollama/OpenAI-compatible); hosted opt-in | Open |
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
