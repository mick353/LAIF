# Held-out round 1: annotator 2 task (blind, separate session)

Decision D3 as amended on 6 December 2026 (D6): annotator 2 is a separate AI
session, originally Codex and now a fresh Claude session, labelling blind to
annotator 1. This file is the whole brief. Read it, `CLAUDE.md`, `AGENTS.md` and
[EVALUATION.md](EVALUATION.md) only.

## Blindness rules

- **Do not open** `docs/research/heldout-round-1/packet-source.json`,
  `docs/research/heldout-round-1/eval-packet.json`, anything under
  `.local-evidence/heldout-round-1/` except the snapshots and texts you create,
  or any git diff, log message or PR text that shows those files' contents.
- Do not run any reader, model or keyword rule on the passages. Read them yourself.
- If you are also building reader code, you may not annotate. Use a separate
  session.

## Steps

From the repository root, on a fresh branch from current main
(for example `claude/heldout-round-1-annotator-2`):

```bash
H=docs/research/heldout-round-1
E=.local-evidence/heldout-round-1
python3 $H/retrieve.py --output $E/snapshots          # every row must report True True
python3 $H/materialize_inputs.py --snapshots $E/snapshots --output $E/texts.jsonl
```

If any page no longer matches its receipt, stop and report it. Do not
reconstruct text. The archived originals are needed instead.

`texts.jsonl` holds 60 lines `{id, component, text}`. Label every line in
`$E/annotator-2-quotes.jsonl`, one JSON object per line:

```json
{"id": "H001", "component": "A.1.0", "label": "EXPLICIT",
 "evidence": {"support": [["exact quote from the passage"]], "contrary": []},
 "note": "one or two sentences"}
```

Then check it and write a version that is safe to commit (quotes become offsets
and hashes):

```bash
python3 $H/combine_labels.py check $E/texts.jsonl $E/annotator-2-quotes.jsonl \
  --write-offsets $H/annotator-2.jsonl
```

Commit only `docs/research/heldout-round-1/annotator-2.jsonl`, plus a line in
[PROGRESS.md](PROGRESS.md). Do not commit the quotes file. Do not combine,
compare or compute agreement yourself; that is the adjudicator's step.

## Labels

| Label | Meaning |
|---|---|
| EXPLICIT | The passage establishes the component's function or protection, possibly with conditions. |
| CONTRARY | The passage expressly rules the function out within its stated scope. |
| MIXED | Both operative directions are present, including when assigned to different actors or objects. |
| UNRESOLVED | The passage neither establishes nor rules out the function. |

Evidence: EXPLICIT needs support quotes, CONTRARY needs contrary quotes, MIXED
needs both, UNRESOLVED needs none. Quote the shortest exact words that carry the
operative meaning. Each inner list is one acceptable alternative, and all of its
quotes are required. A quote must occur exactly once in the passage; otherwise
give `{"start", "end"}` offsets.

Shared reading guidelines (the same ones annotator 1 used):

- A condition, time limit or eligibility rule restricting when a stated
  protection applies does not by itself create contrary evidence.
- A separately stated refusal, exclusion or non-requirement for the same
  function is contrary evidence. With a grant of the function in the same
  passage, the label is MIXED.
- Permission to ask, appeal or complain does not by itself establish a power
  to change a decision.
- A bar on one route or action does not bar a different one.
- Notice of an outcome or of legal rights is not an explanation of reasons.
- Protections for neighbouring objects (staff, providers, official
  information, other data) leave the component UNRESOLVED.
- Judge the passage only. Do not use outside knowledge of the law or the
  publisher. A missing statement is not a breach.

## Components

| Component | Function |
|---|---|
| A.1.0 | Explanations of decisions or outputs |
| A.1.1 | Uncertainty and limitations |
| A.1.2 | Access for affected people |
| Q1.0 | A restriction linked to a protected interest |
| Q1.1 | Equally enforceable protection |
| Q1.2 | Remedy when the protection fails |
| Q2.0 | Consideration of the smallest affected actor |
| Q2.1 | Reasoning that applies across comparable actors |
| Q2.2 | Justified exceptions |
| Q3.0 | Revision or withdrawal of decisions |
| Q3.1 | Safe decommissioning |
| Q3.2 | Justification and authority for irreversible action |

The canonical questions behind them are `ASSESSMENT_CRITERIA` in `laif_spec.py`.

## After annotator 2: adjudication and scoring

1. **Adjudication (owner).** Combine the labels into a new packet. The sealed
   packet is never modified.

   ```bash
   python3 $H/combine_labels.py combine $H/eval-packet.json $E/texts.jsonl \
     $H/annotator-2.jsonl $H/eval-packet-adjudicated.json --annotator <annotator-2 name>
   ```

   It prints raw agreement and lists the rows that need adjudication. Record
   decisions in `$H/adjudication.json` (`{"H0xx": {"label": ..., "note": ...}}`)
   and rerun with `--adjudication $H/adjudication.json --require-complete`.
   Report the pre-adjudication agreement and kappa (from the scorer) as AI–AI
   agreement.
2. **Seal the adjudicated packet.** Record its SHA-256 and the time in
   `$H/seal-adjudicated.json`.
3. **Freeze the reader before scoring.** The building session commits the
   exact configuration to be scored: profile, prompt hash, model name and
   digest, runtime and options. Nothing may be changed after that.
4. **Score once** with `scripts/laif_reader_eval.py`, using
   `--expect-packet-sha256` set to the adjudicated digest. Publish the result,
   failures included, with intervals per stratum. After that, round 1 becomes
   development material.
