# Provision reader: development record

30 November 2026. Author: Claude (coding agent), working for the repository
owner. This note records how the provision reader was built and what was
measured before held-out evaluation. It contains no held-out results.

## What changed

The automatic eight-criterion judgments in `scripts/laif_auto_criteria.py` now
come from `laif_engine/provision_reader.py`. The previous detector matched
keyword patterns within a clause. On new material it found almost none of the
decisive requirements, powers and exclusions that evaluators had labelled (see
packets C, D and E). Three mechanisms caused most of the misses:

1. **Operator scope.** A duty is often stated once in a lead-in, with the
   content in numbered items ("each notice shall include all of the following:
   … (5) identification of elements not satisfied"). Each item read alone has
   no operator. Items now inherit the operator of the lead-in they hang from.
   Sibling items such as "(5)" after "(4) … including—" do not inherit.
2. **Negation scope.** Any nearby "not" used to defeat a finding. "The agency
   certifies that the rule will not have a significant impact on small
   entities" does not deny that small entities were considered. Function-word
   negators now negate only what they directly govern. Caps such as "shall not
   exceed $10,000" are not denials. "No decision may be taken without human
   review" requires review.
3. **Power versus process.** "You can ask the office to reconsider" is not a
   power to change the outcome, and "may vary based on risk" is not revision of
   a decision. Permission establishes only powers and rights. A request for
   reconsideration is not treated as power to change the decision.

The full reading rules are in [AUTOMATIC_CRITERIA.md](../../../governance/AUTOMATIC_CRITERIA.md).
Output shape, determinations, exact witness offsets and quote hashes are
unchanged; witnesses gain `concept`, `basis` and `qualifications` spans.

## Development measurement (disclosed material only)

The reader was developed on passages already disclosed in this directory:
packet B (18 US statutory sections, 42 judgments) and packet A's 12 synthetic
stress cases. These passages were read during development, so the figures
measure fit to familiar material, not accuracy on new documents.

| Detector | Packet A synthetic | Packet B, text treated as eligible | Total |
|---|---:|---:|---:|
| `main` at `bc4b2be` | 2/12 | 16/42 | 18/54 |
| Draft #151 at `cf44f03` (tuned on these passages) | 11/12 | 39/42 | 50/54 |
| Provision reader (this change) | 12/12 | 36/42 | 48/54 |

Replay with `python3 docs/research/operative-proficiency-20261129/provision-reader/dev_replay.py scripts/laif_auto_criteria.py -v`.
A component reads as *mixed* when it has both an explicit and a contrary
witness. The labels have no mixed category, so a mixed reading counts as a miss.

Six packet B judgments remain wrong. They were left wrong rather than patched
with passage-specific rules:

- B04 Q3 revision: the periodic-review duty is expressed with "should be
  amended or rescinded" inside a mandatory review purpose. Reading it would
  require relating "should" to the governing "shall".
- B05 Q1 remedy: the court must order corrective action, but the provision does
  not itself state the failure being remedied.
- B07 Q1 remedy: the exclusion ("final and conclusive … not subject to review
  by another official") is a list item that mentions neither a remedy nor a
  failure, so the reader does not connect it to this component.
- B08 A.1 access and explanation: the target is one narrow branch of a long
  section that also contains the general grant, so both directions are found.
- B17 Q3 revision: the appellate bar and its express exceptions sit in the same
  section as the remand power, so both directions are found.

The committed real-world corpus was also read to look for false readings. That
check led to general rules for "shall aim to"/"will work to", questionnaire
questions, "No X shall be configured to …", transitive "vary"/"alter", and
"stop" requiring a system object. It is not a labelled measurement.

## Held-out evaluation

The frozen revision `c1b7352` was then replayed, without changes, on the
held-out packets alongside `main` and draft #151. Full tables, unavailable rows
and protocol deviations are in [heldout/REPORT.md](heldout/REPORT.md).
Text treated as eligible, exact matches over each packet's full denominator:

| Packet | Baseline `bc4b2be` | Draft #151 `cf44f03` | Provision reader `c1b7352` |
|---|---:|---:|---:|
| A official (21) | 7 | 20* | 11 |
| C (22, 3 unavailable) | 4 | 5* | 6 |
| D (18) | 6 | 6 | 6 |
| E (11) | 4 | 4 | 2 |

\* Not held out for #151: its ancestry was developed after packet A was
disclosed, and it returns the same decisions as packet C's evaluated candidate.

On the eligible-text route, the provision reader asserted a direction wrongly
10 times on held-out rows (C 1, D 5, E 4), compared with once for the baseline.
All five of its assertions on packet A's official rows were correct, but on D
and E most of its new assertions were wrong. On the document-processor route it
keeps main's evidence gate, which withholds most short passages, so it stays
close to the baseline there.

**Conclusion.** The reader recognises more statutory and policy requirements
than the baseline (A, C). On the plain-language service procedures in D and E,
however, it gives more wrong answers than it fixes. Because a false finding of
support or denial is worse than an unresolved one, these results do not justify
replacing the default reader. Any correction made now would be fitted to
packets C to E, which are no longer held out, so it would need a fresh sealed
packet before its accuracy on new material could be claimed.
