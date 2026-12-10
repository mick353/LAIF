# Does the reader attach a rule to the right party, object and circumstance?

The question was whether LAIF can recover the operative meaning of unfamiliar
wording without learning document names, matching known passages or relaxing
its acceptance criteria. All model calls used the installed local Qwen
`qwen3.8:27b-q8_0` on Ollama 0.40.21. The round 2 material stayed sealed.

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
