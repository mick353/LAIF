# Does identifying the authority improve readings on new material?

30 December 2026 · Local research, no changes to assessment or default.
The transfer tests found more complete quotations but inconsistent decisions.
Keep the existing PC default. The 2% ceiling on wrong firm answers and 95%
complete evidence requirement remain unmet. The qualification round is sealed.

## Final 12 passages from seven new publishers

The follow-up tests the combination fixed at e3b183e after the earlier 24.
The [source list](followup-sources.json) and 60 predictions were locked
at d5c37c8 before scoring. Two AI references agreed on 11/12 labels
(kappa 0.862). A and B required decisive findings in 10 and 11 cases.

| Method | Exact A / B | Wrong firm A / B | Complete A / B | Characters |
|---|---:|---:|---:|---:|
| Current | 5 / 6 | 6/11 · 5/11 | 0/10 · 1/11 | 4,631 |
| Decision first | 8 / 9 | 3/10 · 2/10 | 4/10 · 8/11 | 7,598 |
| Roles | 8 / 9 | 4/12 · 3/12 | 4/10 · 8/11 | 10,143 |
| Cases | 5 / 6 | 6/11 · 5/11 | 3/10 · 6/11 | 10,932 |
| Cases with choices | 9 / 10 | 2/11 · 1/11 | 7/10 · 9/11 | 11,036 |
| Shared wording (follow-up primary) | 8 / 9 | 3/11 · 2/11 | 4/10 · 9/11 | 10,426 |
| All wording | 8 / 9 | 3/11 · 2/11 | 7/10 · 9/11 | 12,461 |

The combination gained three decisions and lost none (paired change +25
percentage points, exploratory 95% publisher interval 0 to +58.33).
The strongest individual result here, cases with explicit choices, gained
four with no losses (+33.33 points, interval +6.67 to +70). It had tied
the default on the first 24 with more wrong firm answers. Selecting the
winner after seeing this sample overstates what is known about future use.
The two review sessions differ on whether publishing incoming correspondence
qualifies as disclosure by the governing body (W09). Neither judgment
was changed. Even on the 11 agreed labels, the strongest method had one
wrong firm answer in ten and deferred one case.

- W01, W07 and W11 recovered both sides of an oversight, appeal or disclosure
  rule. W10 stopped treating a restriction as a denial of the relevant access.
- W04 remains a firm error. The power to investigate a complaint about an
  organisation does not establish that the organisation itself exercises a
  governance power in this passage. W08 went to review despite both references
  identifying two sides to the available recourse.
- The combination did not recover W01. Agreement across related prompts
  can erase a correct minority reading.

[Results by passage](followup/rows.csv) · [Subgroups](followup/summary.csv) ·
[Intervals](followup/intervals.csv). Samples are purposefully selected English
excerpts, not an estimate for a user population. A separate session collected
and annotated each sample. B received only the passages and unchanged brief.
Both use the same AI family. This is not human validation. The 24 passages
from 16 pages and 12 publishers in five countries were screened against 68
prior transfer excerpts. The follow-up was screened against those 92.
[First collection](sources.json). Screening cannot exclude training overlap.
Each interval uses 5,000 paired resamples of publisher clusters, seed 42.
The small number of clusters, multiple comparisons, shared model and differing
quotation conventions limit interpretation. No thresholds were changed.

## First transfer sample

