# Frozen reader on three earlier public-source studies

Does the extra evidence check improve readings across other published documents? It reduced incorrect firm claims on packets B and C. All three of the earlier studies lost one correct reading. None gained a correct reading. These are paired comparisons on previously exposed development material.

The exact reader revision was `45cb2041816dea141a36bbfd11d041915fe9a7a0`. Each reader received the same original passage and rubric component. Source titles, reference labels, other passages and annotation notes were excluded from its request. The comparison used the installed Qwen model with the same weights and settings for every passage. The candidate reused all 85 identical first requests. It made 22 additional local model calls. Each of the six files of predictions reproduced exactly offline.

| Packet | Real passages / targets | One-call exact | Checked exact | One-call wrong firm | Checked wrong firm | Checked sent for review |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · US and UK official passages | 20 / 21 | 18/21 | 17/21 | 2/16 | 2/15 | 0 |
| B · US Code extracts | 18 / 42 | 31/42 | 30/42 | 10/32 | 8/29 | 4 |
| C · public service procedures | 19 / 22 | 12/22 | 11/22 | 9/19 | 8/17 | 1 |

The denominator for wrong firm is the number of firm predictions, including MIXED. All 85 targets received an output from each reader. The older reference schemes supplied EXPLICIT, CONTRARY and UNRESOLVED. A MIXED prediction therefore disagrees with every reference in these packets. Even excluding the three MIXED predictions in each of B and C leaves five incorrect firm claims on each packet.

## What changed

- The checked reader lost two positive findings about consistent treatment. In A it missed a common standard for different classes of contractors which permits different outcomes. In C it missed a school waiting-list rule that applies the same admissions criteria when ranking pupils.
- In B, a statutory exemption requires certification and a published factual basis. The one-call reader recognized that justification. The check sent the item to review. Three other incorrect assertions of a justified exception across B and C were also sent to review. Those referrals reduced overclaiming while leaving the requested questions unanswered.
- All 136 quotations from the checked reader were exact source slices. B includes reference evidence for its decisive labels. Of the 21 decisive B answers with the correct direction, 18 cited a span that covered a complete registered anchor. The other three had no overlap. A and C provide class judgments without registered witness spans. Exact source spelling there verifies the citation, while semantic relevance still requires review.

## Enrollment and overlap

A supplied 20 official passages from 14 archived source snapshots and 12 separately identified invented stress passages. All official passages were included. B supplied 18 passages from 18 archived US Code sections. C supplied 19 passages from nine service sources, including Services Australia from the original preserved snapshot. A and C were recovered by verifying the original response and normalized-source digests, then the original passage offsets and hashes. B’s original source checker reopened the retained House HTML, its paragraph identifiers, the passage bytes and the reference anchors. Recovery required no publisher requests.

All 57 passages were compared with the prior round 1/D/E development excerpts. None had an identical passage hash, identical source response bytes or source URL, or a shared consecutive sequence of 12 case-folded words. Common subject matter, shorter wording and model-training exposure remain possible. The three packets use single internal AI references and deliberately selected passages. They provide no independent human adjudication, population estimate or replacement for the registered D1 evaluation.

B’s earlier overlap audit flagged B01, B03 and B07 as editions of US Code sections also represented in A. These are precisely the three B passages with shared 12-word sequences in this run. Both readers got 26/34 on the section-disjoint B targets. C’s original secondary analysis omits C05, C08, C10 and C14. In that subset the readers got 12/18 and 11/18 respectively. All overlaps remain in their original primary denominators.

## Reproduction

The [numerical receipt](./abc-transfer-results.json) records source and prediction digests, enrollment, per-target directions and source overlap. Each judgment lists its target ID, reference label, one-call prediction and checked prediction in that order.

Run the [audit helper](./abc_transfer.py) on a worktree containing the frozen implementation and the helper. It verifies the code against the exact revision. The original packet-B verifier requires Beautiful Soup 4.13.4. The existing private `.local-evidence` tree supplies the archived publisher responses and previous comparison texts. To repeat a live run, select a new private output directory. To verify the original run entirely offline, use its existing output directory.

```powershell
py -3.11 -B -X utf8 docs/research/reader-functional-20261210/abc_transfer.py enroll Z:\LAIF\.local-evidence Z:\LAIF\.local-evidence\reader-abc-transfer-20261210
py -3.11 -B -X utf8 docs/research/reader-functional-20261210/abc_transfer.py replay Z:\LAIF\.local-evidence Z:\LAIF\.local-evidence\reader-abc-transfer-20261210
```
