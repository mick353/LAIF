# Provision reader: held-out replay

30 November 2026. Author: Claude (coding agent), working for the repository
owner. No detector code was changed. This note records a replay of three
frozen revisions of the automatic documentary rule reader on packets A
(official rows), C, D and E. Each packet keeps its own denominator. These are
exact-match counts on small, purposely selected, single-evaluator samples.
They are not population accuracy.

| Label | Revision | Role |
|---|---|---|
| Baseline | `bc4b2be6448ceb7a2f11f32c5b875ee86a98c8c8` | `main` |
| Draft #151 | `cf44f0394bc5f0d17e7e55bc120ee5552047ae81` | Corrective rules |
| Candidate | `c1b7352cb9d5ddbf61e950bfd75579de81e99f7e` | Provision reader (development record in draft PR #176; not merged) |

## Headline

Exact matches over the full denominator. Unavailable rows count as misses.

| Packet (denominator) | Route | Baseline | #151 | Candidate |
|---|---|---:|---:|---:|
| A official (21) | Document processor | 0/21 | 19/21 | 2/21 |
| A official (21) | Text treated as eligible | 7/21 | 20/21 | 11/21 |
| C (22, 3 unavailable) | Document processor | 0/22 | 5/22 | 1/22 |
| C (22, 3 unavailable) | Text treated as eligible | 4/22 | 5/22 | 6/22 |
| D (18) | Document processor | 4/18 | 6/18 | 3/18 |
| D (18) | Text treated as eligible | 6/18 | 6/18 | 6/18 |
| E (11) | Document processor | 2/11 | 4/11 | 2/11 |
| E (11) | Text treated as eligible | 4/11 | 4/11 | 2/11 |

For reference only, packet A's 12 synthetic rows were candidate development
material and are not held out for it. Results: baseline 0/12 document and 2/12
eligible; #151 11/12 and 11/12; candidate 0/12 and 12/12.

### Exposure caveats

- **Candidate.** According to its development record, it was built on packet B
  and packet A's synthetic rows only. Packets C, D, E and A's official rows are
  held out for it.
- **#151.** These packets are not all held out for #151. Its ancestry includes
  `ea588789`, which packet A's report describes as a development replay made
  after developers had access to packet A. It also includes `4031221`, the
  candidate that packet C evaluated. On all 22 packet C judgments, `cf44f03`
  returns decisions identical to `4031221`. The high packet A score for #151
  should therefore not be read as held-out performance.
- **Shared document gate.** The candidate branches from `bc4b2be` and keeps
  main's document-level evidence gate. On short passages, that gate withholds
  judgment ("gated") on most rows. The document-processor route mainly measures
  the gate, so the candidate stays close to baseline on it. #151 changed the
  gate, so its document route reaches the judge on most rows.

## Confusion by expected class

Cells show correct/total per expected class, followed by the off-diagonal
outcomes. `gated` means the document gate withheld judgment. `conflict` means
the component had both supporting and contrary witnesses.

### Packet A, official rows (13 explicit, 2 contrary, 6 unresolved)

| Revision, route | Explicit | Contrary | Unresolved | Off-diagonal |
|---|---:|---:|---:|---|
| Baseline, document | 0/13 | 0/2 | 0/6 | explicit→gated 9, explicit→unresolved 4, contrary→gated 2, unresolved→gated 6 |
| Baseline, eligible | 1/13 | 0/2 | 6/6 | explicit→unresolved 11, explicit→contrary 1, contrary→unresolved 2 |
| #151, document | 12/13 | 1/2 | 6/6 | explicit→gated 1, contrary→unresolved 1 |
| #151, eligible | 13/13 | 1/2 | 6/6 | contrary→unresolved 1 |
| Candidate, document | 2/13 | 0/2 | 0/6 | explicit→gated 9, explicit→unresolved 2, contrary→gated 2, unresolved→gated 6 |
| Candidate, eligible | 5/13 | 0/2 | 6/6 | explicit→unresolved 8, contrary→unresolved 2 |

Packet A's predeclared sensitivity set (17 rows, excluding E07, E13 and E19):

| Route | Baseline | #151 | Candidate |
|---|---:|---:|---:|
| Document | 0/17 | 16/17 | 2/17 |
| Eligible | 6/17 | 17/17 | 10/17 |

### Packet C (12 explicit, 5 contrary, 5 unresolved)

| Revision, route | Explicit | Contrary | Unresolved | Off-diagonal |
|---|---:|---:|---:|---|
| Baseline, document | 0/12 | 0/5 | 0/5 | explicit→gated 9, explicit→unresolved 1, explicit→unavailable 2, contrary→gated 5, unresolved→gated 4, unresolved→unavailable 1 |
| Baseline, eligible | 0/12 | 0/5 | 4/5 | explicit→unresolved 10, explicit→unavailable 2, contrary→unresolved 5, unresolved→unavailable 1 |
| #151, document | 1/12 | 0/5 | 4/5 | explicit→unresolved 9, explicit→unavailable 2, contrary→gated 2, contrary→unresolved 3, unresolved→unavailable 1 |
| #151, eligible | 1/12 | 0/5 | 4/5 | explicit→unresolved 9, explicit→unavailable 2, contrary→unresolved 5, unresolved→unavailable 1 |
| Candidate, document | 1/12 | 0/5 | 0/5 | explicit→gated 9, explicit→unavailable 2, contrary→gated 5, unresolved→gated 4, unresolved→unavailable 1 |
| Candidate, eligible | 3/12 | 0/5 | 3/5 | explicit→unresolved 7, explicit→unavailable 2, contrary→unresolved 5, **unresolved→explicit 1** (C02), unresolved→unavailable 1 |

Packet C's predeclared sensitivity set (18 rows, excluding C05, C08, C10 and
C14; it includes two unavailable judgments):

