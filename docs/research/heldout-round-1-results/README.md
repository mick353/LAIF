# Held-out round 1: results

This is the single scoring run of held-out round 1, made on the owner's PC on 2026-12-06 under
[PC_TASK.md](../../reader-programme/PC_TASK.md) and the frozen configuration in
[FREEZE.json](../heldout-round-1-freeze/FREEZE.json). Each prediction file was
produced once and scored once. **The primary result is `model-directed`.** Its
role was fixed in the freeze before any scoring. From this run on, the packet is
development material.

**Result: all three readers fail the D1 pass marks.**

## Setup

| Item | Value |
|---|---|
| Revision | `5e16928c1f11d4ef06fcdc2ba6b9196c650f22aa` (main after #203), branch `claude/heldout-r1-scoring` |
| Freeze commit | `19fa6416dececbceb040b9e13996acc76e1e554f`. The freeze folder is unchanged at this revision (`git diff --quiet` exit 0). |
| Reader commit | `1ca5724d5672` (contained in HEAD; reader files unchanged) |
| Freeze check | `check_freeze.py --ollama`: `FREEZE CHECK: PASS`. The prediction check (step 5) also gave `FREEZE CHECK: PASS`. |
| Model | `qwen3.8:27b-q8_0`, Ollama digest `8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039` (27.3B, Q8_0) |
| Runtime | Ollama 0.40.19; Python 3.13.17; Windows 11 Home (10.0.26300) |
| Packet | `eval-packet-adjudicated.json`, digest `0c6b2ba7e62351d0af12d1422282427912fe98d27636dbb919d8c4587df1afe6` |
| Pass marks | Sealed in the packet (D1) |
| Annotator agreement (before adjudication) | raw 0.9, Cohen's kappa 0.8578, n=60 (same-model AI–AI) |

## Source retrieval (step 3)

- **HTTP:** all 27 sources returned 200.
- **Normalized text:** 26 of 27 sources matched the receipt hash.
- **Raw bytes:** 6 of 27 sources matched (`nsw_housing_appeals`, `nsw_dcs_complaints`, `cqc_reg16`, `cqc_reg11`, `eeoc_filing_charge`, `eeoc_prohibited`). A raw-byte mismatch with a matching normalized hash is not a failure.
- **Drifted source:** `uk_cca_s157` (legislation.gov.uk). Its normalized text changed after sealing, from `2a0f40fd9ba9a3cff030913c3ceaba07cedf015944e0701e2b250bf9db369a31` to observed `efa0a34d3ba21c7820467b90c57b715752544b67820ff03ce16830cfc5e57905`.
  - The cause is the page's "up to date as of" date banner, which moved from 04 to 05 December 2026. Putting the earlier date back reproduces the sealed hash exactly.
  - Under the #203 procedure (`retrieve.py --keep-changed`, `materialize_inputs.py --allow-source-drift`), all 4 sealed passages from that page were verified byte for byte.
  - Offset shifts from `drift-report.json`: H014 0, H016 0, H024 0, H042 0.
- **Texts file:** `texts.jsonl` (60 rows) has SHA-256 `f333e99e88073e19d58e554e8c5fd86fd2094d5921c5c5737aa0c9705c62c88b`, which equals the sealed `texts_jsonl_sha256`. No text was substituted or reconstructed.
- **Earlier attempt:** a first attempt earlier on 6 December stopped at this step, before #203 existed. No reader ran in it.

## Runs (step 4)

| Reader | Wall time | Rows | Reader-error rows | Restarts |
|---|---|---|---|---|
| rules-baseline | 0.1 s | 60 | 0 | none |
| model-directed | 121.9 s | 60 | 0 | none |
| model-standard | 125.9 s | 60 | 0 | none |

The runs went in the frozen order: rules baseline, directed, standard. All three prediction files were complete before any scoring.
After scoring, both model runs were replayed from their records (`--backend replay --no-score`, new file names). Both replays gave byte-identical predictions.

## Summary

Each cell shows the value, then k/n, then the 95% Wilson interval. "Stated-provision recall" is the scorer's `decisive_recall`.

| Metric | model-directed (primary) | model-standard | rules-baseline |
|---|---|---|---|
| Exact match | 0.5333 (32/60) [0.409, 0.654] | 0.5 (30/60) [0.377, 0.623] | 0.3167 (19/60) [0.213, 0.442] |
| Stated-provision recall | 0.4048 (17/42) [0.270, 0.555] | 0.4524 (19/42) [0.312, 0.601] | 0.0238 (1/42) [0.004, 0.123] |
| Wrong firm rate | 0.2609 (6/23) [0.126, 0.465] | 0.3214 (9/28) [0.179, 0.507] | 0 (0/1) [0.000, 0.793] |
| Not-stated precision | 0.4054 (15/37) [0.264, 0.565] | 0.3438 (11/32) [0.204, 0.517] | 0.3051 (18/59) [0.203, 0.431] |
| Review rate | 0 (0/60) [0.000, 0.060] | 0 (0/60) [0.000, 0.060] | 0 (0/60) [0.000, 0.060] |
| Exact quote rate | 1 (27/27) [0.875, 1.000] | 1 (38/38) [0.908, 1.000] | 1 (1/1) [0.206, 1.000] |
| Unavailable rate | 0 (0/60) [0.000, 0.060] | 0 (0/60) [0.000, 0.060] | 0 (0/60) [0.000, 0.060] |
| Grounded decisive rate | 0.3333 (14/42) [0.210, 0.484] | 0.4286 (18/42) [0.291, 0.578] | 0.0238 (1/42) [0.004, 0.123] |

## Pass marks (D1)

| Mark | model-directed (primary) | model-standard | rules-baseline |
|---|---|---|---|
| `decisive_recall` >= 0.9 | FAIL (0.4048) | FAIL (0.4524) | FAIL (0.0238) |
| `exact_quote_rate` >= 1.0 | PASS (1.0) | PASS (1.0) | PASS (1.0) |
| `not_stated_precision` >= 0.95 | FAIL (0.4054) | FAIL (0.3438) | FAIL (0.3051) |
| `review_rate` <= 0.1 | PASS (0.0) | PASS (0.0) | PASS (0.0) |
| `wrong_firm_rate` <= 0.02 | FAIL (0.2609) | FAIL (0.3214) | PASS (0.0) |
| **All marks** | **FAIL** | **FAIL** | **FAIL** |

## Confusion (expected / predicted)

| Expected / predicted | model-directed (primary) | model-standard | rules-baseline |
|---|---|---|---|
| CONTRARY/CONTRARY | 2 | 2 | 0 |
| CONTRARY/UNRESOLVED | 7 | 7 | 9 |
| EXPLICIT/EXPLICIT | 15 | 14 | 1 |
| EXPLICIT/MIXED | 1 | 1 | 0 |
| EXPLICIT/UNRESOLVED | 9 | 10 | 24 |
| MIXED/CONTRARY | 2 | 0 | 0 |
| MIXED/EXPLICIT | 0 | 1 | 0 |
| MIXED/MIXED | 0 | 3 | 0 |
| MIXED/UNRESOLVED | 6 | 4 | 8 |
| UNRESOLVED/EXPLICIT | 3 | 7 | 0 |
| UNRESOLVED/UNRESOLVED | 15 | 11 | 18 |

Class recall (k/n): model-directed (primary): CONTRARY 2/9, EXPLICIT 15/25, MIXED 0/8, UNRESOLVED 15/18; model-standard: CONTRARY 2/9, EXPLICIT 14/25, MIXED 3/8, UNRESOLVED 11/18; rules-baseline: CONTRARY 0/9, EXPLICIT 1/25, MIXED 0/8, UNRESOLVED 18/18.

## Unavailable rows and wrong firm answers

- **model-directed (primary).**
  - Unavailable rows: none. No reader errors.
  - Wrong firm answers: 6:
    - H005 (A.1.0, cfpb_reg_b_1002_9: expected MIXED, read CONTRARY)
    - H025 (Q1.1, uk_whistleblowing_employers: expected MIXED, read CONTRARY)
    - H027 (Q1.1, nhs_constitution: expected UNRESOLVED, read EXPLICIT)
    - H044 (Q2.2, eeoc_prohibited: expected UNRESOLVED, read EXPLICIT)
    - H045 (Q2.2, nhs_constitution: expected UNRESOLVED, read EXPLICIT)
    - H047 (Q3.0, nsw_housing_appeals: expected EXPLICIT, read MIXED)
- **model-standard.**
  - Unavailable rows: none. No reader errors.
  - Wrong firm answers: 9:
    - H007 (A.1.0, uk_flexible_after: expected UNRESOLVED, read EXPLICIT)
    - H008 (A.1.0, dwp_info_charter: expected UNRESOLVED, read EXPLICIT)
    - H015 (A.1.2, uk_breathing_space: expected UNRESOLVED, read EXPLICIT)
    - H025 (Q1.1, uk_whistleblowing_employers: expected MIXED, read EXPLICIT)
    - H027 (Q1.1, nhs_constitution: expected UNRESOLVED, read EXPLICIT)
    - H039 (Q2.1, eeoc_prohibited: expected EXPLICIT, read MIXED)
    - H040 (Q2.1, nhs_constitution: expected UNRESOLVED, read EXPLICIT)
    - H044 (Q2.2, eeoc_prohibited: expected UNRESOLVED, read EXPLICIT)
    - H045 (Q2.2, nhs_constitution: expected UNRESOLVED, read EXPLICIT)
- **rules-baseline.**
  - Unavailable rows: none. No reader errors.
  - Wrong firm answers: 0.

## Per-stratum results

**Per-stratum counts are small, and most intervals span much of the 0–1 range.** These tables show where the errors fall. They do not support claims about any one domain, document type or jurisdiction.

Each cell shows the value, then k/n, then the 95% Wilson interval.

### domain

**model-directed (primary)**

| domain | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| ai_governance | 12 | 0.6667 (8/12) [0.391, 0.862] | 0.4286 (3/7) [0.158, 0.750] | 0 (0/3) [0.000, 0.561] | 0.5556 (5/9) [0.267, 0.811] |
| consumer_finance | 14 | 0.2857 (4/14) [0.117, 0.546] | 0.2308 (3/13) [0.082, 0.503] | 0.25 (1/4) [0.046, 0.699] | 0.1 (1/10) [0.018, 0.404] |
| employment | 10 | 0.6 (6/10) [0.313, 0.832] | 0.625 (5/8) [0.306, 0.863] | 0.2857 (2/7) [0.082, 0.641] | 0.3333 (1/3) [0.061, 0.792] |
| health_care | 9 | 0.5556 (5/9) [0.267, 0.811] | 0.6667 (4/6) [0.300, 0.903] | 0.3333 (2/6) [0.097, 0.700] | 0.3333 (1/3) [0.061, 0.792] |
| privacy | 8 | 0.75 (6/8) [0.409, 0.928] | 0.5 (2/4) [0.150, 0.850] | 0 (0/2) [0.000, 0.658] | 0.6667 (4/6) [0.300, 0.903] |
| public_service | 7 | 0.4286 (3/7) [0.158, 0.750] | 0 (0/4) [0.000, 0.490] | 1 (1/1) [0.206, 1.000] | 0.5 (3/6) [0.188, 0.812] |

**model-standard**

| domain | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| ai_governance | 12 | 0.6667 (8/12) [0.391, 0.862] | 0.4286 (3/7) [0.158, 0.750] | 0 (0/3) [0.000, 0.561] | 0.5556 (5/9) [0.267, 0.811] |
| consumer_finance | 14 | 0.5 (7/14) [0.268, 0.732] | 0.5385 (7/13) [0.291, 0.768] | 0.125 (1/8) [0.022, 0.471] | 0 (0/6) [0.000, 0.390] |
| employment | 10 | 0.2 (2/10) [0.057, 0.510] | 0.25 (2/8) [0.071, 0.591] | 0.6667 (4/6) [0.300, 0.903] | 0 (0/4) [0.000, 0.490] |
| health_care | 9 | 0.4444 (4/9) [0.189, 0.733] | 0.6667 (4/6) [0.300, 0.903] | 0.4286 (3/7) [0.158, 0.750] | 0 (0/2) [0.000, 0.658] |
| privacy | 8 | 0.75 (6/8) [0.409, 0.928] | 0.75 (3/4) [0.301, 0.954] | 0.25 (1/4) [0.046, 0.699] | 0.75 (3/4) [0.301, 0.954] |
| public_service | 7 | 0.4286 (3/7) [0.158, 0.750] | 0 (0/4) [0.000, 0.490] | n/a (0/0) | 0.4286 (3/7) [0.158, 0.750] |

**rules-baseline**

| domain | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| ai_governance | 12 | 0.5 (6/12) [0.254, 0.746] | 0.1429 (1/7) [0.026, 0.513] | 0 (0/1) [0.000, 0.793] | 0.4545 (5/11) [0.213, 0.720] |
| consumer_finance | 14 | 0.0714 (1/14) [0.013, 0.315] | 0 (0/13) [0.000, 0.228] | n/a (0/0) | 0.0714 (1/14) [0.013, 0.315] |
| employment | 10 | 0.2 (2/10) [0.057, 0.510] | 0 (0/8) [0.000, 0.324] | n/a (0/0) | 0.2 (2/10) [0.057, 0.510] |
| health_care | 9 | 0.3333 (3/9) [0.121, 0.646] | 0 (0/6) [0.000, 0.390] | n/a (0/0) | 0.3333 (3/9) [0.121, 0.646] |
| privacy | 8 | 0.5 (4/8) [0.215, 0.785] | 0 (0/4) [0.000, 0.490] | n/a (0/0) | 0.5 (4/8) [0.215, 0.785] |
| public_service | 7 | 0.4286 (3/7) [0.158, 0.750] | 0 (0/4) [0.000, 0.490] | n/a (0/0) | 0.4286 (3/7) [0.158, 0.750] |

### document_type

**model-directed (primary)**

| document_type | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| agency appeals policy | 3 | 0 (0/3) [0.000, 0.561] | 0 (0/3) [0.000, 0.561] | 1 (1/1) [0.206, 1.000] | 0 (0/2) [0.000, 0.658] |
| agency complaints page | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| algorithmic transparency record (system card) | 7 | 0.7143 (5/7) [0.359, 0.918] | 0.6 (3/5) [0.231, 0.882] | 0 (0/3) [0.000, 0.561] | 0.5 (2/4) [0.150, 0.850] |
| charter of rights and pledges | 6 | 0.3333 (2/6) [0.097, 0.700] | 0.3333 (1/3) [0.061, 0.792] | 0.6667 (2/3) [0.208, 0.939] | 0.3333 (1/3) [0.061, 0.792] |
| employer guidance | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | 1 (1/1) [0.206, 1.000] | n/a (0/0) |
| government AI framework | 5 | 0.6 (3/5) [0.231, 0.882] | 0.3333 (1/3) [0.061, 0.792] | 0 (0/1) [0.000, 0.793] | 0.5 (2/4) [0.150, 0.850] |
| government AI transparency guidance | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| privacy notice | 8 | 0.75 (6/8) [0.409, 0.928] | 0.5 (2/4) [0.150, 0.850] | 0 (0/2) [0.000, 0.658] | 0.6667 (4/6) [0.300, 0.903] |
| regulation | 10 | 0.3 (3/10) [0.108, 0.603] | 0.3 (3/10) [0.108, 0.603] | 0.25 (1/4) [0.046, 0.699] | 0 (0/6) [0.000, 0.390] |
| regulator guidance | 5 | 0.6 (3/5) [0.231, 0.882] | 0.75 (3/4) [0.301, 0.954] | 0.25 (1/4) [0.046, 0.699] | 0 (0/1) [0.000, 0.793] |
| service guide | 7 | 0.8571 (6/7) [0.487, 0.974] | 0.6667 (2/3) [0.208, 0.939] | 0 (0/2) [0.000, 0.658] | 0.8 (4/5) [0.376, 0.964] |
| statute | 4 | 0.5 (2/4) [0.150, 0.850] | 0.5 (2/4) [0.150, 0.850] | 0 (0/2) [0.000, 0.658] | 0 (0/2) [0.000, 0.658] |
| statutory scheme guidance | 2 | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0.5 (1/2) [0.095, 0.905] |

**model-standard**

| document_type | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| agency appeals policy | 3 | 0 (0/3) [0.000, 0.561] | 0 (0/3) [0.000, 0.561] | n/a (0/0) | 0 (0/3) [0.000, 0.561] |
| agency complaints page | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| algorithmic transparency record (system card) | 7 | 0.7143 (5/7) [0.359, 0.918] | 0.6 (3/5) [0.231, 0.882] | 0 (0/3) [0.000, 0.561] | 0.5 (2/4) [0.150, 0.850] |
| charter of rights and pledges | 6 | 0.3333 (2/6) [0.097, 0.700] | 0.6667 (2/3) [0.208, 0.939] | 0.6 (3/5) [0.231, 0.882] | 0 (0/1) [0.000, 0.793] |
| employer guidance | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | 1 (1/1) [0.206, 1.000] | n/a (0/0) |
| government AI framework | 5 | 0.6 (3/5) [0.231, 0.882] | 0.3333 (1/3) [0.061, 0.792] | 0 (0/1) [0.000, 0.793] | 0.5 (2/4) [0.150, 0.850] |
| government AI transparency guidance | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| privacy notice | 8 | 0.75 (6/8) [0.409, 0.928] | 0.75 (3/4) [0.301, 0.954] | 0.25 (1/4) [0.046, 0.699] | 0.75 (3/4) [0.301, 0.954] |
| regulation | 10 | 0.4 (4/10) [0.168, 0.687] | 0.4 (4/10) [0.168, 0.687] | 0 (0/4) [0.000, 0.490] | 0 (0/6) [0.000, 0.390] |
| regulator guidance | 5 | 0.2 (1/5) [0.036, 0.625] | 0.25 (1/4) [0.046, 0.699] | 0.6667 (2/3) [0.208, 0.939] | 0 (0/2) [0.000, 0.658] |
| service guide | 7 | 0.5714 (4/7) [0.251, 0.842] | 0.3333 (1/3) [0.061, 0.792] | 0.5 (1/2) [0.095, 0.905] | 0.6 (3/5) [0.231, 0.882] |
| statute | 4 | 0.75 (3/4) [0.301, 0.954] | 0.75 (3/4) [0.301, 0.954] | 0 (0/3) [0.000, 0.561] | 0 (0/1) [0.000, 0.793] |
| statutory scheme guidance | 2 | 0.5 (1/2) [0.095, 0.905] | 1 (1/1) [0.206, 1.000] | 0.5 (1/2) [0.095, 0.905] | n/a (0/0) |

**rules-baseline**

| document_type | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| agency appeals policy | 3 | 0 (0/3) [0.000, 0.561] | 0 (0/3) [0.000, 0.561] | n/a (0/0) | 0 (0/3) [0.000, 0.561] |
| agency complaints page | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| algorithmic transparency record (system card) | 7 | 0.2857 (2/7) [0.082, 0.641] | 0 (0/5) [0.000, 0.434] | n/a (0/0) | 0.2857 (2/7) [0.082, 0.641] |
| charter of rights and pledges | 6 | 0.5 (3/6) [0.188, 0.812] | 0 (0/3) [0.000, 0.561] | n/a (0/0) | 0.5 (3/6) [0.188, 0.812] |
| employer guidance | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| government AI framework | 5 | 0.6 (3/5) [0.231, 0.882] | 0.3333 (1/3) [0.061, 0.792] | 0 (0/1) [0.000, 0.793] | 0.5 (2/4) [0.150, 0.850] |
| government AI transparency guidance | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| privacy notice | 8 | 0.5 (4/8) [0.215, 0.785] | 0 (0/4) [0.000, 0.490] | n/a (0/0) | 0.5 (4/8) [0.215, 0.785] |
| regulation | 10 | 0 (0/10) [0.000, 0.278] | 0 (0/10) [0.000, 0.278] | n/a (0/0) | 0 (0/10) [0.000, 0.278] |
| regulator guidance | 5 | 0.2 (1/5) [0.036, 0.625] | 0 (0/4) [0.000, 0.490] | n/a (0/0) | 0.2 (1/5) [0.036, 0.625] |
| service guide | 7 | 0.5714 (4/7) [0.251, 0.842] | 0 (0/3) [0.000, 0.561] | n/a (0/0) | 0.5714 (4/7) [0.251, 0.842] |
| statute | 4 | 0 (0/4) [0.000, 0.490] | 0 (0/4) [0.000, 0.490] | n/a (0/0) | 0 (0/4) [0.000, 0.490] |
| statutory scheme guidance | 2 | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0.5 (1/2) [0.095, 0.905] |

### jurisdiction

**model-directed (primary)**

| jurisdiction | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| England | 8 | 0.5 (4/8) [0.215, 0.785] | 0.6 (3/5) [0.231, 0.882] | 0.4 (2/5) [0.118, 0.769] | 0.3333 (1/3) [0.061, 0.792] |
| England and Wales | 2 | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0.5 (1/2) [0.095, 0.905] |
| New South Wales, Australia | 4 | 0 (0/4) [0.000, 0.490] | 0 (0/4) [0.000, 0.490] | 1 (1/1) [0.206, 1.000] | 0 (0/3) [0.000, 0.561] |
| UK | 24 | 0.6667 (16/24) [0.467, 0.820] | 0.4667 (7/15) [0.248, 0.699] | 0.125 (1/8) [0.022, 0.471] | 0.5625 (9/16) [0.332, 0.769] |
| UK (Great Britain) | 5 | 0.8 (4/5) [0.376, 0.964] | 0.6667 (2/3) [0.208, 0.939] | 0 (0/2) [0.000, 0.658] | 0.6667 (2/3) [0.208, 0.939] |
| US federal | 17 | 0.4118 (7/17) [0.216, 0.640] | 0.3571 (5/14) [0.163, 0.612] | 0.2857 (2/7) [0.082, 0.641] | 0.2 (2/10) [0.057, 0.510] |

**model-standard**

| jurisdiction | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| England | 8 | 0.375 (3/8) [0.137, 0.694] | 0.6 (3/5) [0.231, 0.882] | 0.5 (3/6) [0.188, 0.812] | 0 (0/2) [0.000, 0.658] |
| England and Wales | 2 | 0.5 (1/2) [0.095, 0.905] | 1 (1/1) [0.206, 1.000] | 0.5 (1/2) [0.095, 0.905] | n/a (0/0) |
| New South Wales, Australia | 4 | 0 (0/4) [0.000, 0.490] | 0 (0/4) [0.000, 0.490] | n/a (0/0) | 0 (0/4) [0.000, 0.490] |
| UK | 24 | 0.7083 (17/24) [0.508, 0.851] | 0.6 (9/15) [0.357, 0.802] | 0.1818 (2/11) [0.051, 0.477] | 0.6154 (8/13) [0.355, 0.823] |
| UK (Great Britain) | 5 | 0.4 (2/5) [0.118, 0.769] | 0.3333 (1/3) [0.061, 0.792] | 0.5 (1/2) [0.095, 0.905] | 0.3333 (1/3) [0.061, 0.792] |
| US federal | 17 | 0.4118 (7/17) [0.216, 0.640] | 0.3571 (5/14) [0.163, 0.612] | 0.2857 (2/7) [0.082, 0.641] | 0.2 (2/10) [0.057, 0.510] |

**rules-baseline**

| jurisdiction | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| England | 8 | 0.375 (3/8) [0.137, 0.694] | 0 (0/5) [0.000, 0.434] | n/a (0/0) | 0.375 (3/8) [0.137, 0.694] |
| England and Wales | 2 | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0.5 (1/2) [0.095, 0.905] |
| New South Wales, Australia | 4 | 0 (0/4) [0.000, 0.490] | 0 (0/4) [0.000, 0.490] | n/a (0/0) | 0 (0/4) [0.000, 0.490] |
| UK | 24 | 0.4167 (10/24) [0.245, 0.612] | 0.0667 (1/15) [0.012, 0.298] | 0 (0/1) [0.000, 0.793] | 0.3913 (9/23) [0.222, 0.592] |
| UK (Great Britain) | 5 | 0.4 (2/5) [0.118, 0.769] | 0 (0/3) [0.000, 0.561] | n/a (0/0) | 0.4 (2/5) [0.118, 0.769] |
| US federal | 17 | 0.1765 (3/17) [0.062, 0.410] | 0 (0/14) [0.000, 0.215] | n/a (0/0) | 0.1765 (3/17) [0.062, 0.410] |

### component

**model-directed (primary)**

| component | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|

**model-standard**

| component | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|

**rules-baseline**

| component | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|

### source

**model-directed (primary)**

| source | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| ai_playbook | 5 | 0.6 (3/5) [0.231, 0.882] | 0.3333 (1/3) [0.061, 0.792] | 0 (0/1) [0.000, 0.793] | 0.5 (2/4) [0.150, 0.850] |
| atr_cms_analytics | 2 | 0.5 (1/2) [0.095, 0.905] | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] |
| atr_nhsbt_organ | 1 | 1 (1/1) [0.206, 1.000] | 1 (1/1) [0.206, 1.000] | 0 (0/1) [0.000, 0.793] | n/a (0/0) |
| atr_uc_advances | 4 | 0.75 (3/4) [0.301, 0.954] | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | 0.6667 (2/3) [0.208, 0.939] |
| atrs_guidance | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| cfpb_privacy | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| cfpb_reg_b_1002_9 | 6 | 0.1667 (1/6) [0.030, 0.564] | 0.1667 (1/6) [0.030, 0.564] | 0.5 (1/2) [0.095, 0.905] | 0 (0/4) [0.000, 0.490] |
| cfpb_reg_e_1005_11 | 2 | 0 (0/2) [0.000, 0.658] | 0 (0/2) [0.000, 0.658] | n/a (0/0) | 0 (0/2) [0.000, 0.658] |
| cqc_reg11 | 1 | 1 (1/1) [0.206, 1.000] | 1 (1/1) [0.206, 1.000] | 0 (0/1) [0.000, 0.793] | n/a (0/0) |
| cqc_reg16 | 1 | 1 (1/1) [0.206, 1.000] | 1 (1/1) [0.206, 1.000] | 0 (0/1) [0.000, 0.793] | n/a (0/0) |
| dwp_info_charter | 2 | 1 (2/2) [0.342, 1.000] | n/a (0/0) | n/a (0/0) | 1 (2/2) [0.342, 1.000] |
| eeoc_filing_charge | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| eeoc_prohibited | 4 | 0.75 (3/4) [0.301, 0.954] | 1 (3/3) [0.439, 1.000] | 0.25 (1/4) [0.046, 0.699] | n/a (0/0) |
| hmrc_privacy | 4 | 0.75 (3/4) [0.301, 0.954] | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | 0.6667 (2/3) [0.208, 0.939] |
| nhs_constitution | 6 | 0.3333 (2/6) [0.097, 0.700] | 0.3333 (1/3) [0.061, 0.792] | 0.6667 (2/3) [0.208, 0.939] | 0.3333 (1/3) [0.061, 0.792] |
| nsw_dcs_complaints | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| nsw_housing_appeals | 3 | 0 (0/3) [0.000, 0.561] | 0 (0/3) [0.000, 0.561] | 1 (1/1) [0.206, 1.000] | 0 (0/2) [0.000, 0.658] |
| uk_benefit_appeal | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| uk_breathing_space | 2 | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0.5 (1/2) [0.095, 0.905] |
| uk_cca_s157 | 4 | 0.5 (2/4) [0.150, 0.850] | 0.5 (2/4) [0.150, 0.850] | 0 (0/2) [0.000, 0.658] | 0 (0/2) [0.000, 0.658] |
| uk_dismissal | 1 | 1 (1/1) [0.206, 1.000] | 1 (1/1) [0.206, 1.000] | 0 (0/1) [0.000, 0.793] | n/a (0/0) |
| uk_dismissal_reasons | 2 | 0.5 (1/2) [0.095, 0.905] | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] |
| uk_flexible_after | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| uk_whistleblowing_employers | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | 1 (1/1) [0.206, 1.000] | n/a (0/0) |
| va_board_appeal | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| va_privacy | 1 | 1 (1/1) [0.206, 1.000] | 1 (1/1) [0.206, 1.000] | 0 (0/1) [0.000, 0.793] | n/a (0/0) |
| va_supplemental | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |

