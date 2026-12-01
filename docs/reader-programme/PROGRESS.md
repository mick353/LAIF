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

- **Working branch:** `claude/provision-reader-heldout`. It is based on
  candidate `c1b7352` and is not merged. Main is at `bc4b2be`.
- **Phase:** P0 complete. P1 not started.
- **Detector code changed by this programme:** none yet.
- **Last gate on this branch:** quick gate (`scripts/laif_verify.py`) passed 2026-12-01, documentation-only change; full gate not run.

## Next actions

- [x] P0: Held-out replay of baseline, #151 and candidate
  ([report](../research/operative-proficiency-20261129/provision-reader/heldout/REPORT.md)).
- [x] P0: Plan and progress files.
- [ ] Owner: answer decisions D1–D4 below. Work can start before then, but P4
  and P6 cannot end without the answers.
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