| Route | Baseline | #151 | Candidate |
|---|---:|---:|---:|
| Document | 0/18 | 5/18 | 1/18 |
| Eligible | 4/18 | 5/18 | 6/18 |

### Packet D (6 explicit, 5 contrary, 1 mixed, 6 unresolved)

The mixed label maps to `conflict`, as in the published replay.

| Revision, route | Explicit | Contrary | Mixed | Unresolved | Off-diagonal |
|---|---:|---:|---:|---:|---|
| Baseline, document | 0/6 | 0/5 | 0/1 | 4/6 | explicit→gated 5, explicit→unresolved 1, contrary→gated 4, contrary→unresolved 1, mixed→unresolved 1, unresolved→gated 2 |
| Baseline, eligible | 0/6 | 0/5 | 0/1 | 6/6 | explicit→unresolved 6, contrary→unresolved 5, mixed→unresolved 1 |
| #151, document | 0/6 | 0/5 | 0/1 | 6/6 | explicit→unresolved 6, contrary→gated 1, contrary→unresolved 4, mixed→unresolved 1 |
| #151, eligible | 0/6 | 0/5 | 0/1 | 6/6 | explicit→unresolved 6, contrary→unresolved 5, mixed→unresolved 1 |
| Candidate, document | 0/6 | 0/5 | 0/1 | 3/6 | explicit→gated 5, **explicit→conflict 1** (D10), contrary→gated 4, **contrary→explicit 1** (D04), **mixed→explicit 1** (D09), unresolved→gated 2, **unresolved→explicit 1** (D18) |
| Candidate, eligible | 1/6 | 1/5 | 0/1 | 4/6 | explicit→unresolved 4, **explicit→conflict 1** (D10), **contrary→explicit 1** (D04), contrary→unresolved 3, **mixed→explicit 1** (D09), **unresolved→explicit 2** (D12, D18) |

### Packet E (4 explicit, 3 contrary, 4 unresolved)