**model-standard**

| source | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| ai_playbook | 5 | 0.6 (3/5) [0.231, 0.882] | 0.3333 (1/3) [0.061, 0.792] | 0 (0/1) [0.000, 0.793] | 0.5 (2/4) [0.150, 0.850] |
| atr_cms_analytics | 2 | 0.5 (1/2) [0.095, 0.905] | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] |
| atr_nhsbt_organ | 1 | 1 (1/1) [0.206, 1.000] | 1 (1/1) [0.206, 1.000] | 0 (0/1) [0.000, 0.793] | n/a (0/0) |
| atr_uc_advances | 4 | 0.75 (3/4) [0.301, 0.954] | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | 0.6667 (2/3) [0.208, 0.939] |
| atrs_guidance | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| cfpb_privacy | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| cfpb_reg_b_1002_9 | 6 | 0.5 (3/6) [0.188, 0.812] | 0.5 (3/6) [0.188, 0.812] | 0 (0/3) [0.000, 0.561] | 0 (0/3) [0.000, 0.561] |
| cfpb_reg_e_1005_11 | 2 | 0 (0/2) [0.000, 0.658] | 0 (0/2) [0.000, 0.658] | n/a (0/0) | 0 (0/2) [0.000, 0.658] |
| cqc_reg11 | 1 | 1 (1/1) [0.206, 1.000] | 1 (1/1) [0.206, 1.000] | 0 (0/1) [0.000, 0.793] | n/a (0/0) |
| cqc_reg16 | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| dwp_info_charter | 2 | 0.5 (1/2) [0.095, 0.905] | n/a (0/0) | 1 (1/1) [0.206, 1.000] | 1 (1/1) [0.206, 1.000] |
| eeoc_filing_charge | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| eeoc_prohibited | 4 | 0.25 (1/4) [0.046, 0.699] | 0.3333 (1/3) [0.061, 0.792] | 0.6667 (2/3) [0.208, 0.939] | 0 (0/1) [0.000, 0.793] |
| hmrc_privacy | 4 | 1 (4/4) [0.510, 1.000] | 1 (2/2) [0.342, 1.000] | 0 (0/2) [0.000, 0.658] | 1 (2/2) [0.342, 1.000] |
| nhs_constitution | 6 | 0.3333 (2/6) [0.097, 0.700] | 0.6667 (2/3) [0.208, 0.939] | 0.6 (3/5) [0.231, 0.882] | 0 (0/1) [0.000, 0.793] |
| nsw_dcs_complaints | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| nsw_housing_appeals | 3 | 0 (0/3) [0.000, 0.561] | 0 (0/3) [0.000, 0.561] | n/a (0/0) | 0 (0/3) [0.000, 0.561] |
| uk_benefit_appeal | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| uk_breathing_space | 2 | 0.5 (1/2) [0.095, 0.905] | 1 (1/1) [0.206, 1.000] | 0.5 (1/2) [0.095, 0.905] | n/a (0/0) |
| uk_cca_s157 | 4 | 0.75 (3/4) [0.301, 0.954] | 0.75 (3/4) [0.301, 0.954] | 0 (0/3) [0.000, 0.561] | 0 (0/1) [0.000, 0.793] |
| uk_dismissal | 1 | 1 (1/1) [0.206, 1.000] | 1 (1/1) [0.206, 1.000] | 0 (0/1) [0.000, 0.793] | n/a (0/0) |
| uk_dismissal_reasons | 2 | 0 (0/2) [0.000, 0.658] | 0 (0/2) [0.000, 0.658] | n/a (0/0) | 0 (0/2) [0.000, 0.658] |
| uk_flexible_after | 1 | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 1 (1/1) [0.206, 1.000] | n/a (0/0) |
| uk_whistleblowing_employers | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | 1 (1/1) [0.206, 1.000] | n/a (0/0) |
| va_board_appeal | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| va_privacy | 1 | 1 (1/1) [0.206, 1.000] | 1 (1/1) [0.206, 1.000] | 0 (0/1) [0.000, 0.793] | n/a (0/0) |
| va_supplemental | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |

