# Does the reader attach a rule to the right party, object and circumstance?

The question was whether LAIF can recover the operative meaning of unfamiliar
wording without learning document names, matching known passages or relaxing
its acceptance criteria. All model calls used the installed local Qwen
`qwen3.8:27b-q8_0` on Ollama 0.40.21. The round 2 material stayed sealed.

## Checking each proposed provision against its own source

The model selected a clause from the original passage for each individual provision.
The method recovered all three earlier correct decisions lost by the checked reader
on A/B/C and one additional correct decision. Across these 85 previously used
judgments it reached 62 correct, with 20 incorrect firm decisions out of 66.
The earlier operative reader reached 61 correct (21/67 wrong firm); the checked
reader reached 58 correct (18/61 wrong firm). Restoring two correct positive
decisions and a third previously withheld decision came with renewed overconfidence
on two unresolved cases. One more previously withheld case was correctly resolved
as lacking the provision.

On the 60 round-one judgments it still reached 53 correct with 5/42 wrong firm.
It reached 16/18 on D and 11/11 on E; only E met all acceptance marks.
It reached 8/8 on the eight newly registered examples (versus 7/8 for the
checked reader), while on the preceding 16 authored cases it reached 13/16
with three wrong firm calls. These are development results. The new profile
stays experimental. For each group the [measurement record](provision-results.json)
contains counts and hashes from offline replay of all four profiles.
The two prospective groups use internally authored references.

## Reading the source around the selected words

We gave the ordinary PC passage command a complete UTF-8 document and selected
one line. Each controlled family keeps the selected wording and the requested
component identical, while changing the governing clause or the incorporated
provision elsewhere in the file. Expected answers were recorded before running
each set. The second set introduced new settings after the first set had been
used for diagnosis. Both sets are authored English examples.

| Complete source families | Selected line alone | With verified source context | Errors after adding context |
|---|---:|---:|---|
| Initial ten documents | 4/10 | 9/10 | A spreadsheet layout standard was read as equal treatment. |
| Eleven transfer documents | 4/11 | 10/11 | Common design criteria for recital programme covers were read as equal treatment. |

In the transfer cases the reader found an expressly barred power, distinguished
the applicant from an internal recipient, and recovered both sides of an
exclusive information right. It followed the uniquely identified section
governing reinstatement, and recorded a missing section for review. All 42
saved readings replayed offline. The ordinary PC review command reopened
each opinion against its original file. Every returned quotation matched the
original normalized source at the recorded position.

The strongest possible deterministic system given **only** the selected words
and component could get at most 5/10 and 5/11 respectively. Each identical
input would have to receive one answer even though its documents have different
governing provisions. This bound applies to these controlled cases. The
examples share sentence structures and do not estimate accuracy across
legislation, organisations or languages.

## What changed in the PC reading

The optional operative-evidence reader assembles the original heading and list
introduction with the selected item before asking who acts, who receives the
effect and what the act concerns. It can follow unambiguous, expressly internal
section references and numbered subparts through the source, including a chain
of references. A missing, ambiguous or oversized dependency holds the result
for review. The offline review displays verified source lines and checks that
the stored model answer reproduces the conclusion. In a self-contained
sentence where the model chooses both directions, a second reading must locate
distinct exact clauses before the original conflict can be accepted as mixed.

## Can more detailed readings reduce confident errors?

The table counts exact agreement with the reference label. A firm answer says a
provision is present, expressly ruled out or mixed. The wrong-firm column uses
only firm answers as its denominator. A complete pair requires both labels
to be correct when a meaningful detail changes. Round 1, D and E were already
disclosed development packets. The 24 passages in the pairs are authored
examples. Each profile saw identical input within each comparison.

| Reading procedure | Round 1 correct / 60 | Round 1 wrong / firm | D correct / 18 | E correct / 11 | Complete pairs / 12 |
|---|---:|---:|---:|---:|---:|
| Original operative selection | 51 | 7/44 | 16 | 11 | 8 |
| Select exact clauses and identify their scope | 48 | 9/45 | 16 | 11 | 8 |
| Check the act, affected party and circumstances against the target function | 37 | 12/35 | 13 | 9 | 8 |
| Check positive and negative evidence separately | 38 | 12/40 | 15 | 8 | 7 |
| Check distinct clauses when both directions select the same sentence | 51 | 7/44 | 16 | 11 | 9 |
| Reconstruct the provision and challenge the reading | 43 | 12/42 | 18 | 10 | 3 |
| Identify participants, objects and effects in explicit output fields | 45 | 12/44 | 16 | 10 | 7 |
| Reconsider disagreements among three proposed readings | 44 | 14/47 | 17 | 10 | 4 |
| Show the answer schema in the operative selection prompt | 49 | 10/48 | 13 | 10 | 7 |