The first 24 were blind for the five individual methods. The two references
agreed on 23/24 decisions (Cohen's kappa 0.942). V16 differs over whether a
possible final review stage supplies a route to challenge a decision in
addition to an express bar on further appeal. Preserve both judgments.

| Method | Exact A / B | Incorrect firm A / B | Complete A / B out of 17 | Quoted characters |
|---|---:|---:|---:|---:|
| Current | 17 / 16 | 4/16 · 5/16 | 0 / 5 | 4,024 |
| Decision first | 16 / 15 | 5/15 · 6/15 | 5 / 6 | 8,873 |
| Roles | 15 / 14 | 7/19 · 8/19 | 5 / 7 | 14,390 |
| Cases (primary) | 13 / 12 | 6/15 · 7/15 | 6 / 6 | 12,311 |
| Cases with choices | 17 / 16 | 5/16 · 6/16 | 10 / 10 | 11,859 |
| Shared wording, designed after scoring | 20 / 19 | 4/18 · 5/18 | 10 / 10 | 12,125 |

The primary hypothesis failed. Cases corrected four default errors and lost
eight correct answers on each reference. Spelling out choices recovered
four net answers compared with cases alone, using slightly fewer characters.
Against the default it gained five and lost five. Even when the references
agreed, the alternative with explicit choices made five incorrect firm calls
out of 15 versus four out of 15. A and B chose quite different amounts of
mandatory evidence (9,513 and 5,750 characters in total). Label agreement
cannot stand in for agreement on a sufficient quotation.

A separate AI session identified a governance basis in 17 passages. The
default quotations included all its required non-whitespace characters on
3, the cases method on 9, and cases with explicit choices on 13. The two
case methods' separate power pointers covered 10 and 15 respectively.
But the explicit-choice method also made three firm calls on seven
passages where that session found no authority basis. This is an exploratory
location check. Roles can be wrongly assigned even when the words overlap.
[Role audit](blind/power.csv) · [Per-reading results](blind/rows.csv) ·
[Summary by publisher, question and agreement](blind/summary.csv).

Disagreement alone is a poor filter. The five readings differed on 22 of
24 passages. A post-hoc combination tests each direction separately.
At least three profiles must cite a direction and at least two must share
actual wording. The shared result gained five and lost two against the default.
Its exploratory difference in exact answers was +12.5 percentage points
(95% paired publisher bootstrap interval −8.7 to +40.91). This was developed
on these data. The extra sample above tests transfer.

## Does more text explain the improvement?

Hold the **current decision** fixed. For a direction it already cited, add
words selected in the same direction by cases with explicit choices. Compare
with adding the identical number of nearest characters to the current
quotation for each side. Resolve distance ties in source order. These are
hypothetical inspection sets, never changes to the published citations.

| Sample | Original | Extra selections | Equal amount nearby |
|---|---:|---:|---:|
| 35 older, 27 decisive | 15 | 19 | 19 |
| Earlier 28, 19 decisive, A / B | 1 / 1 | 8 / 8 | 3 / 5 |
| First 24, 17 decisive, A / B | 0 / 5 | 7 / 9 | 5 / 6 |
| Final 12, 10 or 11 decisive, A / B | 0 / 1 | 4 / 5 | 3 / 5 |

The effect varies across samples. On the 24, the character cost rose from
4,024 to 8,861. More context accounts for some of the gain.
[Matched comparisons](blind/cost.csv) · [Earlier controls](prior/cost.csv) · [Final controls](followup/cost.csv).

## Development and mechanism checks

Across the 35 older and 28 newer disclosed G.1 cases the default got
42/63 against A and 41/63 against B. The shared method got 47 and 46.
The 35 combine 25 questions from the larger 248 and ten earlier transfer
questions. These are not 63 independent documents. See
[prior results](prior/summary.csv) and [all rows](prior/rows.csv).
The roles method improved scrutiny from 3/12 to 9/12 on the disclosed
28 but fell from 9/12 to 6/12 on the new 24. The synthetic test did not
predict transfer. Roles got all 36 synthetic questions right.

On those synthetic controls, reversing the three decoder choice lists alone
changed no case labels. Reversing the lists in the prompt and decoder
together changed two labels and the sequence of power tags in 17 of 36
questions. Both visible orders got 34/36, yet they missed different cases.
On the 63 disclosed passages, the first power code appeared in 70/105 case
records without visible choices and 4/128 with them. The case counts differ.
This does not show a decoder fault. The original schema-only cases got 30/36.
[Reversal controls](prior/contrast.csv).

## T07 and document boundaries

The [NSW Ombudsman charter](https://www.ombo.nsw.gov.au/complaints/service-delivery-charter-for-complaint-handling)
places the office's remit earlier than the feedback section. The short
excerpt describes access to internal review. The two original annotations
left the governing role unresolved. On the retained page, rerunning all
five profiles with the charter body (characters 875–4155 inclusive)
instead of only feedback (3727–4155) left all five answers explicit.
The current reader cited just the route on both runs. The explicit-choice
version additionally cited the earlier description of the office's remit.
The longer passage is a different input. It cannot overturn the original
score. This is one context check, not validation of long-document reading.

## What changed

From main 6f5ecd9, Windows, 30 December 2026, Codex. See the
[protocol](PROTOCOL.md) and [common annotation brief](../authority-30/brief.json).
The same on-demand Swift Qwen4 35B A3B NVFP4 weights and Basalt 0.11.0
engine handled the five profiles. Low reasoning effort, temperature 0,
seed 42, 1,536 reasoning tokens, requested context 8,192 and server context
16,384. Replay checks saved responses against their exact requests and
regenerates predictions. It does not measure a second live generation.

| Method | Question or intervention |
|---|---|
| default | Existing checked-linked-operations, unchanged |
| decision | Previous decision-first profile with a yes/no test per direction |
| roles | Identify whose conduct, decision or record matters and what the other party is doing, then test provision and exclusion |
| frames | Reconstruct cases and require the correct operation plus a stated power and two types of evidence pointers per applicable case |
| named | Same schema, question and resolver as frames, with the field choices also written out in the system message |

The shared and union variants take provision and exclusion separately.
At least three of the five readings must support a direction. Shared
wording retains characters with two or more readers for that direction,
plus intervening whitespace. A missing overlap of alphanumeric evidence
defers the answer. Union keeps all words cited on that side. The vote is
by method. Multiple citations from one method give it no extra votes.
A deferred or failed reading is carried through. These are related runs of one model. Agreement is not independent
corroboration. Only the comparison of frames with named isolates the
choice-list instruction. Case gates check structure, not the truth of the
proposed party or power. The studies neither modify the existing default
nor add verdicts to LAIF assessments.

## Open a private comparison on the PC

From this directory, choose a new folder for the first command. It runs
all five readings on a single passage, saves the calls privately, releases
the worker and checks replay. Open review.html inside that folder.
The second command can reconstruct a page offline with the same source
and an unused output name. The model is not needed to replay.

~~~powershell
python inspect_scope.py SOURCE G.1.0 NEW_FOLDER --live
python inspect_scope.py SOURCE G.1.0 NEW_FOLDER --html REBUILT.html
~~~

Use G.1.0 for scrutiny of the authority, G.1.1 for contesting a decision and
G.1.2 for disclosure of governing information. The command uses the PC
provision reader's source formats and extraction checks. For longer files
select a range with `--range FIRST LAST` on both commands. The bounds are
one-based inclusive character positions in the normalised extraction.
Choose up to 4,600 UTF-8 bytes without leading or trailing whitespace.
The tool refuses to clip text or silently assess a different range.
It shows which words were cited on each side, including shared and uncited
words. The full extraction is present in the local file. Keep it private.
It is a research comparison, not a whole-document result or a production
assessment. The review can contain wrong proposals.

## Reproduce the recorded study

The text-free CSVs contain outcomes per question and reference. In each
summary, decisive recall uses decisive_correct / target, unresolved precision
uses unresolved_right / unresolved, wrong firm rate uses wrong / firm, and
complete evidence uses complete / target. A zero denominator gives no estimate.
Character overlap uses the correct direction. It is possible to include all
the right words while also quoting unrelated material. A role pointer is
measured separately from the citations shown to the reader.

Replay on the original PC requires the private source material and sealed calls.
Run from this directory. Use new output paths. The CSV commands refuse to overwrite existing results. Put the new results in
fresh paths. All operations here are offline.

~~~powershell
$root = 'Z:\LAIF\.local-evidence'
$work = "$root\scope-follow"
python trial.py $root "$work\development" prior pairs --methods roles --replay
python trial.py $root "$work\typed" prior pairs --methods frames --replay
python trial.py $root "$work\blind" blind --methods default decision roles frames named --replay
python trial.py $root "$work\ordered" prior pairs --methods named reverse named_reverse --replay
python trial.py $root "$work\check" followup --methods default decision roles frames named --replay
python measure.py $root prior PRIOR_RESULTS
python measure.py $root blind BLIND_RESULTS
python power.py $root POWER.csv
python contrast.py $root CONTRAST.csv
python measure.py $root followup FINAL_RESULTS
python uncertainty.py BLIND_RESULTS 24
python uncertainty.py FINAL_RESULTS 12
python coverage.py $root prior PRIOR_COST.csv
python coverage.py $root blind BLIND_COST.csv
python coverage.py $root followup FINAL_COST.csv
python -m unittest discover
~~~

The locks hash each input file and the compact JSON of sorted relative
path and SHA-256 pairs for prediction files. Source page offsets are
zero-based, half-open Unicode positions in the retained normalised pages.
The previous authority study's locks protect the two prior transfers.
The qualification round remains sealed.
