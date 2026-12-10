# Selecting operative evidence on the local reader

PC development evaluation, 8 December 2026 (Canberra).

Can one model call that selects numbered clauses for both directions recover
more documentary provisions and reduce unsupported firm conclusions? Does a
second reading of the same source improve those decisions?

## Method

- `sentences` is the prior development baseline from
  [reader v2 step 4](../reader-v2-dev/README.md). It asks separately for evidence
  that the function is provided and evidence that it is expressly ruled out.
- `operative-evidence` asks for both directions in one call. It asks the model
  to match the actor, object, scope and operative effect, and to select the
  shortest adequate set of original segments. LAIF derives the benchmark label
  from the selected segment IDs and checks the original text at their offsets.
- `operative-reviewed` adds a second call with the full source and the initial
  IDs. The second call can replace those IDs or add omitted evidence. It uses the
  same model, receives no earlier rationale, and preserves the initial reading
  in the receipt.

We used the previously disclosed round 1 (60 judgments), packet D (18), and
packet E (11) separately with the same inputs, reference labels and adopted
[D1 marks](../../reader-programme/pass-marks.json). We ran the new profiles on
the existing PC installation of Ollama 0.40.19 and
`qwen3.8:27b-q8_0`, digest
`8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039`.
The context limit was 8192, seed 42, temperature 0, with a 1200-token output
limit per call. The development labels were already visible to the builders.
Held-out round 2 was neither opened nor scored.

The local runs used the one-packet benchmark with previously materialized
inputs. The equivalent live entry point below uses
`.local-evidence/reader-dev/` in the checkout for the cached inputs and run
outputs. It re-fetches missing inputs through the existing packet tools.

```powershell
py -3.11 -B -X utf8 scripts/laif_reader_dev_eval.py --run-name operative-evidence-qwen27b --packets r1 d e --reading-profile operative-evidence --model qwen3.8:27b-q8_0
py -3.11 -B -X utf8 scripts/laif_reader_dev_eval.py --run-name operative-reviewed-qwen27b --packets r1 d e --reading-profile operative-reviewed --model qwen3.8:27b-q8_0
```

## Results

Stated recall counts correct provided, expressly excluded or mixed answers out
of all such reference judgments. Wrong firm counts incorrect firm answers out
of all firm answers the reader gave. “Not stated” precision counts correct
unresolved answers out of all unresolved answers given. An exact quotation
matches the source characters. The scorer also checks whether the selected
evidence covers the reference evidence for each stated answer.

| Packet | Profile | Exact label | Stated recall | Wrong firm | “Not stated” precision | Review holds | Exact quotes | D1 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Round 1 | `sentences` | 46/60 | 31/42 | 9/40 | 15/19 | 1/60 | 58/58 | Fail |
| Round 1 | `operative-evidence` | 51/60 | 37/42 | 7/44 | 14/16 | 0/60 | 69/69 | Fail |
| Round 1 | `operative-reviewed` | 49/60 | 35/42 | 7/42 | 14/18 | 0/60 | 65/65 | Fail |
| D | `sentences` | 16/18 | 10/12 | 1/11 | 6/7 | 0/18 | 17/17 | Fail |
| D | `operative-evidence` | 16/18 | 10/12 | 1/11 | 6/7 | 0/18 | 19/19 | Fail |
| D | `operative-reviewed` | 16/18 | 10/12 | 1/11 | 6/7 | 0/18 | 20/20 | Fail |
| E | `sentences` | 10/11 | 6/7 | 0/6 | 4/4 | 1/11 | 8/8 | Fail |
| E | `operative-evidence` | 11/11 | 7/7 | 0/7 | 4/4 | 0/11 | 11/11 | Pass |
| E | `operative-reviewed` | 11/11 | 7/7 | 0/7 | 4/4 | 0/11 | 12/12 | Pass |

Every run returned a result for every row. Both new profiles meet all marks on
disclosed E. Both miss the recall, wrong-firm and “not stated” marks on round 1
and D. The one-call profile's round 1 wrong-firm rate is 15.9% (7/44, scorer
Wilson 95% interval 7.9%–29.4%), above the 2% mark. On the 54 round 1 rows where
both AI annotators agreed, exact labels were 45/54, 50/54 and 47/54 respectively,
with wrong firm counts of 4/35, 3/40 and 4/38. The interval describes the observed
row results. Shared sources, disclosed examples and AI reference labels limit
what it says about future documents.

The single call improved round 1 stated decisions with reference evidence
coverage from 28/42 to 35/42. The second check reduced that to 33/42. Exact
quotes alone cannot establish that a clause answers the requested question.
For example, clauses can accurately quote an administrative step while leaving
the requested decision-making power unresolved.

The second check changed six round 1 labels. It corrected two and introduced
four errors. It changed no D or E labels. In a separate post-hoc calculation,
holding all six disagreements for review would still leave 5 wrong firm
answers among 39 firm answers on round 1. The two passes share errors even
when they agree.

On D, the one-call profile recovers D10 (provided) and loses D08 (expressly
excluded). Both new profiles still treat the default and stated exception in
D15 as two opposing operative decisions. This points to two transferable
questions for the next model design: whose action does an express exclusion
limit, and does a clause limit the form of the requested function or exclude
the function itself? Test those distinctions with paired passages from
different document types where a change to the actor, object or exception
changes the correct answer. Keep a fresh sample separate while designing them.

The one-call profile is the stronger development candidate in this evaluation.
The evidence does not support a default reader change, deployment or a
round 2 freeze. The second pass remains available for reproducing the
experiment and inspecting the disagreements.

## Replay and provenance

All six prediction files replayed byte for byte from local recorded answers.
The published hashes identify predictions, which stay local together with
passage text, prompts, raw responses and row-level scorer output. The 89 inputs
were the same in both runs. Replay establishes reproducibility of a saved run
and does not guarantee identical fresh model responses.

| Packet | Reference packet SHA-256 | One-call prediction SHA-256 | Two-call prediction SHA-256 |
|---|---|---|---|
| Round 1 | `0c6b2ba7e62351d0af12d1422282427912fe98d27636dbb919d8c4587df1afe6` | `4262e2f3b42b5c69717f20976599c550093f90d76f7280110efa089467725e60` | `093e5245cb95b7192105c2b3c13222aac962dda3ca4b5b8c47c66f44248cdb9f` |
| D | `5050f2dbc0223723b1a65b440a52e4e58e628631a50f02c223c035b26ddad763` | `2f9c2f53160204b92bb3fbb320ad3f557c53fe61e8968e8a90c59a4f13d4d79d` | `8d11ac09edbc566837800f6827708c311427531eceb62b058065483fa64308a2` |
| E | `32dcf43ba64e346c13ce2a262839390c55bde2515f2d8d1e9b74277ce3dec0aa` | `65f6490da85e9e623742129536cb9e3336fac918437e23edf0e2942d5b61dae7` | `1cc8416864ed68696729d34bf1446bf19381978c6cb4eed2efcfda88f7b79c18` |