The shared-sentence check recovered one additional complete pair while
preserving all three development packet totals. The reconstruction method
recovered all 12 stated answers and all six unresolved answers on D. Its
wrong-firm count of 0/12 has a 95% Wilson interval of 0% to 24.25%, even
under an assumption of independent sampled calls. It gave 12 wrong firm
answers on round 1 and six on the authored pairs. None of the nine
procedures met the five existing criteria on all three development packets.
A separate D-only comparison with medium model thinking produced four wrong
firm answers among 13 firm calls and returned 13/18 correct labels. Its
other packets were untested.

The three proposals compared by the disagreement resolver were the operative
reading with the shared-sentence check, the reconstruction and the relationship
reading. On round 1 they returned the same firm answer 27 times. Two of those
answers were wrong. One inferred equal treatment from comparable data (H040).
The other inferred a criterion for exceptions from a general permission (H044).
Even perfect decisions on all disagreements would leave two errors in at most
60 firm answers, above the 2% ceiling. On the authored pairs the three also
mistook a person's retirement for the retirement of a system (P07b).

The resolver's 80 round-1 quotations all matched the source characters, while
32 of the 42 stated reference answers had both a correct label and the required
reference evidence. The original reader achieved 35/42 on that measure.
Quotation integrity, semantic interpretation and evidence coverage can therefore
give different answers about the same run.

## Did explaining the output fields help?

The first relationship reader constrained its output to a schema without
explaining the meanings of its fields in the prompt. The second showed the
schema, identified the target component and defined the semantic roles.
These three changes were tested together. Ollama documents the practice of
including the response schema in the prompt. [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)

| Authored source group | Operative reading | First relationship reader | Revised relationship reader |
|---|---:|---:|---:|
| Governing provisions | 9/10 | 2/10 | 10/10 |
| Transfer documents | 10/11 | 3/11 | 10/11 |
| Additional role distinctions | 10/12 | 4/12 | 11/12 |
| New transfer documents registered before running the revision | 7/10 | Unmeasured | 9/10 |

On the new transfer cases the revised reader corrected two positive claims
about the wrong object. It still treated an unspecified permission for late
claims as a stated criterion for admission. In a separate controlled test,
showing the schema alone in the operative selection prompt increased round-1
wrong firm answers from 7/44 to 10/48. The improvement on these short role
examples does not establish a general improvement in the reader.

All comparisons use the same installed model. Several methods reuse identical,
sealed calls. No independent readings or new sample of published sources
were obtained for this comparison. The same-model annotators agreed on
54/60 round-1 reference labels before adjudication. Repeated development
testing, source clustering and developer-authored examples limit statistical
generalisation. These findings apply to the research branch and optional PC
reader. They establish no new website accuracy or release qualification.

## What changed for someone reading a document on the PC

The optional `checked-evidence` passage command checks whether equal treatment
governs the actual decision and whether an exception has stated grounds. It
reads the governing introduction and incorporated provisions when their position
in the supplied source is verifiable. For a claimed exception it attempts to
apply the stated ground to two cases. A further local call identifies what the
proposed evidence actually regulates without seeing the earlier verdict. A
reviewer can reopen the original file, see the initial and checked verdict,
and inspect the exact words and line numbers. A positive finding requires the
proof to attach to its supporting quotation or its verified governing text.
The complete original model responses are retained locally.

| Development source | Original operative reader | Checked reader | Incorrect firm calls from the checked reader |
|---|---:|---:|---:|
| 60 published round-one passages | 51/60 | 53/60 | 5/42 |
| D, 18 passages | 16/18 | 16/18 | 1/11 |
| E, 11 passages | 11/11 | 11/11 | 0/7 |
| 24 authored passages in contrasting pairs | 20/24 | 22/24 | 2/19 |
| 16 further passages spanning all four verdicts | 12/16 | 15/16 | 0/12; one further case held for review |
| 10 further passages in five paired scenarios | 6/10 | 8/10 | 2/7 |

On the separate complete-document tests the checked command read 10/10 initial
cases and 11/11 transfer cases correctly. The selected line alone gave 4/10
and 4/11. For instance, a requirement about presentation across multiple sites
was previously reported as substantive parity. In the corrected reading the
governing words identify the material that must look alike. The authored cases
test this distinction directly. The three published development packets are
the appropriate check on broader performance. All measurements are in English.

