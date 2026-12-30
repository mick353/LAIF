# Does Basalt 0.12.0 read like 0.11.0?

30 December 2026 · Claude, by owner instruction · Internal development evidence · [per-row labels](scores.csv)

## Finding

No measured difference beyond ten changed labels. On the same 248 disclosed rows, the default reader gave
227 correct labels on Basalt 0.11.0 and 225 on 0.12.0. Four rows were corrected and six were lost, too few to
separate the engines (exact two-sided sign test, p = 0.75). This does not prove that they are equal.

| | 0.11.0 | 0.12.0 |
|---|---:|---:|
| Correct labels | 227/248 | 225/248 |
| Decisive recall | 170/184 | 167/184 |
| Complete official evidence | 78/184 | 75/184 |
| Wrong firm answers | 15/185 | 14/181 |
| Sent to review | 1/248 | 3/248 |
| Exact quotations | 496/496 | 487/487 |
| Reading time, four at a time | 24 min 34 s | 23 min 31 s |

- 202 of 248 predictions, quotations included, were identical.
- The 0.11.0 run repeated the 28 December totals exactly (227/248 and 15/185). The changes therefore come with
  the engine, not from ordinary variation between runs on 0.11.0.
- One changed row is a reversal: r5-057 went from EXPLICIT (correct) to CONTRARY (wrong).
- D1 is still not met on either engine. These rows were used to develop the reader and say nothing about new documents.

## What changed in the code

`scripts/laif_swift_backend.py` pins Basalt 0.12.0. That file is part of the reading fingerprint, so
`scripts/laif_scope_windows.py` now also accepts the nine fingerprints in force on main at 51544b1 (`BASALT_011`).
A reading saved from main on 0.11.0, one from 27 December and a new 0.12.0 reading all opened with their sealed
calls. The reader, scorer, thresholds, reports and Site are unchanged.

Freeze the engine together with the reader before the sealed round is scored. Do not mix results from the two
engines in one comparison. Earlier studies stay tied to 0.11.0.

## Method

Rounds 3, 4, 5 and 9, `checked-linked-operations`, standard Swift Qwen4 35B A3B NVFP4, temperature 0, seed 42,
low thinking, 1,536 reasoning tokens, four slots, 65,536 total context. Each engine ran the full set once, 0.11.0
first, through the committed [reader_run.py](../swift-honesty-20261228/reader_run.py), from main and from this branch.
The scorer is unchanged. No sealed round was opened. Raw predictions stay in `.local-evidence/basalt012-20261230`.
Normal use has one slot, checked here with one synthetic reading and its replay only.

## Going back

Revert this change. Basalt 0.11.0 stays installed until the owner retires it. The private Site companion on the PC
is a separate copy and still uses 0.11.0.
