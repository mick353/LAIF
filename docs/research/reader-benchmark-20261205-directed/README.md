# Reader benchmark on the PC, round 2: `directed` profile

These are local-model runs of the passage reader on packets D and E with
`--reading-profile directed`, made under round 2 of
[PC_TASK.md](../../reader-programme/PC_TASK.md) on 2026-12-06. The task
dated the round 2026-12-05.

**Packets D and E are development material, not held-out evidence.** The
error analysis of these packets informed the `directed` profile. These scores
measure fit on known passages. They are not accuracy on unseen documents.

Round 1, with the standard and scope-focused profiles, is in
[reader-benchmark-20261205](../reader-benchmark-20261205/README.md). It was
not rerun, because the code for those profiles is unchanged.

## Setup

| Item | Value |
|---|---|
| Revision | `17102328ee1145f53e118705f0397104c4517dcf` (origin/main; branch `claude/pc-benchmark-20261206`) |
| Model | `qwen3.8:27b-q8_0`, Ollama digest `8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039` (27.3B, Q8_0, GGUF) |
| Runtime | Ollama 0.40.19, Windows 11, run on the owner's PC |
| Python | 3.13.17 (`py -3 -B -X utf8`) |
| Pass marks | `docs/reader-programme/pass-marks.json` (D1), unchanged since round 1 |
| Packet D digest | `3c7df610ddbfbc9699c70c0fd7671defea2adb5bc1caa31f4bb67e046f6c6b7b` (18 judgments) |
| Packet E digest | `abb6ebee646076beee5f818724d7f44a6ff63155eb79d8b306545d27bb1464a2` (11 judgments) |

## Inputs

The round reused the normalized inputs retrieved for round 1 on 2026-12-05,
where all 15 sources matched their normalized-text hashes. Their SHA-256
values were checked again before the runs:

- D `inputs.jsonl`: `184f74e32e3d3967b29ebf84dbc5b2189f8313b112d13d09c7b82db51bfbe2e3`
- E `inputs.jsonl`: `dbcb0d79edbb80eefecf14f5e7cabe1352ffe7de4bd89749c5a16d56671bcac7`

The packet files, the pass marks and the scorer are unchanged between `f3ac353`
and this revision. The sealed packet digests also match round 1.

## Results

Each cell shows the value, then k/n. "Stated-provision recall" is the
scorer's `decisive_recall`.

| Packet | Profile | n | Exact match | Stated-provision recall | Wrong firm rate | Not-stated precision | Review rate | Exact quote rate | Unavailable | Pass marks |
|---|---|---|---|---|---|---|---|---|---|---|
| D | directed | 18 | 0.7778 (14/18) | 0.6667 (8/12) | 0 (0/8) | 0.6 (6/10) | 0 (0/18) | 1 (10/10) | 0 (0/18) | FAIL (decisive_recall, not_stated_precision) |
| E | directed | 11 | 0.9091 (10/11) | 1 (7/7) | 0.125 (1/8) | 1 (3/3) | 0 (0/11) | 1 (10/10) | 0 (0/11) | FAIL (wrong_firm_rate) |

Neither run meets all the D1 pass marks.

For comparison, these are the round 1 exact-match rates on the same inputs:

| Packet | Standard | Scope-focused | Directed |
|---|---|---|---|
| D | 0.67 | 0.67 | 0.78 |
| E | 0.73 | 0.73 | 0.91 |

## Misses and wrong firm answers

- **Packet D.** There are four mismatches. Each is a stated provision read as
  UNRESOLVED:
  - D08, expected CONTRARY;
  - D11, expected EXPLICIT;
  - D16, expected CONTRARY;
  - D17, expected EXPLICIT.

  There are no wrong firm answers.
- **Packet E.** There is one mismatch, which is also the one wrong firm
  answer: E06, expected UNRESOLVED, read CONTRARY. E06 was also a wrong firm
  answer under both round 1 profiles.
- **Unavailable rows.** There are none. The three verifier rejections seen
  under scope-focused (D02, D05, E05) do not recur.

## Run times

| Run | Wall time |
|---|---|
| D directed | 47.9 s |
| E directed | 22.8 s |

## Not run

- **Smaller model through `--backend server`.** Not run. No LM Studio or
  standalone llama.cpp server was serving a smaller model. The only
  `llama-server` process was Ollama's internal runner. Nothing was installed.

## Reproducibility

The reading records, predictions and normalized inputs stay in the ignored
`.local-evidence/bench/` folder on the PC, because they contain passage text.
Both runs were replayed from `records-directed.jsonl` with
`--backend replay`. Both replays produced byte-identical predictions.

## Files

Scored result JSON only. These files hold row IDs, labels, decisions and
character offsets of witnesses, with no passage text.

| File | SHA-256 |
|---|---|
| `packet-d-directed-result.json` | `07a2bdeca52b15530d676fd8be8e433a8351e0156cf3a5cf956392adf9dd951d` |
| `packet-e-directed-result.json` | `f9044b062bd202d866fe7183c5415ba6da41fd991c16e2c9bd26e2150eb29ab5` |
