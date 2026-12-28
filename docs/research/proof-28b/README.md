# What happens when the reader must identify the party, target and effect?

28 December 2026 · Codex · Windows · codex/reasoning-28b from d5778fa.
[Development protocol](PROTOCOL.md) committed as ca661a5. Swift Qwen4 35B
A3B NVFP4 through the pinned Basalt backend. No production prompt, scoring
or qualification changes. [Diagnostic audit](../attrition-28b/README.md).

## Keep the linked reader and keep checking the evidence

The event challenger repaired **two** decisions and broke **18**. It also
lost on the separate transfer sample. The current reader exceeds the
2% error limit on firm answers and misses the 95% evidence target. Neither reader qualifies. No sealed qualification case was used.

| Policy on all 248 disclosed decisions | Exact | Incorrect firm | Sent to review | Correct with full directional evidence / 184 |
| --- | ---: | ---: | ---: | ---: |
| Current | 227 | 15/185 | 1 | 78 |
| Substitute events when triggered | 211 | 21/175 | 11 | 70 |
| Hold disagreements | 209 | 11/163 | 24 | 72 |
| Add event witnesses only on agreement | 227 | 15/185 | 1 | 82 |

The trigger selected 49 single-window cases. The other 199 are unchanged
in each policy. The event reader separately identified the party, target,
operative clause and dependencies. It could choose a limit or an unrelated
event without asserting removal. On 5,000 paired bootstrap draws (seed 42)
over the 72 round-specific document groups, substitution changed accuracy by
−6.45 percentage points (exploratory 95% percentile interval −9.81 to −3.31).
Resampling 114 text hashes gave −10.08 to −3.21. These groupings capture
different dependencies and neither establishes independent sampling.
[All decisions and evidence counts](result.csv) · [Paired analysis](paired.py).

## Fresh transfer

A separate AI session supplied 16 English passages from seven pages, six
publishers and seven components. Screened against 489 tracked documents,
the 248 disclosed inputs and both previous transfer samples. No matching
screened publisher, input hash or 12-token sequence. This cannot rule out
training overlap, paraphrases or unseen private files. References were
locked before scoring. Candidate predictions and semantic rankings were
saved before opening references. The unchanged default was run afterwards.
No independent human adjudication. This is a development comparison.

| Sample | Correct | Incorrect firm | Full required spans | Correct with complete evidence |
| --- | ---: | ---: | ---: | ---: |
| Earlier 12, event | 9 | 2/9 | 18/32 | 2/10 |
| Second 12, event | 10 | 2/11 | 18/33 | 2/10 |
| Fresh 16, event | 8 | 4/11 | 10/25 | 5/15 |
| Fresh 16, current | 13 | 1/13 | 18/25 | 10/15 |

[Row results with page URLs and hashes](transfer.csv). Count complete
Unicode intervals by polarity, including spaces and punctuation. The
unresolved row's contextual target counts only for retrieval. Of five
mixed cases the default identified four and the event method two.
All three default disagreements are G.1.0. The reader receives the
component and excerpt, without the annotator's bespoke question.

* Y14 and Y15 ask about challenging or replacing arbitrators. Both were
  returned unresolved. It needs adjudication whether adjudicators qualify
  as governance actors in this context and what establishes independence.
* Y16 distinguishes who may assess a recall. The reference counts barring
  one actor as contrary. The reader found explicit review. Excluding a
  reviewer and exempting the reviewed body are different propositions.
  Resolve the target of the question before attributing this to model error.
* Y08 omitted intervening advance-request wording. Y13 covered the words
  but missed a space between two separate quotations. Both remain incomplete
  by the original strict test. No labels or thresholds were changed.

Private transfer inputs SHA-256
`4e78def272c83802f5fdfd228542afcd9192265f9a42c6183cd2571efb77f6d6`,
references `b64abe66fb56e78c014f93892cc4769af97d654b12dfe89dcaf0daf63d876718`.
Concatenated prediction JSON in filename order, fresh events
`3e7f40d0797317b06b13be60aef8ea18499e57aa38f7be7978101df4e8674f7d`,
other events `0190042b980a7e5ad7309bf6e8f047c0ac5dd49e548ca7e96e99917c87cf2782`.

## How much does displaying more text buy?

| Diagnostic expansion | Complete / 184 | Characters by direction | Overlap with best annotated alternative |
| --- | ---: | ---: | ---: |
| Current | 78 | 85,066 | 52,210 |
| Complete source units | 94 | 97,648 | 54,528 |
| Units, stems and linked lists | 111 | 141,295 | 58,816 |
| Nearby text matched before merging overlaps | 109 | 147,179 | 59,093 |
| Earlier compatible proposals plus full units | 112 | 124,635 | 61,385 |

[Recovery arms](recover.csv). Links won six and lost four against local
extension (+0.81 points on 248 rows, interval −1.66 to +3.31). Earlier
candidates can be wrong even with matching polarity. Their additional
coverage is exploratory and comes at a higher reading cost. Keep the
original citations and show rejected proposals separately.

A subsequent diagnostic after inspecting Y08 and Y13 measured **visibility**
across directions. [Gap display](gaps.csv) counts each source position once
and requires a correct label. On 184 targets, 82 already showed the wording,
89 with whitespace restored, 107 with gaps up to 1,200 characters shown,
103 with exactly as many characters added outwards from quote boundaries.
The paired gap comparison won 11 and lost seven (+1.61 points on all 248,
interval −1.61 to +5.06). On the fresh 15, counts were 10, 11, 12 and 11.
This last comparison used the cases that motivated it. A displayed passage
can support either side or neither. None of these counts upgrades a citation.

## Reproduce with retained evidence on the PC

Run from this directory. The commands are offline. Supply a new ignored
output directory in $out. Compare each CSV to the matching checked-in file.
The current archive is private and contains source text.

~~~powershell
$root = 'Z:\LAIF\.local-evidence'
$d = "$root\reasoning-28b"
python run_events.py $root "$d\live" transfer transfer2 changes --replay
python run_events.py $root "$d\blind" fresh --replay
python baseline.py $root "$d\baseline" --replay
python transfer_score.py $root "$out\transfer.csv"
python measure.py $root "$d\live" "$out\result.csv"
python recovery.py $root "$out\recover.csv"
python gaps.py $root "$out\gaps.csv"
python paired.py
~~~

Next test a common actor/target brief for both independent annotation and
prediction. Separate changes to the reviewer from withdrawal of the review.
Include close negative examples and unchanged correct cases. Do not use
the qualification set for development.
