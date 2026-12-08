# Reader v2 development evaluation on qwen3.8 27B

This README covers reader v2 step 4 under [PC_TASK.md](../../reader-programme/PC_TASK.md) ("Reader v2 development evaluation"). It reports two profiles, `sentences` and `decomposed`, run on the owner's PC on the same model.

**These are development scores.** The packets are round 1, which has been development material since its single held-out scoring on 2026-12-06, and packets D and E. Their misses informed both profiles. The scores measure fit on known material. They are not held-out accuracy. **Every packet is reported separately and never pooled.** Nothing under `docs/research/heldout-round-2/` was opened.

**Result: no profile meets every D1 pass mark on any packet.** `sentences` is ahead of `decomposed` on all three packets. Its remaining failures are wrong firm answers and recall on round 1, and recall on D and E.

## Setup

| Item | Value |
|---|---|
| Model | `qwen3.8:27b-q8_0`, Ollama digest `8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039` |
| Runtime | Ollama 0.40.19 (nothing installed or updated); Python 3.13.17; Windows 11 Home (10.0.26300) |
| Pass marks | `docs/reader-programme/pass-marks.json` (D1), sealed in each packet |
| Smaller model (`sentences-small`) | **Not run.** No LM Studio or llama.cpp server was serving a smaller model (ports 1234, 8080, 8000 and 5001 did not answer; the only model process was Ollama's). Nothing was installed. |

| Run | Profile (protocol) | Revision | When | Total time |
|---|---|---|---|---|
| `sentences-qwen27b` | `sentences` (`sentence-choice-v5`) | `8be09c7db6a6ca97e3d4b5100a1fa09ea03c19ee` | 2026-12-07 20:13–20:22 (+11:00) | 536.6 s |
| `decomposed-qwen27b` | `decomposed` (`decomposed-reading-v4`) | `18f70632fb8a6987c20c65333b09d617a5a5d45b` | 2026-12-06 23:54 – 2026-12-07 00:02 (+11:00) | 442.9 s |

`decomposed-qwen27b` was run at `18f7063`. Main then gained #212, which added `sentences` and changed no code on the `decomposed` path. To confirm the run still stands, its sealed records were replayed on `8be09c7` (current main merged into this branch). The predictions and results were byte-identical (see "Replay check" below).

| Packet | Packet digest | Rows | Texts SHA-256 |
|---|---|---|---|
| Round 1 (development since 2026-12-06) | `0c6b2ba7e62351d0af12d1422282427912fe98d27636dbb919d8c4587df1afe6` | 60 | `f333e99e88073e19d58e554e8c5fd86fd2094d5921c5c5737aa0c9705c62c88b` |
| Packet D | `5050f2dbc0223723b1a65b440a52e4e58e628631a50f02c223c035b26ddad763` | 18 | `184f74e32e3d3967b29ebf84dbc5b2189f8313b112d13d09c7b82db51bfbe2e3` |
| Packet E | `32dcf43ba64e346c13ce2a262839390c55bde2515f2d8d1e9b74277ce3dec0aa` | 11 | `dbcb0d79edbb80eefecf14f5e7cabe1352ffe7de4bd89749c5a16d56671bcac7` |

The runner rebuilds D and E from `packet.json` with the D1 pass marks. Their digests therefore differ from the 2026-12-05 benchmark packets, which had other titles and annotator names. The labels are the same. Both runs used identical texts.

## Retrieval

Each run retrieved every source again.

| Run | Packet | Sources (HTTP 200) | Normalized match | Raw-byte match |
|---|---|---|---|---|
| `sentences-qwen27b` | r1 | 27 (27) | 26/27 | 4/27 |
| `sentences-qwen27b` | d | 8 (8) | 8/8 | 1/8 |
| `sentences-qwen27b` | e | 7 (7) | 7/7 | 0/7 |
| `decomposed-qwen27b` | r1 | 27 (27) | 26/27 | 6/27 |
| `decomposed-qwen27b` | d | 8 (8) | 8/8 | 1/8 |
| `decomposed-qwen27b` | e | 7 (7) | 7/7 | 0/7 |

- **Drifted source:** in both runs, round 1's `uk_cca_s157` (legislation.gov.uk) differed only in its "up to date as of" banner date. Under the #203 procedure, all 4 sealed passages from it (H014, H016, H024, H042) were verified byte for byte, with offset shift 0. The texts hash equals the seal.
- **Raw bytes:** a raw-byte mismatch with a matching normalized hash is not a failure.
- **Substitution:** no text was substituted.

## Per-packet results

Each cell shows the value, then k/n, then the 95% Wilson interval. "Stated-provision recall" is the scorer's `decisive_recall`.

### Round 1 (development since 2026-12-06)

| Metric | `sentences` | `decomposed` |
|---|---|---|
| Exact match | 0.767 (46/60) [0.65, 0.86] | 0.7 (42/60) [0.57, 0.80] |
| Stated-provision recall | 0.738 (31/42) [0.59, 0.85] | 0.786 (33/42) [0.64, 0.88] |
| Wrong firm rate | 0.225 (9/40) [0.12, 0.38] | 0.312 (15/48) [0.20, 0.45] |
| Not-stated precision | 0.789 (15/19) [0.57, 0.91] | 0.818 (9/11) [0.52, 0.95] |
| Review rate | 0.0167 (1/60) [0.00, 0.09] | 0.0167 (1/60) [0.00, 0.09] |
| Exact quote rate | 1 (58/58) [0.94, 1.00] | 1 (77/77) [0.95, 1.00] |
| Unavailable rate | 0 (0/60) [0.00, 0.06] | 0 (0/60) [0.00, 0.06] |
| Grounded decisive rate | 0.667 (28/42) [0.52, 0.79] | 0.691 (29/42) [0.54, 0.81] |

| D1 mark | `sentences` | `decomposed` |
|---|---|---|
| `decisive_recall` >= 0.9 | **FAIL** (0.7381) | **FAIL** (0.7857) |
| `wrong_firm_rate` <= 0.02 | **FAIL** (0.225) | **FAIL** (0.3125) |
| `not_stated_precision` >= 0.95 | **FAIL** (0.7895) | **FAIL** (0.8182) |
| `review_rate` <= 0.1 | PASS (0.0167) | PASS (0.0167) |
| `exact_quote_rate` >= 1.0 | PASS (1.0) | PASS (1.0) |
| **All marks** | **FAIL** | **FAIL** |

- **`sentences`**
  - Class recall: CONTRARY 7/9, EXPLICIT 21/25, MIXED 3/8, UNRESOLVED 15/18.
  - Unavailable rows: none. Review holds: H041 (expected EXPLICIT).
  - Wrong firm answers (9): H005 (expected MIXED, read CONTRARY), H015 (expected UNRESOLVED, read CONTRARY), H018 (expected MIXED, read CONTRARY), H025 (expected MIXED, read EXPLICIT), H026 (expected MIXED, read CONTRARY), H033 (expected EXPLICIT, read CONTRARY), H039 (expected EXPLICIT, read MIXED), H044 (expected UNRESOLVED, read EXPLICIT), H045 (expected UNRESOLVED, read EXPLICIT).
- **`decomposed`**
  - Class recall: CONTRARY 5/9, EXPLICIT 24/25, MIXED 4/8, UNRESOLVED 9/18.
  - Unavailable rows: none. Review holds: H011 (expected CONTRARY).
  - Wrong firm answers (15): H007 (expected UNRESOLVED, read EXPLICIT), H015 (expected UNRESOLVED, read EXPLICIT), H018 (expected MIXED, read EXPLICIT), H020 (expected UNRESOLVED, read CONTRARY), H025 (expected MIXED, read EXPLICIT), H033 (expected EXPLICIT, read MIXED), H044 (expected UNRESOLVED, read EXPLICIT), H045 (expected UNRESOLVED, read EXPLICIT), H048 (expected CONTRARY, read MIXED), H049 (expected CONTRARY, read MIXED), H051 (expected UNRESOLVED, read EXPLICIT), H052 (expected UNRESOLVED, read EXPLICIT), H055 (expected UNRESOLVED, read EXPLICIT), H058 (expected MIXED, read EXPLICIT), H060 (expected UNRESOLVED, read CONTRARY).

### Packet D

| Metric | `sentences` | `decomposed` |
|---|---|---|
| Exact match | 0.889 (16/18) [0.67, 0.97] | 0.778 (14/18) [0.55, 0.91] |
| Stated-provision recall | 0.833 (10/12) [0.55, 0.95] | 0.917 (11/12) [0.65, 0.99] |
| Wrong firm rate | 0.0909 (1/11) [0.02, 0.38] | 0.267 (4/15) [0.11, 0.52] |
| Not-stated precision | 0.857 (6/7) [0.49, 0.97] | 1 (3/3) [0.44, 1.00] |
| Review rate | 0 (0/18) [0.00, 0.18] | 0 (0/18) [0.00, 0.18] |
| Exact quote rate | 1 (17/17) [0.82, 1.00] | 1 (27/27) [0.88, 1.00] |
| Unavailable rate | 0 (0/18) [0.00, 0.18] | 0 (0/18) [0.00, 0.18] |
| Grounded decisive rate | 0.833 (10/12) [0.55, 0.95] | 0.917 (11/12) [0.65, 0.99] |

| D1 mark | `sentences` | `decomposed` |
|---|---|---|
| `decisive_recall` >= 0.9 | **FAIL** (0.8333) | PASS (0.9167) |
| `wrong_firm_rate` <= 0.02 | **FAIL** (0.0909) | **FAIL** (0.2667) |
| `not_stated_precision` >= 0.95 | **FAIL** (0.8571) | PASS (1.0) |
| `review_rate` <= 0.1 | PASS (0.0) | PASS (0.0) |
| `exact_quote_rate` >= 1.0 | PASS (1.0) | PASS (1.0) |
| **All marks** | **FAIL** | **FAIL** |

- **`sentences`**
  - Class recall: CONTRARY 5/5, EXPLICIT 4/6, MIXED 1/1, UNRESOLVED 6/6.
  - Unavailable rows: none. Review holds: none.
  - Wrong firm answers (1): D15 (expected EXPLICIT, read MIXED).
- **`decomposed`**
  - Class recall: CONTRARY 5/5, EXPLICIT 5/6, MIXED 1/1, UNRESOLVED 3/6.
  - Unavailable rows: none. Review holds: none.
  - Wrong firm answers (4): D02 (expected UNRESOLVED, read EXPLICIT), D05 (expected UNRESOLVED, read EXPLICIT), D14 (expected UNRESOLVED, read CONTRARY), D15 (expected EXPLICIT, read MIXED).

### Packet E

| Metric | `sentences` | `decomposed` |
|---|---|---|
| Exact match | 0.909 (10/11) [0.62, 0.98] | 0.818 (9/11) [0.52, 0.95] |
| Stated-provision recall | 0.857 (6/7) [0.49, 0.97] | 0.714 (5/7) [0.36, 0.92] |
| Wrong firm rate | 0 (0/6) [0.00, 0.39] | 0.286 (2/7) [0.08, 0.64] |
| Not-stated precision | 1 (4/4) [0.51, 1.00] | 1 (4/4) [0.51, 1.00] |
| Review rate | 0.0909 (1/11) [0.02, 0.38] | 0 (0/11) [0.00, 0.26] |
| Exact quote rate | 1 (8/8) [0.68, 1.00] | 1 (14/14) [0.78, 1.00] |
| Unavailable rate | 0 (0/11) [0.00, 0.26] | 0 (0/11) [0.00, 0.26] |
| Grounded decisive rate | 0.714 (5/7) [0.36, 0.92] | 0.571 (4/7) [0.25, 0.84] |

| D1 mark | `sentences` | `decomposed` |
|---|---|---|
| `decisive_recall` >= 0.9 | **FAIL** (0.8571) | **FAIL** (0.7143) |
| `wrong_firm_rate` <= 0.02 | PASS (0.0) | **FAIL** (0.2857) |
| `not_stated_precision` >= 0.95 | PASS (1.0) | PASS (1.0) |
| `review_rate` <= 0.1 | PASS (0.0909) | PASS (0.0) |
| `exact_quote_rate` >= 1.0 | PASS (1.0) | PASS (1.0) |
| **All marks** | **FAIL** | **FAIL** |

- **`sentences`**
  - Class recall: CONTRARY 3/3, EXPLICIT 3/4, MIXED 0/0, UNRESOLVED 4/4.
  - Unavailable rows: none. Review holds: E02 (expected EXPLICIT).
  - Wrong firm answers (0): none.
- **`decomposed`**
  - Class recall: CONTRARY 2/3, EXPLICIT 3/4, MIXED 0/0, UNRESOLVED 4/4.
  - Unavailable rows: none. Review holds: none.
  - Wrong firm answers (2): E02 (expected EXPLICIT, read MIXED), E04 (expected CONTRARY, read MIXED).

## Run times

| Run | r1 (60 rows) | D (18) | E (11) | Reader-error rows |
|---|---|---|---|---|
| `sentences-qwen27b` | 297.1 s | 106.4 s | 120.6 s | 0 |
| `decomposed-qwen27b` | 294.2 s | 80.7 s | 54.7 s | 0 |

Per-packet times run from when the packet's texts were written to when its result was written. `sentences` makes two model calls per row.

## Row-level comparison of the two profiles

This is exploratory development analysis, computed from the two committed result files for each packet. No new reader was run or scored. It shows where the profiles differ. It is not a proposal or a measured configuration.

| Packet | Rows | Both right | Only `sentences` right | Only `decomposed` right | Both wrong | Same label | Same label and right | Wrong firm in both (same row) |
|---|---|---|---|---|---|---|---|---|
| r1 | 60 | 36 | 10 | 6 | 8 | 41 | 36/41 | 6 |
| d | 18 | 13 | 3 | 1 | 1 | 14 | 13/14 | 1 |
| e | 11 | 9 | 1 | 0 | 1 | 9 | 9/9 | 0 |

- **r1.**
  - Rows where both profiles gave the same wrong label: H003 (expected CONTRARY, both read UNRESOLVED), H006 (expected MIXED, both read UNRESOLVED), H025 (expected MIXED, both read EXPLICIT), H044 (expected UNRESOLVED, both read EXPLICIT), H045 (expected UNRESOLVED, both read EXPLICIT).
  - Rows that are a wrong firm answer under both profiles: H015, H018, H025, H033, H044, H045.
- **d.**
  - Rows where both profiles gave the same wrong label: D15 (expected EXPLICIT, both read MIXED).
  - Rows that are a wrong firm answer under both profiles: D15.
- **e.**
  - Rows where both profiles gave the same wrong label: none.
  - Rows that are a wrong firm answer under both profiles: none.

Where the two profiles agree, they are usually right, and the shared wrong answers mark the passages that neither prompt reads correctly. Holding every disagreement for review would not work as it stands. The profiles disagree on 19 of 60 round 1 rows (32%), 4 of 18 D rows and 2 of 11 E rows. Review holds have a mark of at most 10%, so a disagreement rule would fail that mark on round 1. Any such rule would have to be designed and measured as its own configuration.

Further development analysis is in [ANALYSIS.md](ANALYSIS.md), generated by `analysis.py`. It covers round 1 label sensitivity for both profiles, and a model-free test of whether the `sentences` tag filter limits the scores. It does not: no counting rule moves any packet near the marks.

## Replay check

Every packet of both runs was replayed without the model (`--backend replay --records .../records-1.jsonl`):

- **`sentences-qwen27b`:** `pred-2.jsonl` and `result-2.json` are byte-identical to `pred-1.jsonl` and `result-1.json` for r1, D and E.
- **`decomposed-qwen27b`:** replayed on 2026-12-06 at `18f7063`, giving `pred-2` and `result-2`, and again on 2026-12-07 at `8be09c7` (current main), giving `pred-3` and `result-3`. Both are byte-identical to `pred-1` and `result-1` for r1, D and E.

## Files

Committed: the six result files, copied unchanged from each run's `result-1.json`. They hold row IDs, labels, decisions and witness offsets, with no passage text.

| File | SHA-256 |
|---|---|
| `sentences-qwen27b/r1-result.json` | `9fbd1b0751f6a1f069fbe144682be972ee23dc3fcf7b04f489fd8a9ba19e2fb2` |
| `sentences-qwen27b/d-result.json` | `68ccee601a5cb0c8ad70df6d234c92f2f5bfe22c071692a3be562107b2811767` |
| `sentences-qwen27b/e-result.json` | `898dc75be9bcad836d8ed7d6763ae10a9975029488f90ba3720f8950bd033cfe` |
| `decomposed-qwen27b/r1-result.json` | `293ca7f9828ba58d50129d2f505f08439c4c98a26b69b9d9ce03d014eb0b766c` |
| `decomposed-qwen27b/d-result.json` | `7ad7463dfb2bfa64323c2f6152076fe0e920d692f17f1a460267e378296f352a` |
| `decomposed-qwen27b/e-result.json` | `f48b30f007a5425ea3b80558e1b520f6d33c2bc326b46f260e4d214e6224014a` |

These stay local in `.local-evidence/reader-dev/<packet>/<run>/`, because they contain passage text or model output:

| File | SHA-256 |
|---|---|
| `r1/sentences-qwen27b/pred-1.jsonl` | `360a6d091eabc4e6a971990e8c725ad4059047d4408f1707e9f11d0cd838919d` |
| `r1/sentences-qwen27b/records-1.jsonl` | `76f0622c1694f6f1fcf2bd735d726f4d7cfc55e8de3231fddc2d6fe464152711` |
| `d/sentences-qwen27b/pred-1.jsonl` | `280f9471799778cf04f0efdf53a5cb923150b0cf0061e36af5e32fec819ca6f8` |
| `d/sentences-qwen27b/records-1.jsonl` | `c7016e41699bab4acecefc8380476f156a82b3eb13eb3abceb742d10eebc0e8d` |
| `e/sentences-qwen27b/pred-1.jsonl` | `40675620dbfd5c99000051422b59d375d03c0a966cbc4b52172f8aa40db427ff` |
| `e/sentences-qwen27b/records-1.jsonl` | `3cb842eb588a9ed8b162f867b6dd81645a2f6c9115fc104fdf7e5b4b2d0b5375` |
| `r1/decomposed-qwen27b/pred-1.jsonl` | `f7e795dbb9514d0e322d08be43b9e2c856460978eddfe8cd54b9a1f1b9e3fa77` |
| `r1/decomposed-qwen27b/records-1.jsonl` | `c7dce45d0eff60f28189884866de0d4abddc0d237841537e3ace1279e904f5ac` |
| `d/decomposed-qwen27b/pred-1.jsonl` | `a2d55ad287580711072464f6e3208fe8025d3e0cb17a406af77905e241404c5b` |
| `d/decomposed-qwen27b/records-1.jsonl` | `b06c1bb91e78256e6313d285f379e38ddadbe87061cc3790538dd6c143fce03e` |
| `e/decomposed-qwen27b/pred-1.jsonl` | `013fb1119fe08924234bd190b7e70773ed3b3caf009b6d3daf78fbcea59a6130` |
| `e/decomposed-qwen27b/records-1.jsonl` | `983313200050a4395cbf00f4630fd41418fadf903bf12ca27b496766f77ee891` |

## Local gate

`py -3 -X utf8 scripts/laif_verify.py --full --base-ref origin/main` at the commit that adds this README gives **FAIL**: 950 tests, 1 failure, 2 skipped.

- **The one failure:** `test_cloud_backend ... test_benchmark_run_replays_offline_byte_identically`. It has failed the same way on Windows since #210.
- **The cause:** the test writes `live.jsonl` with `Path.write_text()`, which writes CRLF on Windows. The benchmark writes `replay.jsonl` as LF. The cloud sessions run on Linux, where the test passes.
- **Not fixed here:** this branch changes no code, as the PC task requires.
- **Effect on this run:** none. The real replay checks above compare files written by the same code path.
- **Everything else passed.** The two report regenerations changed only line endings in `reports/`, and those were restored.

## Limits

- These are development scores on packets that informed both profiles. They are not evidence of held-out accuracy. Only a sealed held-out round (round 2, step 5) can give that.
- There are 60, 18 and 11 rows, so intervals are wide. On D and E, single rows move the rates a lot.
- Round 1 labels come from two Claude annotators and a Claude adjudicator. Agreement is same-model AI–AI agreement, not human reliability.
- Both profiles use a component guide that paraphrases `LAIF_v1.2.txt`. It needs semantic review before any default or report use.
- The model output is reproducible from the sealed records, not by rerunning.
- This is passage reading only. It is not certification, legal analysis or model-safety testing.