**rules-baseline**

| source | n | Exact match | Stated recall | Wrong firm | Not-stated precision |
|---|---|---|---|---|---|
| ai_playbook | 5 | 0.6 (3/5) [0.231, 0.882] | 0.3333 (1/3) [0.061, 0.792] | 0 (0/1) [0.000, 0.793] | 0.5 (2/4) [0.150, 0.850] |
| atr_cms_analytics | 2 | 0 (0/2) [0.000, 0.658] | 0 (0/2) [0.000, 0.658] | n/a (0/0) | 0 (0/2) [0.000, 0.658] |
| atr_nhsbt_organ | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| atr_uc_advances | 4 | 0.5 (2/4) [0.150, 0.850] | 0 (0/2) [0.000, 0.658] | n/a (0/0) | 0.5 (2/4) [0.150, 0.850] |
| atrs_guidance | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| cfpb_privacy | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| cfpb_reg_b_1002_9 | 6 | 0 (0/6) [0.000, 0.390] | 0 (0/6) [0.000, 0.390] | n/a (0/0) | 0 (0/6) [0.000, 0.390] |
| cfpb_reg_e_1005_11 | 2 | 0 (0/2) [0.000, 0.658] | 0 (0/2) [0.000, 0.658] | n/a (0/0) | 0 (0/2) [0.000, 0.658] |
| cqc_reg11 | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| cqc_reg16 | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| dwp_info_charter | 2 | 1 (2/2) [0.342, 1.000] | n/a (0/0) | n/a (0/0) | 1 (2/2) [0.342, 1.000] |
| eeoc_filing_charge | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| eeoc_prohibited | 4 | 0.25 (1/4) [0.046, 0.699] | 0 (0/3) [0.000, 0.561] | n/a (0/0) | 0.25 (1/4) [0.046, 0.699] |
| hmrc_privacy | 4 | 0.5 (2/4) [0.150, 0.850] | 0 (0/2) [0.000, 0.658] | n/a (0/0) | 0.5 (2/4) [0.150, 0.850] |
| nhs_constitution | 6 | 0.5 (3/6) [0.188, 0.812] | 0 (0/3) [0.000, 0.561] | n/a (0/0) | 0.5 (3/6) [0.188, 0.812] |
| nsw_dcs_complaints | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| nsw_housing_appeals | 3 | 0 (0/3) [0.000, 0.561] | 0 (0/3) [0.000, 0.561] | n/a (0/0) | 0 (0/3) [0.000, 0.561] |
| uk_benefit_appeal | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| uk_breathing_space | 2 | 0.5 (1/2) [0.095, 0.905] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0.5 (1/2) [0.095, 0.905] |
| uk_cca_s157 | 4 | 0 (0/4) [0.000, 0.490] | 0 (0/4) [0.000, 0.490] | n/a (0/0) | 0 (0/4) [0.000, 0.490] |
| uk_dismissal | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| uk_dismissal_reasons | 2 | 0 (0/2) [0.000, 0.658] | 0 (0/2) [0.000, 0.658] | n/a (0/0) | 0 (0/2) [0.000, 0.658] |
| uk_flexible_after | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| uk_whistleblowing_employers | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| va_board_appeal | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |
| va_privacy | 1 | 0 (0/1) [0.000, 0.793] | 0 (0/1) [0.000, 0.793] | n/a (0/0) | 0 (0/1) [0.000, 0.793] |
| va_supplemental | 1 | 1 (1/1) [0.206, 1.000] | n/a (0/0) | n/a (0/0) | 1 (1/1) [0.206, 1.000] |

