# Where does the reader lose the answer or its evidence?

Codex · 28 December 2026 Canberra · base d5778fa · offline Windows replay
of the disclosed Swift linked-operations default on R3, R4, R5 and R9.
These are development observations. No new inference, changed predictions,
new qualification run or changes to the scorer.

## The 21 wrong answers

Of 248 decisions, 227 matched the reference. **15 of 185 firm answers were
wrong** (8.1%). Another five decisive provisions were returned as unresolved
and one went to review. All 21 errors occurred on single-window inputs. The
eight multi-window decisions were correct in this sample.

* Six incorrect mixed calls survived final reconciliation. Five started as
  single-sided, unresolved or review decisions. Four had actually been correct
  before the linked pass. The same transition into mixed also recovered seven
  true mixed readings. Simply banning this transition loses correct readings.
* Three genuinely mixed cases lost one side. Two had both sides in the
  provisional answer and lost one in final reconciliation. The remaining
  case only had an exclusion in the linked candidate pool.
* The remaining six wrong firm calls concern unresolved reference cases. Five
  remained single-sided throughout the linked pass. In one, the provisional
  stage correctly withdrew a positive claim and reconciliation reinstated it.
* Six of the 15 concerned oversight of governing actors and six concerned
  consistency across actors or justification of exceptions. These are
  priorities for role reversal and scope tests on fresh documents.

On 240 single-window rows the linked pass gained 19 and lost four correct
labels relative to its input. Within that pass, final reconciliation ran on
72 rows. It repaired 24 provisional labels and broke three, including the
two lost mixed cases. The gain counts use different baselines and cannot
be added. These comparisons describe decisions at adjacent steps. They do
not prove that removing a step would reproduce an earlier answer.

## The 92 correct decisive answers with incomplete citations

The default supplied every required span for **78 of 184 decisive targets**.
Among the 170 correct decisive labels the remaining 92 fall into the following
mutually exclusive groups. The test allows any full annotated alternative
for each required direction. The table starts with the latest available
complete set and otherwise tests for overlap, preserving the source offsets.

| First useful place to investigate | Rows | What was observed |
|---|---:|---|
| Final reconciliation | 1 | A complete provisional evidence set was lost |
| Candidate screening | 1 | The linked pool had a complete set before checking |
| Quote boundaries and gaps | 57 | Each required span of a viable route was at least touched in its own direction |
| Direction conflicts | 3 | Touching every required span needed at least one opposite-direction candidate |
| Discovery and handoff | 30 | Every route lacked at least one span even ignoring direction |

The earlier recorded quote objects contained a complete signed set in six
of the last 30 cases. Test preservation of earlier anchors alongside searching
for a missing operation. The 57 overlaps could be as small as one character.
They do not establish that extending a quote would be justified. A useful
test is whether the cited action actually depends on the extra wording.
Measure newly covered references and irrelevant characters together.

There are 232 reference span occurrences across all alternatives for these
92 targets. Of those, 62 were retained, 95 partially covered in the candidate
pool, 60 had no same-direction overlap or complete opposite-direction match,
six were fully covered only in the opposite direction, five were screened
out and four lost in reconciliation. Alternative routes repeat some spans.
Do not treat 232 as distinct mandatory requirements or independent observations.

## Reproduction and boundaries

* [Rows](rows.csv) includes every decision, exact input hash, prior and
  provisional labels, counted windows, direction sets and coverage flags.
  A coverage flag checks spans only. Only a correct decisive decision with
  final coverage counts as complete. The eight multi-window rows use
  MULTIPLE_WINDOWS for intermediate labels.
* [Reference spans](atoms.csv) identifies all 445 annotated occurrences on
  decisive rows by ID, direction, alternative and atom, with zero-based
  half-open Unicode offsets in the source packet. Each stage checks the
  union of overlapping or exactly adjacent intervals of the same direction,
  as in the original scorer. The first matching annotation remains authoritative
  for this measurement. [Different reference choices](../swift-paired-20261228/README.md)
  materially affect the count.
* `earlier` pools saved structured witnesses and matched candidates from
  before the linked pass. `prior` is its incoming reading. `pool` combines
  that reading with original and rechecked linked candidates and scoped
  proposals. `checked` includes carried witnesses and admitted anchors before
  clause expansion. `provisional` follows expansion. `window` follows
  reconciliation. `final` is the merged prediction. `touched` and `either`
  describe nonempty pool overlap with matching or unrestricted direction.
  The latter two columns in the row table require an entire route. Supporting
  context, raw model prose and internal unbound proposals get no credit.
  Multiple proposals in one pool can be mutually inconsistent.
* [Document groups](documents.csv) uses 72 round-specific source groups over
  114 distinct text hashes. Pinned locators supply the document IDs, combining
  the two Irish FOI sections as in the original R3 sensitivity study. R9
  uses its recorded source document field. Group names are hashed. Wrong
  firm calls occurred in 11 groups. Incomplete correct decisions occurred
  in 49. Resampling groups within rounds gives nominal 95% intervals of
  4.02–12.71% wrong firm and 33.92–50.85% complete decisive evidence
  (10,000 draws, seed 42). The samples are purposive, and source groups
  can still share authors, templates or underlying rules. These intervals
  cannot establish performance in other populations.

The small freeze test uses only the text-free tables and prior published
scores. The full audit uses the retained private inputs referenced by the
[earlier comparison](../provision-study-20261228/compare.py). It validates
those files and receipts, then observes the unchanged selector during a
second replay. It requires exact window results, source coordinates, recorded
call consumption and identical aggregate predictions. Run in this directory.

~~~powershell
python -B -X utf8 test_freeze.py
python -B -X utf8 audit.py Z:\LAIF\.local-evidence
~~~

The audit compares all three tables after line-ending normalization. To
write a separate copy add `--write` with a new directory under local
evidence. Never use reference spans, row IDs or source groups as runtime
features.