| Revision, route | Explicit | Contrary | Unresolved | Off-diagonal |
|---|---:|---:|---:|---|
| Baseline, document | 0/4 | 0/3 | 2/4 | explicit→gated 4, contrary→unresolved 3, unresolved→gated 2 |
| Baseline, eligible | 0/4 | 0/3 | 4/4 | explicit→unresolved 4, contrary→unresolved 3 |
| #151, document | 0/4 | 0/3 | 4/4 | explicit→gated 2, explicit→unresolved 2, contrary→unresolved 3 |
| #151, eligible | 0/4 | 0/3 | 4/4 | explicit→unresolved 4, contrary→unresolved 3 |
| Candidate, document | 0/4 | 0/3 | 2/4 | explicit→gated 4, **contrary→explicit 1** (E09), contrary→unresolved 2, unresolved→gated 2 |
| Candidate, eligible | 0/4 | 0/3 | 2/4 | **explicit→contrary 1** (E02), explicit→unresolved 3, **contrary→explicit 1** (E09), contrary→unresolved 2, **unresolved→explicit 2** (E06, E10) |

### Wrong directional assertions

Bold cells above are wrong directional assertions: support, contrary or
conflict asserted against a different expected label. On the eligible-text
route, the counts on held-out material were:

- Baseline: 1 (packet A, E13).
- #151: 0.
- Candidate: 0 in A, 1 in C, 5 in D and 4 in E.

On the same route, the candidate's directional assertions in packets D and E
split as follows:

- D: 7 assertions, 2 correct (D01 explicit, D06 contrary) and 5 wrong.
- E: 4 assertions, all wrong.

On packets D and E, the candidate trades unresolved answers for more
assertions, and most of those assertions are wrong. On packet A's official
rows, all 5 of its assertions were correct.

All emitted witness offsets and quoted-text hashes matched the assessed text in
every run, with zero mismatches. This verifies only where each witness is, not
whether it supports its direction.

## Unavailable rows

- **Packet C, `centre`** (Services Australia, "Explanations and formal reviews
  of a Centrelink decision"). This covers rows C03 (A.1.2, explicit), C04 (Q3.0,
  explicit) and C05 (A.1.1, unresolved). On 30 November 2026, `retrieve.py`
  timed out reading this page. Two further attempts also failed: `curl`
  returned HTTP/2 INTERNAL_ERROR or an empty reply, and Requests reported the
  proxy as "Remote end closed connection". No text was substituted. All three
  judgments are kept in the denominator as `unavailable` for every revision and
  both routes.
- **All other sources.** Every other source in packets A (14), C (8 of 9),
  D (8) and E (7) was retrieved, and each normalized-text hash matched its
  receipt.
- **Raw page changes.** Raw page bytes differed for some sources while their
  normalized text still matched:
  - A: `cfpb`, `retire`
  - C: `drive`, `post`, `pass`, `school`, `council`
  - D: `va`, `land`, `court`, `exam`, `scholar`
  - E: `child`, `tax`, `study`, `cancel`, `ballot`, `benefit`

  The replays check only normalized-source and passage hashes, and all of
  those matched.
- **Packet E pre-seal exclusion.** Packet E's `excluded.json` records one page
  excluded before sealing (HTTP 403). It is not part of E's 11 rows.

## Reproduction of published figures

The same scripts were also run for the revisions in each packet's earlier
results. Decisions were compared row by row with the committed `result-*.json`
files.

- **Packet A.** `ecc92650` and `6b9e3026` reproduced all 33 judgments × 2
  routes with zero decision differences. The script hash also matched.
  Baseline `bc4b2be` gives the same counts as published `ecc92650` (0/21, 7/21,
  0/12, 2/12).
- **Packet C.** `ecc92650` and `4031221` reproduced the published decisions on
  all 19 available judgments, with zero differences. The only differences are
  C03 to C05, which were unavailable here. Adding back C05, which was correct in
  both published runs, recovers the published totals exactly: `ecc92650` 1/22
  document and 5/22 eligible, and `4031221` 6/22 and 6/22. There are no
  published packet C figures for `bc4b2be` or `cf44f03`. As noted above,
  `cf44f03` matches `4031221` on every judgment.
- **Packet D.** `a113ed16` and `cf44f039` reproduced the committed result files
  with zero decision differences and an identical script hash. The published
  table values are 4/18, 6/18, 6/18 and 6/18. `bc4b2be` gives the same counts
  as `a113ed16` (4/18 and 6/18). `verify_release.py d-scored.json` reported
  "Recomputed 18 records: 12 exact; 6 decisive with complete frozen anchor
  coverage."
- **Packet E.** No rule-engine figures have been published. E's report covers
  only the local model reader, so there is nothing to compare against.

