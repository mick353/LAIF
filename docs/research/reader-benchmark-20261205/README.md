# Reader benchmark on the PC, 2026-12-05

These are local-model runs of the passage reader on packets D and E, made
under [PC_TASK.md](../../reader-programme/PC_TASK.md) and
[PC_RUNBOOK.md](../../reader-programme/PC_RUNBOOK.md).

**Packets D and E are development material, not held-out evidence.** Earlier
sessions have seen these packets. The scores measure fit on known passages.
They are not accuracy on unseen documents.

## Setup

| Item | Value |
|---|---|
| Revision | `f3ac35379010aeb2e73987fb1972bf2792b424b5` (origin/main; branch `claude/pc-benchmark-20261205`) |
| Model | `qwen3.8:27b-q8_0`, Ollama digest `8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039` (27.3B, Q8_0, GGUF) |
| Runtime | Ollama 0.40.19, Windows 11, run on the owner's PC |
| Python | 3.13.17 (`py -3 -B -X utf8`) |
| Pass marks | `docs/reader-programme/pass-marks.json` (D1), sealed into each evaluation packet |
| Packet D digest | `3c7df610ddbfbc9699c70c0fd7671defea2adb5bc1caa31f4bb67e046f6c6b7b` (18 judgments, 8 sources) |
| Packet E digest | `abb6ebee646076beee5f818724d7f44a6ff63155eb79d8b306545d27bb1464a2` (11 judgments, 7 sources) |

Each run used `scripts/laif_reader_benchmark.py` with `--model qwen3.8:27b-q8_0`
and `--records`, once with the standard profile and once with
`--reading-profile scope-focused`.

## Source retrieval

All 15 sources returned HTTP 200, and every normalized-text hash matched the
packet receipt. The raw-byte hash differed for 14 of the 15 sources (all except
packet D `registration`). Page markup outside the normalized text has changed
since the receipts were taken. The reader input is built from normalized text,
so no text was substituted.

## Results

Each cell shows the value, then k/n.

| Packet | Profile | n | Exact match | Stated-provision recall | Wrong firm rate | Not-stated precision | Review rate | Exact quote rate | Unavailable | Pass marks |
|---|---|---|---|---|---|---|---|---|---|---|
| D | standard | 18 | 0.6667 (12/18) | 0.5 (6/12) | 0 (0/6) | 0.5 (6/12) | 0 (0/18) | 1 (8/8) | 0 (0/18) | FAIL (decisive_recall, not_stated_precision) |
| D | scope-focused | 18 | 0.6667 (12/18) | 0.6667 (8/12) | 0 (0/8) | 0.5 (4/8) | 0 (0/18) | 1 (11/11) | 0.1111 (2/18) | FAIL (decisive_recall, not_stated_precision) |
| E | standard | 11 | 0.7273 (8/11) | 0.7143 (5/7) | 0.2857 (2/7) | 0.75 (3/4) | 0 (0/11) | 1 (11/11) | 0 (0/11) | FAIL (decisive_recall, not_stated_precision, wrong_firm_rate) |
| E | scope-focused | 11 | 0.7273 (8/11) | 0.8571 (6/7) | 0.25 (2/8) | 1 (2/2) | 0 (0/11) | 1 (12/12) | 0.0909 (1/11) | FAIL (decisive_recall, wrong_firm_rate) |

"Stated-provision recall" is the scorer's `decisive_recall`. The 95%
intervals in the result files are wide at these sizes.

No run meets all the D1 pass marks.

## Run times

| Run | Wall time |
|---|---|
| D standard | 43.2 s |
| D scope-focused | 39.6 s |
| E standard | 25.1 s |
| E scope-focused | 28.8 s |

## Unavailable rows and wrong firm answers

- **Unavailable rows.** These occurred only under the scope-focused profile:
  D02, D05 and E05 (all component Q3.0). The verifier rejected each model
  answer with: "The judgement lacks the required direction of quoted
  evidence." These rows are scored as unavailable, not guessed.
- **Wrong firm answers, E standard:** E06 (expected UNRESOLVED, read MIXED)
  and E09 (expected CONTRARY, read MIXED).
- **Wrong firm answers, E scope-focused:** E02 (expected EXPLICIT, read
  MIXED) and E06 (expected UNRESOLVED, read CONTRARY).
- **Packet D:** no wrong firm answers under either profile.

## Not run

- **Smaller model through `--backend server`.** Not run. No LM Studio or
  standalone llama.cpp server was serving a smaller model. The only
  `llama-server` process was Ollama's internal runner for the 27B model, on an
  ephemeral port. Nothing was installed.

## Reproducibility

The reading records, predictions and normalized inputs stay in the ignored
`.local-evidence/bench/` folder on the PC, because they contain passage text.
Packet D standard was replayed from its records with `--backend replay`. The
replay produced byte-identical predictions and the same metrics.

## Files

Scored result JSON only. These files hold row IDs, labels, decisions and
character offsets of witnesses, with no passage text.

| File | SHA-256 |
|---|---|
| `packet-d-standard-result.json` | `6e00b8da10cab82d3d2c569541b0e5cbbb95c0ace8d5a922ed806cabe6367b45` |
| `packet-d-scope-result.json` | `479d28ec7ff62c2913aef4851fabba50346b05dfc848cbfa562fdd1284a5cb52` |
| `packet-e-standard-result.json` | `db9ec597107e244a8be8b33bbb6374995525fdc58c51c71112fb376d05d2da82` |
| `packet-e-scope-result.json` | `e5d21fbfa3e36a3026385f9a280290382a9fd0355d34f93d9946dca478a02f0d` |
