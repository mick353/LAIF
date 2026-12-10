# Evidence reader programme: plan

Status: proposed design, 1 December 2026. Nothing here is implemented or
validated yet. Progress, the next action and the handoff log live in
[PROGRESS.md](PROGRESS.md). Any agent (Claude, Codex) or person picking this up
should read both, then `CLAUDE.md`/`AGENTS.md`, before changing anything.

## 1. Goal

When given any governance document, LAIF should do two things for each of the
twelve components:

- report what the document actually establishes, excludes or qualifies;
- quote the exact evidence, naming the actor, the conditions and the
  exceptions.

When the document is silent, LAIF should say so, together with an auditable
record of where it looked.

Requirements:

- It must work on documents nobody has seen before.
- It must ship from GitHub to an ordinary user.
- Every result must be reproducible byte for byte.

Fixed boundaries (from `CLAUDE.md`, not negotiable here):

- Outputs are provisional documentary review, not certification, legal advice
  or model-safety testing.
- A missing statement is never treated as a breach.
- Authored reasoning stays separate from automatic output.

## 2. Why the current approach cannot get there

The held-out replay
([report](../research/operative-proficiency-20261129/provision-reader/heldout/REPORT.md))
showed three problems:

- **Keyword rules do not transfer.** They do not transfer to new wording. The
  provision reader scored 2/11 to 11/21 across held-out packets and made 9
  wrong directional calls on packets D and E.
- **The document gate blocks most short passages.** It withholds them before
  any reading happens.
- **Tuning on known passages inflates scores.** Draft #151's high scores came
  from passages it had been tuned on.

The only method that did clearly better on unseen text was the local
language-model reader on packet D: 12/18, against 6/18 for both rule versions.
That was one small sample.

## 3. Chosen method: evidence-first reading with deterministic verification

Five layers. Only layer 2 is non-deterministic, and its output is sealed and
replayed, so reports stay byte-identical.

| Layer | What it does | Deterministic | Builds on |
|---|---|---|---|
| L0 Structure | Text, Word or PDF becomes a section tree with headings, numbered items and their lead-ins, definitions, cross-references and stable character offsets. | Yes | `laif_engine/document_units.py`, `source_spans.py`, provision-reader list/scope logic |
| L1 Candidates | For each component, find every provision that could bear on it. Tuned for recall, never decides. Records the full searched coverage. | Yes | provision-reader cues (demoted to a retriever), `laif_scan_local_readings.py` windows |
| L2 Reader | A language model reads each candidate with its lead-in and cross-referenced context. It returns strict JSON: direction, exact quote offsets, actor, operator, conditions, exceptions and a short reason. | No (sealed) | `laif_local_read.py`, `laif_scan_local_readings.py` (local model server) |
| L3 Verifier | Rejects any claim whose quote is not byte-exact at its offsets. Checks the actor, operator and negation scope against the provision reader. Flags disagreement and nearby exceptions for review. | Yes | `provision_reader.py`, witness hashing in `laif_auto_criteria.py` |
| L4 Result | Gives each component one status: established, excluded, qualified/mixed, not stated (with its coverage record) or needs review. Each status links to its witnesses. The criterion and Integrity Layer logic is unchanged unless semantic review approves a change. | Yes | `scripts/laif_auto_criteria.py` output shape |

**What "not stated" means.** It is a positive finding with evidence: the
sections searched, the candidates rejected and why. "Needs review" is used only
when verified evidence genuinely conflicts. It is not a fallback for reader
failure. A reader failure is reported as a failure and the run is incomplete.

### Shipping

- **Core** (L0, L1, L3, L4 and replay): standard-library Python, as now.
  Installed by cloning the repository, with no model required.
- **Reader backends** share one interface and can be selected with `--backend`:
  1. **Local** is the default. The workstation uses llama.cpp's chat-completions
     API at `http://127.0.0.1:8080/v1`. Passages stay on the PC. A pinned
     run identifies the model by its listed ID and verified GGUF hash.
     Hardware profiles (laptop and workstation) are chosen by benchmark.
  2. **Bring your own cloud AI**: later and opt-in (owner decision D2,
     5 December 2026). It is added after the core reader works:
     - the user supplies their own key in an environment variable;
     - each run gives an explicit notice that the document leaves the machine;
     - every answer is sealed in a record;
     - each provider and model is scored before it is called supported.

     The no-external-AI-API test is narrowed to that one adapter.
  3. **Replay**: reads sealed reading records. It is used by tests, the
     release gate, report regeneration and anyone checking a published result.
     It needs no model.
- **Reading records.** One JSONL record per (document hash, component,
  candidate span, model digest, prompt hash, options). Records are sealed with
  SHA-256 and stored next to the outputs. The toolchain fingerprint covers the
  reader prompt, schema and verifier.
