# Scoring a reader against a sealed packet

Every reader version is scored the same way, whatever produced its answers:
keyword rules, the local model, a hosted model or replay. The scorer never
runs a reader. Pass marks live inside the sealed packet, so they cannot be
changed after a run.

The scorer and the importer use only the Python standard library.

```bash
python3 scripts/laif_reader_eval.py PACKET.json TEXTS.jsonl PREDICTIONS.jsonl \
  --expect-packet-sha256 <digest recorded when the packet was sealed> --out RESULT.json
```

## Inputs

- **Packet** (`laif.reader-eval-packet.v1`). Each row has:
  - `id`, `component` and `input_sha256`;
  - one or more annotator `labels`, each with `annotator`, `label` and
    optional `evidence` (`{"support"|"contrary": [[{start, end, sha256}, ...] alternatives]}`);
  - an `adjudicated` label when the annotators disagree;
  - optional `strata`, such as domain, document type or jurisdiction.

  The packet also carries `pass_marks`.
- **Texts** (`{id, text}` JSONL). The exact passages, materialized locally from
  pinned sources and checked against `input_sha256`. Publisher text is not
  committed.
- **Predictions** (`{id, component, input_sha256, label, witnesses}` JSONL).
  `label` is EXPLICIT, CONTRARY, MIXED, UNRESOLVED or REVIEW. Each witness is
  `{polarity: support|contrary, start, end, quote}`.

  The scorer treats a prediction as unavailable, and as a miss, when:
  - it is missing;
  - its id is duplicated;
  - its hash or component is wrong;
  - it carries an error.

## Metrics

Each metric is reported with its count, denominator and a 95% Wilson interval,
overall and per stratum.

| Metric | Meaning | Pass mark (D1, adopted 5 December 2026) |
|---|---|---|
| `decisive_recall` | Stated provisions (explicit, contrary or mixed) labelled correctly | ≥ 0.90 |
| `wrong_firm_rate` | Firm directional answers that were wrong | ≤ 0.02 |
| `not_stated_precision` | "Not stated" answers that were right | ≥ 0.95 |
| `exact_quote_rate` | Emitted witnesses that are byte-exact at their offsets | 1.00 |
| `grounded_decisive_rate` | Correct decisive answers whose witnesses cover the reference evidence | reported |
| `review_rate` | Held for review | ≤ 0.10 |
| `unavailable_rate` | Failed or missing | reported |
| `exact_match_rate` | All labels | reported |

When a row has two or more annotators, raw agreement and Cohen's kappa for the
first two are reported before adjudication.

## Keyword-rules baseline

`scripts/laif_reader_rules_baseline.py` writes predictions for any sealed
packet from the released automatic-criteria rules (`laif_auto_criteria.judge`
on each passage as eligible text, the `eligible_text` route of the earlier
replays). It runs no model and scores nothing:

```bash
python3 scripts/laif_reader_rules_baseline.py PACKET.json TEXTS.jsonl \
  --expect-packet-sha256 <digest> --predictions RULES.jsonl
```

On development packets D and E it reproduces the committed `eligible_text`
replay labels for packet D row for row (18/18 against both replayed
revisions).

`scripts/laif_reader_benchmark.py --no-score` likewise writes model
predictions without scoring them. With both, every reader in a held-out round
is run before the sealed packet is scored once.

## Reader v2 profile `decomposed`

`laif_reader_benchmark.py --reading-profile decomposed` runs the reader v2
profile (`scripts/laif_decomposed_read.py`). The model returns separate lists
of quotes that provide and that rule out the component's function, each
tagged for relevance and force; the label is derived in code from the quotes
that verify byte for byte. The default backend reads through llama-server on
this PC. Use `--records` to save sealed answers. For prior studies,
`--backend replay --records FILE` checks and reuses the original records
without either runtime. Switching backends for a fresh generation creates a
new run. Keep its output in a new directory and capture the model ID,
weights hash, server build and settings alongside its scores.

`--backend cloud --allow-external-ai` is the opt-in bring-your-own cloud
backend (decision D2). It sends passage text to the provider with the user's
own `ANTHROPIC_API_KEY`, prints that notice on every run, and seals every
answer; `--backend replay --records FILE` rebuilds the predictions offline.
Hosted models cannot be pinned by digest, so the records, not reruns, are the
reproducible result. A hosted model is not supported until it has been scored
against the pass marks.

## Existing studies

`scripts/laif_reader_eval_import.py` converts existing material into this
format:

- `packet` converts packets in the D/E layout.
- `replay` converts `replay_rules.py`/`replay_external.py` results for one
  route. A gated result becomes REVIEW.

Converting the held-out replay of packets D and E reproduced every published
exact-match count for all three revisions on both routes (1 December record).
Packets A–E are development material. Scores on them are not held-out
evidence.
