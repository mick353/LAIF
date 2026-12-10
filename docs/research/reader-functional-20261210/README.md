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

The research command also tests two distinct ways to address self-contained
passages. One reconstructs the operative provisions, then asks whether a
different interpretation could still fit all the source words. A second
checks the participant and object of each act against the component
definition. A third comparison reconsiders the original when those readings
disagree. These are different readings by the same model. Publisher wording
and raw local model records are retained in local evidence.

## Reproduction

The authored sources, selected ranges and expectations are in the three JSONL
files in this directory. Use a new directory for each run. From the repository
root, `check_documents.py OUTPUT --cases CASES.jsonl` exercises the normal PC
command and offline replay. `check_roles.py OUTPUT CASES.jsonl ...` compares
the relationship questions against the operative reader using the same
complete sources. Use `scripts/laif_reader_benchmark.py` with the sealed
digest of each disclosed development packet for packet-level comparisons.
`summarize.py RUN PREVIOUS` checks the prediction digests, exact replay and
registered case identities before producing the numerical receipt. RUN is
`.local-evidence/reader-functional-20261210` and PREVIOUS is
`.local-evidence/reader-clause-scope-20261210`.
