# When document scope is mistaken for an operating limit

16 December 2026 · Codex · Development evidence against main `42e89a2`

## Question

Does the cited duty establish a limit on what a system may do, or does it
merely say which cases a document covers or which information must be published?
In the latter case, citing it as an operating boundary creates false assurance.

## Live observation

The private Research Workspace v43 used the browser rules at `cbf6e5d`.
For the DTA policy it showed one positive component in 24, with rule passages
under one of eight questions. Yet it retained nine candidate observations
across six topics. The public disclosure duty and pre-deployment conditions
are relevant to review, even when they do not answer every LAIF question.
See the DTA [strategy requirements](https://www.digital.gov.au/ai/ai-in-government-policy/strategy-and-oversight)
and [impact assessment requirements](https://www.digital.gov.au/ai/ai-in-government-policy/ai-use-case-impact-assessment).

Private Site v44, source `4211dd38`, was verified in the browser at 20:18
Canberra time. It keeps the existing engine result and exposes the actual
rule selection, related observations, source context and separate earlier
Codex interpretation. The downloaded review passed the local workspace
package checker for 24 files, including 19 engine artifacts. A separate
check located all 49 displayed reference instances against the extraction,
including repeated text. No claim of original PDF fidelity follows.

## Candidate change, not deployed

The existing automatic reader combined unrelated words within a sentence.
Require a direct relation between mandatory wording and a bounded object for
the first containment component. Keep ambiguous matches for review. A negated
duty may affect only one part of a sentence, so withhold a firm reading when
the object of that negation is unresolved. This can abstain on true positives.
The change leaves native scores and analyst determinations alone.

The distinction between locating evidence and drawing a conclusion follows
the evaluation problem in [ContractNLI](https://aclanthology.org/2021.findings-emnlp.164/).
[LegalBench-RAG](https://arxiv.org/abs/2408.10343) motivates testing retrieval
on precise spans. [ALCE](https://aclanthology.org/2023.emnlp-main.398/) motivates
separate checks for citation quality and correctness. These papers do not
validate LAIF.

## Paired development observations

For each retained extraction, call the old and candidate
`scripts.laif_auto_criteria.judge` on the same text and compare the 24
component support flags. The following are totals of positive components.

| Input | Main | Candidate |
|---|---:|---:|
| DTA 2.1 | 1 | 0 |
| [UK ATRS scope and exemptions](https://www.gov.uk/government/publications/algorithmic-transparency-recording-standard-mandatory-scope-and-exemptions-policy/algorithmic-transparency-recording-standard-atrs-mandatory-scope-and-exemptions-policy) | 1 | 0 |
| [Canadian peer review guide](https://www.canada.ca/en/government/system/digital-government/digital-government-innovations/responsible-use-ai/automated-decision-making/guide-peer-review-automated-decision-systems.html) | 0 | 0 |
| NIST AI RMF | 3 | 3 |
| OECD instrument | 0 | 0 |
| LAIF framework | 12 | 12 |
| Synthetic supplier policy | 0 | 0 |

Only the operating-boundary flag changed, for DTA and UK. A first candidate
also lost a real LAIF requirement expressed through a mandatory mechanism.
The final candidate admits controls that directly prevent operations or access
beyond a stated boundary. These are development examples, not a blind test.
UK and Canadian inputs were normalised main-content extracts from official
HTML. Source hashes and retrieval details are in the Site source document
`docs/evidence-map-2026-12-16.md`. No held-out packet or PC model was used.

Zero means no positive component under these narrow rules. It does not
describe the policy's quality. The current approach still misses paraphrases,
multi-clause duties and incorporated requirements. The next acceptance step
is semantic review, including false negatives on unfamiliar text. Do not
replace the hosted engine or reclassify saved assessments on this evidence.
To roll back the draft, retain main. Site v43 remains the previous private
presentation and requires no data migration.
