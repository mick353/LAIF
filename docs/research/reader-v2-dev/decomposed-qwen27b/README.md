# Reader v2 development evaluation: `decomposed` on qwen3.8 27B

This run covers reader v2 step 4 under [PC_TASK.md](../../../reader-programme/PC_TASK.md) ("Reader v2 development evaluation"). It was run on the owner's PC on 2026-12-06 (local time, finishing just after midnight).

**These are development scores.** The packets are held-out round 1, which has been development material since it was scored on 2026-12-06, and packets D and E. Their misses informed the `decomposed` profile. The scores measure fit on known material. They are not held-out accuracy. **Each packet is reported separately and never pooled.**

**Result: no packet meets all the D1 pass marks.**

## Setup

| Item | Value |
|---|---|
| Revision | `18f70632fb8a6987c20c65333b09d617a5a5d45b` (main after #211), branch `claude/reader-v2-dev-pc` |
| Command | `py -3 -B -X utf8 scripts/laif_reader_dev_eval.py --run-name decomposed-qwen27b --retrieve --reading-profile decomposed --model qwen3.8:27b-q8_0 --backend ollama` |
| Profile | `decomposed` (`scripts/laif_decomposed_read.py`) |
| Model | `qwen3.8:27b-q8_0`, Ollama digest `8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039` |
| Runtime | Ollama 0.40.19. Its server was started with `ollama serve` for this run because it was not running; nothing was installed or updated. Python 3.13.17; Windows 11 Home (10.0.26300). |
| Pass marks | `docs/reader-programme/pass-marks.json` (D1), sealed in each packet |

| Packet | Packet digest | Rows |
|---|---|---|
| Held-out round 1 (development since 2026-12-06) | `0c6b2ba7e62351d0af12d1422282427912fe98d27636dbb919d8c4587df1afe6` | 60 |
| Packet D (development) | `5050f2dbc0223723b1a65b440a52e4e58e628631a50f02c223c035b26ddad763` | 18 |
| Packet E (development) | `32dcf43ba64e346c13ce2a262839390c55bde2515f2d8d1e9b74277ce3dec0aa` | 11 |

The D and E packets are rebuilt by the runner from `packet.json` with the D1 pass marks. Their digests differ from the 2026-12-05 benchmark packets (`3c7df610…` and `abb6ebee…`), which had different titles and annotator names. The labels come from the same source files.

## Retrieval

| Packet | Sources | HTTP 200 | Normalized match | Raw-byte match | Drift |
|---|---|---|---|---|---|
| r1 | 27 | 27 | 26/27 | 6/27 | uk_cca_s157 drifted (date banner); all 4 sealed passages verified byte for byte, offset shifts 0; texts hash equals the sealed `f333e99e…` |
| d | 8 | 8 | 8/8 | 1/8 | none |
| e | 7 | 7 | 7/7 | 0/7 | none |

A raw-byte mismatch with a matching normalized hash is not a failure. No text was substituted. Texts SHA-256: r1 `f333e99e88073e19d58e554e8c5fd86fd2094d5921c5c5737aa0c9705c62c88b`, D `184f74e32e3d3967b29ebf84dbc5b2189f8313b112d13d09c7b82db51bfbe2e3`, E `dbcb0d79edbb80eefecf14f5e7cabe1352ffe7de4bd89749c5a16d56671bcac7`.

## Run times

| Packet | Reading and scoring time | Rows | Reader-error rows |
|---|---|---|---|
| r1 | 294.2 s | 60 | 0 |
| d | 80.7 s | 18 | 0 |
| e | 54.7 s | 11 | 0 |

The whole command, including retrieval, took 442.9 s. Per-packet times run from when the packet's texts were written to when its result was written.

## Held-out round 1 (development since 2026-12-06)

Each cell shows the value, then k/n, then the 95% Wilson interval.

| Metric | Value |
|---|---|
| Exact match | 0.7 (42/60) [0.575, 0.801] |
| Stated-provision recall | 0.7857 (33/42) [0.641, 0.883] |
| Wrong firm rate | 0.3125 (15/48) [0.200, 0.453] |
| Not-stated precision | 0.8182 (9/11) [0.523, 0.949] |
| Review rate | 0.0167 (1/60) [0.003, 0.089] |
| Exact quote rate | 1 (77/77) [0.953, 1.000] |
| Unavailable rate | 0 (0/60) [0.000, 0.060] |
| Grounded decisive rate | 0.6905 (29/42) [0.540, 0.809] |

| Pass mark | Value | Result |
|---|---|---|
| `decisive_recall` >= 0.9 | 0.7857 | **FAIL** |
| `exact_quote_rate` >= 1.0 | 1.0 | PASS |
| `not_stated_precision` >= 0.95 | 0.8182 | **FAIL** |
| `review_rate` <= 0.1 | 0.0167 | PASS |
| `wrong_firm_rate` <= 0.02 | 0.3125 | **FAIL** |
| **All marks** | | **FAIL** |

Class recall: CONTRARY 5/9, EXPLICIT 24/25, MIXED 4/8, UNRESOLVED 9/18.

- **Unavailable rows:** none.
- **Review holds:** H011 (expected CONTRARY).
- **Wrong firm answers:** 15:
  - H007 (A.1.0, uk_flexible_after: expected UNRESOLVED, read EXPLICIT)
  - H015 (A.1.2, uk_breathing_space: expected UNRESOLVED, read EXPLICIT)
  - H018 (A.1.2, hmrc_privacy: expected MIXED, read EXPLICIT)
  - H020 (A.1.2, atr_uc_advances: expected UNRESOLVED, read CONTRARY)
  - H025 (Q1.1, uk_whistleblowing_employers: expected MIXED, read EXPLICIT)
  - H033 (Q1.2, cfpb_reg_e_1005_11: expected EXPLICIT, read MIXED)
  - H044 (Q2.2, eeoc_prohibited: expected UNRESOLVED, read EXPLICIT)
  - H045 (Q2.2, nhs_constitution: expected UNRESOLVED, read EXPLICIT)
  - H048 (Q3.0, cfpb_reg_e_1005_11: expected CONTRARY, read MIXED)
  - H049 (Q3.0, nsw_housing_appeals: expected CONTRARY, read MIXED)
  - H051 (Q3.0, uk_benefit_appeal: expected UNRESOLVED, read EXPLICIT)
  - H052 (Q3.0, va_board_appeal: expected UNRESOLVED, read EXPLICIT)
  - H055 (Q3.1, atrs_guidance: expected UNRESOLVED, read EXPLICIT)
  - H058 (Q3.2, uk_dismissal_reasons: expected MIXED, read EXPLICIT)
  - H060 (Q3.2, hmrc_privacy: expected UNRESOLVED, read CONTRARY)

## Packet D (development)

Each cell shows the value, then k/n, then the 95% Wilson interval.

| Metric | Value |
|---|---|
| Exact match | 0.7778 (14/18) [0.548, 0.910] |
| Stated-provision recall | 0.9167 (11/12) [0.646, 0.985] |
| Wrong firm rate | 0.2667 (4/15) [0.109, 0.519] |
| Not-stated precision | 1 (3/3) [0.439, 1.000] |
| Review rate | 0 (0/18) [0.000, 0.176] |
| Exact quote rate | 1 (27/27) [0.875, 1.000] |
| Unavailable rate | 0 (0/18) [0.000, 0.176] |
| Grounded decisive rate | 0.9167 (11/12) [0.646, 0.985] |

| Pass mark | Value | Result |
|---|---|---|
| `decisive_recall` >= 0.9 | 0.9167 | PASS |
| `exact_quote_rate` >= 1.0 | 1.0 | PASS |
| `not_stated_precision` >= 0.95 | 1.0 | PASS |
| `review_rate` <= 0.1 | 0.0 | PASS |
| `wrong_firm_rate` <= 0.02 | 0.2667 | **FAIL** |
| **All marks** | | **FAIL** |

Class recall: CONTRARY 5/5, EXPLICIT 5/6, MIXED 1/1, UNRESOLVED 3/6.

- **Unavailable rows:** none.
- **Review holds:** none.
- **Wrong firm answers:** 4:
  - D02 (Q3.0, va: expected UNRESOLVED, read EXPLICIT)
  - D05 (Q3.0, land: expected UNRESOLVED, read EXPLICIT)
  - D14 (Q3.0, med: expected UNRESOLVED, read CONTRARY)
  - D15 (Q2.2, recruit: expected EXPLICIT, read MIXED)

## Packet E (development)

Each cell shows the value, then k/n, then the 95% Wilson interval.

| Metric | Value |
|---|---|
| Exact match | 0.8182 (9/11) [0.523, 0.949] |
| Stated-provision recall | 0.7143 (5/7) [0.359, 0.918] |
| Wrong firm rate | 0.2857 (2/7) [0.082, 0.641] |
| Not-stated precision | 1 (4/4) [0.510, 1.000] |
| Review rate | 0 (0/11) [0.000, 0.259] |
| Exact quote rate | 1 (14/14) [0.785, 1.000] |
| Unavailable rate | 0 (0/11) [0.000, 0.259] |
| Grounded decisive rate | 0.5714 (4/7) [0.251, 0.842] |

| Pass mark | Value | Result |
|---|---|---|
| `decisive_recall` >= 0.9 | 0.7143 | **FAIL** |
| `exact_quote_rate` >= 1.0 | 1.0 | PASS |
| `not_stated_precision` >= 0.95 | 1.0 | PASS |
| `review_rate` <= 0.1 | 0.0 | PASS |
| `wrong_firm_rate` <= 0.02 | 0.2857 | **FAIL** |
| **All marks** | | **FAIL** |

Class recall: CONTRARY 2/3, EXPLICIT 3/4, MIXED 0/0, UNRESOLVED 4/4.

- **Unavailable rows:** none.
- **Review holds:** none.
- **Wrong firm answers:** 2:
  - E02 (Q3.0, tax: expected EXPLICIT, read MIXED)
  - E04 (Q3.0, study: expected CONTRARY, read MIXED)

## Comparison with earlier profiles (development fit, same model)

These are exact match and wrong firm counts from committed results, all on the same model. The round 1 `standard` and `directed` columns are the held-out round 1 record, scored before the packet became development material. The `decomposed` column is development fit on that packet, so the comparison shows direction only, not held-out accuracy. `decomposed` gives a firm answer far more often (r1: 48 firm answers against 23 for `directed`). That raises stated-provision recall, and it also raises the number of wrong firm answers.

| Packet | `standard` | `directed` | `decomposed` (this run) |
|---|---|---|---|
| r1 | 30/60 exact, wrong firm 9/28 | 32/60 exact, wrong firm 6/23 | 42/60 exact, wrong firm 15/48 |
| D | 12/18 exact, wrong firm 0/6 | not on main (unmerged `claude/pc-benchmark-20261206`: 14/18) | 14/18 exact, wrong firm 4/15 |
| E | 8/11 exact, wrong firm 2/7 | not on main (unmerged `claude/pc-benchmark-20261206`: 10/11) | 9/11 exact, wrong firm 2/7 |

## Replay check

Each packet was replayed without the model (`--backend replay --records .../records-1.jsonl`). The replay wrote `pred-2.jsonl` and `result-2.json`. For r1, D and E, `pred-2.jsonl` is byte-identical to `pred-1.jsonl`, and `result-2.json` is byte-identical to `result-1.json`.

## Files

Committed: the three `result-1.json` files, copied unchanged. They hold row IDs, labels, decisions and witness offsets, with no passage text.

| File | SHA-256 |
|---|---|
| `r1/result-1.json` | `293ca7f9828ba58d50129d2f505f08439c4c98a26b69b9d9ce03d014eb0b766c` |
| `d/result-1.json` | `7ad7463dfb2bfa64323c2f6152076fe0e920d692f17f1a460267e378296f352a` |
| `e/result-1.json` | `f48b30f007a5425ea3b80558e1b520f6d33c2bc326b46f260e4d214e6224014a` |

These stay local in `.local-evidence/reader-dev/<packet>/`, because they contain passage text or model output:

| File | SHA-256 |
|---|---|
| `r1/texts.jsonl` | `f333e99e88073e19d58e554e8c5fd86fd2094d5921c5c5737aa0c9705c62c88b` |
| `r1/decomposed-qwen27b/pred-1.jsonl` | `f7e795dbb9514d0e322d08be43b9e2c856460978eddfe8cd54b9a1f1b9e3fa77` |
| `r1/decomposed-qwen27b/records-1.jsonl` | `c7dce45d0eff60f28189884866de0d4abddc0d237841537e3ace1279e904f5ac` |
| `d/texts.jsonl` | `184f74e32e3d3967b29ebf84dbc5b2189f8313b112d13d09c7b82db51bfbe2e3` |
| `d/decomposed-qwen27b/pred-1.jsonl` | `a2d55ad287580711072464f6e3208fe8025d3e0cb17a406af77905e241404c5b` |
| `d/decomposed-qwen27b/records-1.jsonl` | `b06c1bb91e78256e6313d285f379e38ddadbe87061cc3790538dd6c143fce03e` |
| `e/texts.jsonl` | `dbcb0d79edbb80eefecf14f5e7cabe1352ffe7de4bd89749c5a16d56671bcac7` |
| `e/decomposed-qwen27b/pred-1.jsonl` | `013fb1119fe08924234bd190b7e70773ed3b3caf009b6d3daf78fbcea59a6130` |
| `e/decomposed-qwen27b/records-1.jsonl` | `983313200050a4395cbf00f4630fd41418fadf903bf12ca27b496766f77ee891` |

## Local gate

`py -3 -X utf8 scripts/laif_verify.py --full --base-ref origin/main` on this branch: **FAIL**, 946 tests, 1 failure, 2 skipped.

- **The failing test:** `test_cloud_backend.CloudBackendTests.test_benchmark_run_replays_offline_byte_identically`. It fails on its own as well.
- **The cause:** the test writes `live.jsonl` with `Path.write_text()`, which writes CRLF on Windows. The benchmark writes `replay.jsonl` as LF bytes. The cloud sessions run on Linux, where both are LF.
- **Where it came from:** the test arrived with #210. This branch changes only documentation and result JSON. The task forbids code changes, so the test was not fixed here.
- **Effect on this run:** none. The real replay check above compares files written by the same code path, and it is byte-identical.
- **Report changes:** the two report regenerations in the gate changed only line endings in `reports/`, and those were restored.

## Limits

- These are development scores on packets that informed the profile. They are not evidence of held-out accuracy.
- There are 60, 18 and 11 rows, so intervals are wide.
- Round 1 labels come from two Claude annotators and a Claude adjudicator. Agreement is same-model AI–AI agreement, not human reliability.
- The `decomposed` component guide paraphrases `LAIF_v1.2.txt`. It needs semantic review before any default or report use (PROGRESS, step 2).
- The model output is reproducible from the sealed records, not by rerunning.
- This is passage reading only. It is not certification, legal analysis or model-safety testing.
