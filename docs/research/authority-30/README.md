# Can LAIF distinguish a scrutinised authority from an authority doing the scrutinising?

30 December 2026 · Codex · PC development evidence only. Keep the existing
reader. No score, verdict, deployed Site or held-out change.

## What transferred

On a second, blind collection from education, complaints, police oversight
and advertising, the frozen decision-first profile recovered a qualified
appeal right and a disclosure with an exclusion. It lost a correct answer on
scrutiny. Both readers missed two scrutiny provisions. Both made two wrong
firm calls. The extra correct decision does not establish superiority.

| 12 new excerpts | Exact | Wrong firm | Correct decisive | Complete A / B | Quoted characters |
|---|---:|---:|---:|---:|---:|
| Current | 7/12 | 2/5 | 3/7 | 0 / 0 of 7 | 1,554 |
| Decision first | 8/12 | 2/7 | 5/7 | 2 / 3 of 7 | 3,196 |

The two AI sessions agreed on 12/12 labels (kappa 1). Their required spans
differ. The sample is small and clustered. Both the 2% wrong firm ceiling and
95% complete evidence requirement are missed by wide margins.

- [Scrutiny](results/decision/transfer.csv) fell from 2/4 to 1/4. T01 and T03
  require recognising a body under review in a description of another body's
  powers. T04 was a new positive on a process both references left unresolved.
- Appeals rose from 2/4 to 3/4. In T06 the model identified both sides but
  stopped its positive evidence at character 688 and omitted later conditions.
  In T07 the text does allow a request for internal review. Whether it
  establishes the decision maker's governance role is less clear. Both
  references say unresolved. Keep this as a scored error and a scope question.
- Disclosure rose from 3/4 to 4/4. T11 included notice and withholding but
  omitted part of the preceding context required by A. Getting the direction
  right does not guarantee the whole rule is cited.

## Earlier results

| Group | Default | Joint | Compact | Decision first |
|---|---:|---:|---:|---:|
| Disclosed G.1 | 19/25 | 18/25 | 3/25 | 20/25 |
| Prior transfer G.1 | 7/10 | 4/10 | 2/10 | 7/10 |
| New 16 against A | 9/16 | 6/16 | 2/16 | 11/16 after disclosure |
| New 16 against B | 8/16 | 5/16 | 2/16 | 10/16 after disclosure |

A and B agreed on 15/16 labels (kappa 0.914). U13 concerns selective
publication and whether it establishes explicit withholding. On the 15
agreed cases the default got 8 right and the later decision profile 10.
That profile recovered U01 and U02. Scrutiny still accounted for all five
remaining misses against A. The two initial alternatives were worse.
Replacing only the 25 applicable answers in the prior 248 with decision
first gives 228 correct, 14/184 wrong firm and 79/184 complete, versus 227,
15/185 and 78/184. The prior ten saw one more wrong firm answer. Avoid
selecting a different prompt per component from these small samples.

## What the new offline review can show

[Open a verified reading](../../reader-programme/PROVISION_REVIEW.md).
[Visibility results](results/context.csv) require a matching decision before
measuring whether all mandatory spans would be visible in each side's
inspection panel. The original 78/184 complete citations remain unchanged.
Existing surrounding clauses showed 135/184. Following references,
governing introductions and related items showed 140/184. Expanding equally
around the same citations to the same character budget per side showed
129/184 (12 paired wins, one loss). The panels grew to 177,734 characters
across the set. These are aggregate predictions. Individual PC pages keep
window boundaries. This measure excludes the separate full source, gaps
and earlier proposals and does not measure comprehension or citation quality.

On the first 16 the new panel showed 3/12 against A and 2/12 against B,
tying the equal-size control. On the second 12 it showed 2/7 for both,
versus 1/7 for the control. For correct decisive answers on the 248,
outside-role hints appeared on 37 of 92 incomplete citations and eight of
78 complete ones. The absence of a hint cannot establish completeness.

## Design and limitations

Base 323aebe on Windows. The [protocol](PROTOCOL.md) and [brief](brief.json)
specify three separate questions. Is an authority itself scrutinised, can a
decision be contested, and are governing records disclosed? A person who
performs scrutiny need not be its subject. Silence about an appeal cannot
supply an exclusion. These distinctions apply across topics.

