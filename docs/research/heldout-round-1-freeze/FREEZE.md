# Held-out round 1: frozen reader configuration

Frozen on 6 December 2026, before any reader was run on the held-out passages
and before any scoring. The machine-readable record is
[FREEZE.json](FREEZE.json). [check_freeze.py](check_freeze.py) checks a
checkout, the local runtime and finished prediction files against it.

Nothing in this folder, and none of the reader files listed in FREEZE.json,
may change for this round. If a frozen value turns out to be wrong, the round
is reported as failed or void, with the reason. It is not re-frozen.

The session that wrote this freeze did not open the held-out labels, the
annotator files, the adjudication or the materialized held-out texts. It read
only the packet README and the digest fields of `seal-adjudicated.json`. No
reader was run on the held-out passages.

## What is scored

The adjudicated packet `docs/research/heldout-round-1/eval-packet-adjudicated.json`
(SHA-256 `0c6b2ba7e62351d0af12d1422282427912fe98d27636dbb919d8c4587df1afe6`,
60 rows, pass marks sealed inside) is scored once for each of three readers.
All three are run in the same session before any of them is scored.

| Profile | Role | Reader | Instruction SHA-256 |
|---|---|---|---|
| `rules-baseline` | Baseline | Released keyword rules (`laif_auto_criteria.judge`), `eligible_text` route, no model | none (rules file `7b0dea9a…7702ff`) |
| `model-directed` | **Primary** | Local model, `directed` profile (`directed-reading-v3`) | `a70107068360f7ffdb321321574b8f68336a170dedc03cdf87529bb12702d8b2` |
| `model-standard` | Secondary | Local model, released default `standard` profile (`selected-component-v1`) | `05b7af9b29e2bc6bf340326462338bf94bee7992f0a881609c4445990f5e91fe` |

Both model profiles use:

- model `qwen3.8:27b-q8_0`, Ollama digest
  `8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039`;
- Ollama 0.40.19 on loopback port 11434, through `laif_model_backend`'s Ollama
  backend with sealed reading records (`--records`);
- options `seed 42`, `temperature 0`, `num_ctx 8192`, `num_predict 450`;
  `think false`, `stream false`, `keep_alive 15m`, no GPU-layer override;
- the JSON response schema with SHA-256 `135abdd6…5e0e300`.

The `directed` prompt adds the component-scope notes for A.1.0, A.1.2 and
Q3.0 (SHA-256 of the notes `d24320d0…3f5504`); the `standard` prompt does not.
The `standard` and `scope-focused` profiles share one instruction text, so the
same instruction hash appears for both.

Reader code: commit `1ca5724d56727233c77609d4f73d80f54dea219b`, with a SHA-256
for each of the 23 files the readers and scorer import (FREEZE.json,
`reader_files`). The scoring command for every profile is:

```
py -3 -B -X utf8 scripts/laif_reader_eval.py docs/research/heldout-round-1/eval-packet-adjudicated.json \
  .local-evidence/heldout-round-1/texts.jsonl <predictions> \
  --expect-packet-sha256 0c6b2ba7e62351d0af12d1422282427912fe98d27636dbb919d8c4587df1afe6 --out <result>
```

## Why these readers

The choice rests on development evidence (packets D and E, round 1 of the PC
benchmark, and the error analysis in #194) and on the programme plan. It does
not use any held-out label.

- **Keyword-rules baseline.** The plan's starting point is that the released
  rules do not transfer to new wording. The round should measure that on unseen
  passages rather than assume it. The `eligible_text` route applies the rules
  to the passage itself. The document route would mostly withhold short
  passages at the document gate, which measures the gate and not the reading.
  The adapter reproduces the committed packet D `eligible_text` replay labels
  row for row.
- **`directed` as the primary model profile.** It is the programme's current
  candidate. It was written to fix the two development failure patterns: plain
  refusals and plain powers read as UNRESOLVED, and neighbouring protections
  read as the opposite direction. Its development fit on D and E has **not been
  measured**, because PC round 2 was not run. This round is therefore its first
  real-model measurement. Its D/E design exposure means a D/E score would be
  fit only, so the held-out score is the informative one.
- **`standard` as the secondary model profile.** It is the released default
  and was measured on D and E (round 1). Scoring it alongside `directed` shows
  whether any difference between them carries over to unseen passages.
- **`scope-focused` is not scored.** `directed` keeps its component-scope notes
  and adds the ordered checks. On D and E it produced verifier-rejected rows
  (D02, D05, E05). Leaving it out keeps the comparisons to the ones the
  programme would act on.
- **One model.** `qwen3.8:27b-q8_0` is the only model the programme has run.
  No laptop-sized model has a pinned digest in the repository, so none can be
  frozen. That remains P5 work, on new held-out material.

The primary profile is named in advance so that the round's headline result
cannot be picked after the scores are known. All three results are published,
whatever they show.

## Run rules

1. Check out a revision that contains this freeze and run
   `check_freeze.py --ollama`. Any FAIL stops the round. Do not install,
   upgrade or download anything.
2. Materialize the texts with the held-out `retrieve.py` and
   `materialize_inputs.py`. The texts file must hash to
   `f333e99e88073e19d58e554e8c5fd86fd2094d5921c5c5737aa0c9705c62c88b`. Never
   substitute text.
3. Produce predictions in the order `rules-baseline`, `model-directed`,
   `model-standard`, using the commands in FREEZE.json. The model runs use
   `--no-score`.
4. Run `check_freeze.py --predictions` for all three files.
5. Score each file once with its scoring command.
6. Score every row. Reader errors count as unavailable. Do not rerun, edit,
   drop or replace rows.
7. A profile run may be restarted in full only before any scoring, with new
   file names, and only if it stopped before writing its predictions file or
   every failing row failed to reach the runtime. Every restart is recorded.

## Limits

- The two annotators and the adjudicator are Claude sessions. Agreement is
  same-model AI–AI agreement, not human reliability (D6).
- 60 rows give wide intervals, especially per stratum.
- The model output is reproducible from the sealed records, not by rerunning.
  The same digest on other hardware or another Ollama version may answer
  differently.
- A pass or fail here is documentary passage reading on 27 public pages. It is
  not certification of any document, legal analysis or model-safety testing.
