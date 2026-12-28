# Does following document structure recover missing wording?

28 December 2026 · Codex · [plan](PROTOCOL.md) at d0877ee · review engine d75ceb7
on 6644d9b. Windows, offline CPU, disclosed Swift results replayed from receipts.
The new tool is for inspecting a source. Keep the current reader and hold qualification.

## H1 — more wording available, inconclusive advantage over nearby text

| Source shown | All required spans visible on a correct decision / 184 | Characters across 248 rows |
|---|---:|---:|
| Original Swift selections | 78 | 84,410 |
| Nearby text | 127 | 154,692 |
| Linked provisions | 135 | 147,168 |

[Rows](scores.csv) come from the 248 targets on 114 distinct extracted texts
in the [paired study](../swift-paired-20261228/README.md). Each selected quote
gets up to 1,500 additional characters. Links include list members, same-block
sentences and possible qualifications. The control expands symmetrically by
the actual extra characters per quote, redistributing at edges. Overlaps,
deduplication and joining single soft wraps produce different unique totals.
The scorer's direction-specific containment check is used only to count what
can be found around each anchor. Related text does **not** inherit evidentiary
force. Missing references and limits appear in 74 rows.

Relative to nearby text, 13 gains and 5 losses. The paired percentile interval
for the difference is 0.0 to +9.2 percentage points, compared with +24.0 to
+38.2 against selections alone. Resample exact-text hashes 5,000 times,
seed 42, among decisive references. Correlated excerpts can share a parent
source. These are exploratory intervals.

## H2 — reject automatic deferral on unmatched surface roles

Insisting on matching subject, capacity, action, object and recipient would
defer all 35 mixed predictions. Six errors are avoided at a cost of 29 correct
answers. Decisive recall falls from 170/184 to 141/184. Wrong firm falls from
15/185 to 9/150, still beyond 2%. Unresolved precision stays 57/62, review
rises from 1/248 to 36/248 and complete evidence falls to 67/184. No
unavailable rows. All 496 original quotes match exactly. An exact quote can
still omit a material part. No simulated changes are applied to user records.

[H3 and contrasting pairs](../cpu-inference-20261228/README.md) also fail.
The compact model study began before the protocol commit. Treat it as exploratory.

## Transfer — the cost of finding the remaining text

[Sources and digests](SOURCES.md). The second sample used new publishers and
domains. Another AI session locked the inputs and mandatory offsets independently
of the code. No human label agreement was measured. The first sample informed
the fallback design. Both methods were frozen before opening sample two.
The grammar fallback fills unused places in a three-passage queue with modal
or conditional language from different blocks when possible. It implies no
answer to the question.

| Sample and queue | Spans in first 3 | Spans with context | All spans visible | Characters shown with context |
|---|---:|---:|---:|---:|
| [1 · terms](transfer.csv) | 5/36 | 12/36 | 3/12 | 3,076/10,453 |
| [1 · fallback, after disclosure](transfer-followup.csv) | 21/36 | 34/36 | 11/12 | 9,706/10,453 |
| [2 · terms](transfer2.csv) | 8/39 | 12/39 | 3/12 | 3,213/9,361 |
| [2 · fallback](transfer2-fallback.csv) | 21/39 | 30/39 | 4/12 | 6,922/9,361 |

These measure visibility of all non-whitespace characters in reference spans,
including material the annotator used to distinguish an unresolved case.
They are not label accuracy. The second sample still misses nine spans on
eight passages despite showing 74% of the text. Examples include a right
stated separately from its exercise and provisions split across paragraphs.
Keep the full source available. Never infer absence from an empty queue.

## Long source check

Inspection of the retained EU extraction exposed spurious definitions of the
articles “a” and “the” in noun phrases using “means”. They accounted for 2,230
links. Require a term-like unquoted head and distinguish wrapped references
from headings. The revised map retained 4,574 links and flagged 457 gaps,
including external references. These counts do not validate the links.
All four transfer prediction files and the paired CSV reproduced byte for
byte after these corrections. The initial optional engine location also
changed the assessment fingerprint. The release gate caught this. The
standalone scripts preserve the fingerprint without altering its calculation.

## Reproduction with retained private files

Run in this directory with a new output filename. Supply the evidence root
to compare.py. For transfer use the transfer or transfer2 subdirectory under
analysis28. Omit --fallback to reconstruct the first method.

~~~powershell
python compare.py $evidence "$scratch/paired.csv"
python predict.py "$sample/inputs.jsonl" "$scratch/predictions.jsonl" --fallback
python transfer.py $sample "$scratch/predictions.jsonl"
~~~

Prediction digests in order of lock, excluding the disclosed follow-up

* 1 terms — 448fbc501a196999f414d1f33f42723cb72a6c32c2462ec972e134955ab5ae61
* 2 terms — 40ea8c3c164a34cd6e516b68748a497f4bb3c0d7838081e2f16afc7deaf761c2
* 2 fallback — 5125aca8272d6438afba187ee6c369e1c76b25f7311dfcf9bddc672fe9650dbb

No calibration on the next sealed round. The current reader remains below
the wrong firm, unresolved precision and complete evidence requirements.