The local Swift Qwen4 35B A3B NVFP4 runtime used Basalt 0.11.0, pinned
model e8b3afdd, seed 42, temperature zero, low effort and a 1,536 reasoning
budget. Requested context was 8,192 in a 16,384 server. Profiles differ in
prompt, schema and calls. This is a comparison of pipelines. It cannot
identify a single causal change. Replaying saved requests checks integrity,
not repeatability across live generations.

- The default is checked-linked-operations. Use the verified archived
  readings for previous material and new runs on each new passage.
- Joint (f1a7f6c) asks the model to reconstruct all three relationships in
  one call. Three unfinished calls remain unavailable, one on the 25 and
  two on the prior ten.
- Compact (b6926c5) requests actor, rule and object pointers per side before
  a status. It frequently returned missing on the silent side. Eleven
  responses across all samples had invalid ranges, including zero-valued
  placeholders. These count as failures. No repair or retry.
- Decision (c4673ac) asks whether each side applies before requesting
  numbered units. Silence can yield an empty array. A mismatch goes to
  review. Only the final 12 are fresh for this method.
- The controls close whitespace between same-side citations, add same-label
  evidence from the same side, or hold conflicting decisions. A failed
  challenger stays unavailable in the hold policy. The add policy keeps
  the default decision and quotations on disagreement or failure.

The 25 governance questions are all G.1 cases in the 248 disclosed readings
from rounds 3, 4, 5 and 9. The other 223 are unchanged. The earlier ten are
all G.1 cases in the prior 16-excerpt transfer check. Synthetic reversals
probe role confusion only. Joint got 27/36 questions and 2/6 complete pairs,
compact 3/36 and 0/6, decision 33/36 and 4/6. The latter still reversed a
disclosure and inferred scrutiny from provisions about other functions.

A separate collector selected the new English excerpts and supplied reference
A. Another AI session supplied B using only the shared brief and passages.
Neither saw the predictions. Both use the same AI family. These are small,
purposive samples with repeated publishers, no human adjudication and no
claim of training-set novelty. The first 16 were screened against 40 prior
transfer inputs, the next 12 against those 56. [Sources](sources.json)
record page and excerpt hashes. Positions are zero-based half-open Unicode
indices in normalised page text after HTML extraction, entity decoding and
whitespace collapse. Publisher text and model calls remain local.

Complete evidence requires a correct firm label and exact wording covering
every required span in the appropriate direction. A long quote may achieve
coverage while obscuring the rationale. Character totals count overlap once
within each side and count a shared passage on both sides. Agreed subsets
require agreement on labels only. Evidence is still measured separately.
See [summary](results/summary.csv) for raw denominators, gains and losses,
unresolved precision, decisive recall, review, failures, characters, publisher
and component breakdowns. Each method is paired by passage and question.
The two annotations are repeated measurements, never independent samples.

## Reproduction

From this directory with the repository Python environment, run the following
offline. Use a fresh output folder with an existing parent. The PC replay
requires the original private evidence. Only stats.py works from the public
CSVs alone, on a copy of results without summary.csv. No live calls are
needed. Dropping --replay starts local inference and requires a new folder.

~~~powershell
$root = 'Z:\LAIF\.local-evidence'
$work = "$root\authority-30"
python run.py $root "$work\first" development previous pairs --replay
python run.py $root "$work\blind" fresh --replay
python compact.py $root "$work\compact" --replay
python compact.py $root "$work\decision" --decision --replay
python run.py $root "$work\sector" transfer --replay
python score.py $root OUT/joint --method joint
python score.py $root OUT/compact --method compact
python score.py $root OUT/decision --method decision
python stats.py OUT
python review.py $root OUT/context.csv
python verify_pages.py $root
python -m unittest discover
~~~

The [locks](locks.json) cover inputs, reference files and predictions. Each
prediction group hashes a compact JSON array of sorted relative path and
file SHA-256 pairs. The path starts at authority-30 and uses forward slashes.
The group count is files, not model calls. Source wording and any earlier
rejected proposals must stay private. The second blind comparison was
declared at 624c92a. No qualification packet was opened.
