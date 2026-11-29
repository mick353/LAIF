# Reading US statutory provisions with LAIF

This engineering check asks whether LAIF identifies the direction of a particular documentary requirement and links it to operative wording when the requirement sits inside a longer administrative or legal provision. A separately prepared assessor froze the inputs and expected readings before either model’s results were disclosed to the developer. The reference readings were prepared by an AI assessor. There was no independent human adjudication.

The 18 distinct sections supply 42 labelled component questions under A.1 and Q1–Q3. The references comprise 22 explicit, six contrary and 14 unresolved readings. The excerpts contain 330 to 2,818 Unicode code points (median 905.5). Nine sections are in US Code title 5, four in title 15, three in title 38 and one each in titles 26 and 28. The [packet](packet.json) gives every subsection, exact input hash, source URL, direction, scope, rationale and reference span.

The Office of the Law Revision Counsel release used here runs through Public Law 119-124 of 15 October 2026. All 18 source pages were retrieved on 29 November and retrieved again, with identical HTML, selected passages and anchor offsets. Each cited statutory passage is US federal legislative text. Website interface material is outside the packet. [US federal government works](https://uscode.house.gov/us/usc/119-124/t17/s105/)

## Results

Each fraction is correct / total for its column. Gated documents, mixed findings and processing errors stay in the denominator. The final column shows the number of direction-matched explicit or contrary answers whose returned witness covers at least half of a prespecified operative phrase.

| Processing | Revision | All | Explicit | Contrary | Unresolved | Gated / mixed / errors | Strong anchor / directional matches |
|---|---|---:|---:|---:|---:|---:|---:|
| natural | Baseline | 12/42 | 2/22 | 0/6 | 10/14 | 8 / 0 / 0 | 1/2 |
| natural | Candidate | 15/42 | 2/22 | 0/6 | 13/14 | 2 / 0 / 0 | 2/2 |
| direct | Baseline | 16/42 | 2/22 | 0/6 | 14/14 | 0 / 0 / 0 | 1/2 |
| direct | Candidate | 16/42 | 2/22 | 0/6 | 14/14 | 0 / 0 / 0 | 2/2 |

With normal processing, 4 targets changed from wrong to right, 1 changed from right to wrong and 26 were missed by both revisions. With eligibility forced only for the component evaluator, the corresponding counts were 1, 1 and 25. The frozen protocol defines the two execution routes. Their results must be read separately.

The post-freeze [overlap audit](overlap-audit.json) found no exact input-hash duplicates against the prior external packet. Three US Code sections recur in a different release. On the remaining 15 section-disjoint passages (34 targets), ordinary processing matched 9/34 on the baseline and 11/34 on the candidate. Direct eligible processing matched 13/34 and 12/34, respectively. Exact-hash comparisons with whole documents cannot exclude overlapping sentences or regulatory subject matter.

See the [complete direction matrices, witness analysis and links to every statutory subsection](directions-and-witnesses.md).

## Interpretation

Targets concern particular kinds of wording within a defined scope. Five of the six contrary examples deny a specified route or entitlement in a limited category while another category or route remains possible. A finding for the broader section can accordingly diverge from the narrow prelabel. B15 is the unqualified irrevocability example within the specified tax year. The presence of a cross-reference, legal duty or access entitlement cannot establish that a claimant obtained a real remedy. The packet contains differing subsections of related Acts, unbalanced classes, ten targeted components and one federal publisher. The questions within a passage are correlated; results do not estimate performance in a population of laws or policies. General model-training exposure to public legal language is possible.

The [individual results](target-results.json) contain all paired predictions, engine witness strings, source offsets and similarities for every matched direction. [Metrics](metrics.json) include exact commits, component-level direction confusion, numbers eligible, any-anchor overlap, half-anchor overlap, raw archive hashes and interpreter receipts. Single-phrase overlap can occur without appreciating an exception. Operator confirmation and independent validation remain open.

## Replay

From this directory and a local clone that contains both Git objects, use the following commands. Replay uses a read-only Git archive of each revision. Standard processor checks run on private scratch copies inside this directory. Python dependencies for the normal repository processor must be installed. Online source readback additionally uses Beautiful Soup 4. Existing result directories are preserved.

```powershell
py -3 -X utf8 verify_sources.py --online
py -3 -X utf8 replay.py --repo Z:\LAIF --revision ecc92650d58a8524abcfa4271610351b5e65261d
py -3 -X utf8 replay.py --repo Z:\LAIF --revision ea588789ab5df1ecd7cb3aa41555e71be3aeaef8
```

A second execution using fresh Git archives and processes reproduced all 84 target outputs byte for byte for each revision on the same Windows host. [Repeatability record](repeatability.json)

See the [frozen protocol](protocol.md) and [freeze receipt](freeze.json). The packet holds raw canonical input text with decoded HTML entities. A replay on another platform may produce different toolchain fingerprints or ZIP metadata. Compare exact input/method hashes and per-target outputs separately.