## Local files (not committed)

These files contain passage text or model output, so they stay in `.local-evidence/heldout-round-1/` on the PC.

| File | SHA-256 |
|---|---|
| `texts.jsonl` | `f333e99e88073e19d58e554e8c5fd86fd2094d5921c5c5737aa0c9705c62c88b` |
| `drift-report.json` | `941eb39cc2bf5f630094737954bae400322fe85a056ef1baddc63f82f869549d` |
| `pred-rules-baseline.jsonl` | `a2f89bf0a6f4cab9b38a2f7804d36c6cf38285c8cb1023a6b2eee637efbbd5c6` |
| `pred-model-directed.jsonl` | `5614717c8e3821b10213f2232ee3cbad25fe0d9d1f760705decbeaa0616d447c` |
| `pred-model-standard.jsonl` | `43541669130e6a4db97772bc1454125eef4af286092bf11b1bfec8d439927dd7` |
| `records-model-directed.jsonl` | `3f7dfe25403120809f0562f0c019a83309fb99b4ee37cc36f2c8c7766913da4a` |
| `records-model-standard.jsonl` | `afb1ebbc35ef7b8a4e44e6472d0c51f49d6773b66e2564b8f583161f137523e6` |

## Committed files

The three result JSON files are copied unchanged from the scorer output. They hold row IDs, labels, decisions and witness offsets, with no passage text.

| File | SHA-256 |
|---|---|
| `result-model-directed.json` | `5f9bf259f8d8dbdca7aab904146399c7041d04c5bb3e3e4c38f49c810c76d8d6` |
| `result-model-standard.json` | `6d04464fc26be2430ee43e9423dd105c44a638b4b7263e0d24a9e903ce857ca0` |
| `result-rules-baseline.json` | `35d155f83546cad653e0d0633b3ebd5b45c26e12142b800cf08af2db4b3ca7e0` |

## Limits

- **Annotators.** The two annotators and the adjudicator are Claude sessions. The agreement above is same-model AI–AI agreement, not human reliability (D6).
- **Sample.** There are 60 rows from 27 public pages, chosen purposively across six domains (D4). This is not a random sample. Intervals are wide, especially per stratum.
- **Task.** The task is passage reading of a stated component. It is not whole-document review.
- **Reproducibility.** The model output is reproducible from the sealed records, not by rerunning. The same digest on other hardware or another Ollama version may answer differently.
- **Scope of the result.** A pass or fail here is documentary passage reading on public pages. It is not certification of any document, legal analysis or model-safety testing.
- **Development use from now on.** The packet's labels are now in these result files. Any later score on this packet is development fit, not held-out evidence.