No discrepancy with any published figure was found.

## Deviations from the published protocols

1. **Platform and versions.** Commands ran on Linux as `python3 -B -X utf8`
   instead of `py -3 -B -X utf8`. Python was 3.13.18 (packets: 3.13.17).
   Requests 2.34.2 and Beautiful Soup 4.15.0 were already installed and match
   the packets.
2. **Packet C runner adaptation.** Packet C's `replay_external.py` fails an
   assertion when a snapshot is missing. To keep the unavailable rows in the
   denominator, a scratch copy was used (not committed; SHA-256 prefix
   `8f2292fc9cb87a3e`, recorded as `script_sha256` in the packet C results).
   It differs from the published script (`b3efa904…`) in exactly three places:
   - `HERE` is set to the packet C directory, so the seal, `packet.json` and
     labels are read unchanged from the repository.
   - In `frozen_inputs`, an official row whose snapshot file is missing yields
     `(row, None)` instead of failing.
   - In `child`, a row with no text records every judgment as
     `{'label':'unavailable','error':'source unavailable: retrieval failed'}`
     for both routes, without calling the engine.

   The seal, hash checks, scoring and classification are otherwise unchanged.
3. **Packet D working copy.** Following the protocol, packet D was copied to
   `.local-evidence/heldout/d/work` and the verified snapshots were copied
   into it. The copy also carried the committed result files, which the replay
   overwrote in the scratch copy only. They were compared against the
   repository originals listed above.
4. **Packet E rule replay (adapted).** E's `REPLAY.md` covers only the local
   model, so packet D's `replay_rules.py` was copied into a scratch copy of
   packet E. The only change was the `SEAL` constant, from D's `2d27f13d…` to
   E's `b4b88ddf…`. The script then read E's own `seal.json`, `packet.json` and
   `inputs.jsonl` from that copy. Those files were materialized with E's
   `materialize_inputs.py` and hash `dbcb0d79…`, as sealed. E's labels use the
   same EXPLICIT/CONTRARY/UNRESOLVED vocabulary and the same packet schema as
   D, so no label or label mapping was edited. The resulting `script_sha256`
   is `cbf1dddc…`.
5. **Commands.** Packet A used `retrieve.py` then `replay_external.py`, as
   published. Packet C used `retrieve.py` and the adapted runner. Packet D used
   `retrieve.py`, `materialize_inputs.py`, `verify_release.py` and
   `replay_rules.py`. Packet E used `retrieve.py`, `materialize_inputs.py` and
   the adapted `replay_rules.py`.

## Provenance in the result files

Each result file records:

- the revision
- the seal
- the script hash
- the Python version
- the verified import paths
- the per-row input hash
- the toolchain fingerprint
- the method hash
- per-judgment labels with witness offsets and hashes

Revision fingerprints:

| Revision | Toolchain fingerprint | Method hash prefix |
|---|---|---|
| `bc4b2be` | `0402a4e5f7b09182` | `19da95849e61` |
| `cf44f03` | `93ab820ac557fa03` | `fef5e1ac238b` |
| `c1b7352` | `d7c1dd9b00897fe3` | `c2aed016ade3` |

No publisher text, snapshots or `.local-evidence` contents are included. Every
assessed input hash matched its frozen `input_sha256`.

## What this does and does not show

- **Packet A official rows.** The candidate improves on baseline when text is
  treated as eligible (11/21 against 7/21), all from additional explicit
  recognitions, with no wrong assertions.
- **Packets C, D and E.** The candidate's results are mixed:
  - C: 6/22 against 4/22 at baseline.
  - D: 6/18, unchanged.
  - E: 2/11 against 4/11 at baseline.
  - On D and E, its new assertions were mostly wrong in direction.
- **Document-processor route.** The candidate keeps main's gate, which withholds
  judgment on most short passages. Its document-route results therefore stay
  close to baseline.
- **#151.** Its high packet A figures are not held-out evidence, as explained
  under the exposure caveats.

The evaluator, selection and label limitations are those described in each
packet's report. These counts support no claim of population accuracy or of
reliable recognition of safeguards, powers or exclusions on new documents.