The 60-passage result still misses seven reference outcomes. The method
recovered 37/42 decisive outcomes, and 16/18 of its unresolved judgments
were correct. The decisive recall and unresolved precision missed their
respective 90% and 95% marks. Five firm errors in 42 exceed the 2% maximum.
Two previously incorrect positive findings became correctly unresolved. No
previously correct label became incorrect on this round. The number of
decisive cases with the required reference evidence stayed at 35/42. These
figures distinguish withdrawing unsupported assertions from recovering
previously missed provisions.

The three published packets exercise 12 of the PC reader's 24 component
questions. For the power to revise a decision (Q3.0), 20 of 21 labels matched
and none of 12 firm answers was wrong. For justified exceptions (Q2.2), six
of eight labels matched and two of seven firm answers were wrong. The
numerical receipt gives the per-packet counts for every component, including
those with zero observations. Sparse counts cannot establish proficiency.
We registered four new authored cases for each of the other twelve components,
including operating limits, escalation, calibration and accountability of
governance bodies. Both readers returned all 48 expected labels with no holds
and no wrong firm answers in 36 firm judgments. The cases use direct
wording and test coverage of the rubric. Thirty-five of the 36 decisive
readings covered the registered evidence. One cited the prohibition on
testing “them for concealment” but omitted the preceding sentence that
identified what the auditor would test. They establish neither performance
on published material for these components nor an improvement over the earlier
reader. [Registered component families](additional-components.jsonl)
The [reference audit](REFERENCE_AUDIT.md) compares all seven misses with
28 correctly read passages from the same components. The
[original-source trial](CONTEXT_TRIAL.md) separately tests whether showing
the surrounding publication improves a passage judgment.

Four published passages also reopened through the normal PC command against
the full original source files. H040 and H044 correctly became unresolved,
H043 correctly remained positive, and H045 incorrectly remained positive.
Offline review rejected altered source bytes and shifted character ranges
for all four. This test demonstrates which passage the reader used, including
when it interpreted that passage incorrectly.

On three further published development packets, the checked reader got 58/85
right against 61/85 for the earlier reader. Three earlier correct readings
regressed and none of its mistakes was corrected. Wrong firm answers fell
from 21/67 to 18/61. None of the 57 passages was identical to a round-one,
D or E input. The additional packets use older reference labels and some
source families overlap. They provide direct evidence against claiming a
general improvement in publication accuracy. [Transfer audit](ABC_TRANSFER.md)

We separately tested a procedure that examines every item and a procedure
that looks for the affected party in a proposed denial. The item inventory
recovered all 12 authored labels after reattaching duplicate, verifiable
citations. On round one it still gave 18 incorrect firm readings in 41 firm
answers. Looking again at previously identified denials gave 42/60 correct
and seven review holds. Re-examining all passages for a possible denial
gave 25/60 correct and 24 holds. We retained the measured failures in the
research comparison. Neither procedure is part of the checked PC command.

For a PC check from this research branch, run the two commands below. Use
the installed model tag and a new local evidence directory. The second command
rechecks the saved opinion and its quotations without consulting a model.

```powershell
py -3.11 -B -X utf8 scripts/laif_local_read.py policy.md --component Q2.2 --model YOUR_INSTALLED_TAG --reading-profile checked-evidence --start-line 12 --end-line 12 --records .local-evidence/calls.jsonl --output .local-evidence/reading.json
py -3.11 -B -X utf8 scripts/laif_review_local_reading.py .local-evidence/reading.json policy.md
```

## Reproduction

The authored sources, selected ranges and expectations are in the JSONL
files in this directory. Use a new directory for each run. From the repository
root, `check_documents.py OUTPUT --cases CASES.jsonl` exercises the normal PC
command and offline replay. `check_roles.py OUTPUT CASES.jsonl ...` compares
the relationship questions against the operative reader using the same
complete sources. Use `scripts/laif_reader_benchmark.py` with the sealed
digest of each disclosed development packet for packet-level comparisons.
`summarize.py RUN PREVIOUS --output summary.json` verifies packet identity,
sealed model records, prediction digests and registered document sources.
It checks that the live and replay score sheets match for every paired run.
The shared-sentence procedure was scored from sealed responses through offline
replay. The numerical receipt lists each metric's numerator and denominator,
the exact model identity, the failed marks and the cases corrected or made
incorrect relative to the original operative reading. RUN is
`.local-evidence/reader-functional-20261210` and PREVIOUS is
`.local-evidence/reader-clause-scope-20261210`. Publisher wording and raw
local model records remain in local evidence. [Numerical receipt](summary.json)