- **Missing reader.** If no reader is configured, the run says plainly that
  model reading was not performed. It never prints a silent "unresolved".
- **Site/Workspace.** Hosted runs reuse the same records, so browser results
  and Python results match.

### Why this design over the alternatives

- **More keyword rules:** already shown not to transfer.
- **Model only:** not auditable and not reproducible, and it invents evidence.
- **Fine-tuned custom model:** costly, needs a large labelled set first, and
  is hard to ship.

Evidence-first reading with deterministic verification combines a model's
ability to handle varied wording with the existing exact-evidence discipline.
The model choice can change later without changing anything else.

## 4. Evaluation programme

Scoring tool and packet format: [EVALUATION.md](EVALUATION.md).

Better development scores never count as proof.

- **Pools.**
  - Development pool: packets A, B, C, D and E (all now disclosed).
  - Held-out pool: new, sealed batches that no builder or agent has opened.
- **Annotation.** Two independent annotators label each passage without seeing
  each other's labels. Agreement before adjudication is reported. Labels cover
  direction, evidence span, actor and exceptions.
- **Pass marks.** Set and sealed before each held-out round. Proposed targets,
  for the owner to confirm:
  - Recall of stated provisions of at least 0.90.
  - Wrong directional assertions of no more than 2% of decisive answers.
  - Exact quotes in 100% of findings.
  - "Not stated" precision of at least 0.95.
  - Every figure reported with a 95% confidence interval, per domain.
- **Breadth.** Held-out batches are stratified across the domains in section 5,
  across document types (statute, regulation, guidance, policy, contract,
  model card, safety framework, service page), across jurisdictions and across
  file formats.
- **Replay.** Every round publishes decisions, hashes and scripts with no
  publisher text, using the same replay pattern as packets A to E.

## 5. Use cases that drive design and sampling

- **AI governance:**
  - EU AI Act, NIST AI RMF, ISO/IEC 42001.
  - Frontier safety frameworks, model and system cards.
  - Procurement terms.
- **Public administration:** decision review and appeals, benefits,
  immigration, licensing, complaints and ombudsman schemes.
- **Regulated sectors:**
  - Finance: adverse-action reasons, complaint handling.
  - Health: clinical governance, consent.
  - Also: employment, education, privacy notices and data protection.
- **Organisations:** internal policies, vendor and outsourcing contracts,
  ESG/assurance statements, standards conformity claims.
- **High-value tasks:**
  - due-diligence triage;
  - regulator or auditor pre-review;
  - gap analysis while drafting;
  - comparing versions and editions;
  - comparing a policy against a framework;
  - checking for redress and contestability across a portfolio of documents.

Not in scope: deciding legal compliance, judging how an organisation actually
operates, or testing model behaviour.

## 6. Phases and exit criteria

| Phase | Deliverable | Exit criterion |
|---|---|---|
| P0 Baseline record | Held-out replay of rules (done), this plan, progress file | Pushed and linked from the entry docs |
| P1 Structure (L0) | Section tree with list lead-ins, definitions and cross-references, for TXT/DOCX/PDF | Focused tests on packets A–E and the corpus; offsets round-trip byte-exact |
| P2 Candidates (L1) + coverage record | Recall-oriented retriever and per-component searched-coverage record | On the development pool, every labelled evidence span is among the candidates (recall reported) |
| P3 Reader interface + replay | Backend interface; local/hosted/replay adapters; reading-record schema and seal; prompt and JSON schema | Replay of a recorded run is byte-identical; reader failure surfaces as incomplete |
| P4 Verifier + result (L3/L4) | Exact-quote check, rule cross-check, review flags, new status set wired into `laif_auto_criteria` output | Semantic review approves the status mapping; full gate passes; reports regenerated twice, byte-identical |
| P5 Model selection | Benchmark of local laptop, local workstation and hosted models on the development pool | Default model and hardware profiles recorded with pinned digests |
| P6 Held-out round 1 | New sealed, dual-annotated batch across domains; pass marks sealed first | Scored once against the frozen release; published with intervals and errors |
| P7 Ship | Packaging, setup guide, Site/Workspace integration, user-facing wording | Published-behaviour checks; owner acceptance |
| P8 Ongoing | Each release triggers a new held-out round; older rounds join the development pool | — |

The gate before ending phases P1–P4 is
`python3 scripts/laif_verify.py --full --base-ref origin/main`.

## 7. Decisions needed from the owner

The open decisions, with their status, are tracked in
[PROGRESS.md](PROGRESS.md):

- Confirm the pass marks.
- (Decided D2: local by default; opt-in bring-your-own cloud AI later.)
- Name the second annotator, or the source of annotators.
- Choose which use-case domains the first held-out round covers.
