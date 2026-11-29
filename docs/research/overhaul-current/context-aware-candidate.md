# Context-aware automatic documentary checks

## 29 November 2026 candidate

The question was whether the detector could distinguish a service duty from a duty to teach or write about it, and a power to change a decision from work on its paperwork. The integrated detector was frozen at commit `aa11062da7ff3d4200c48449f50d2cfe8d8f8918` before the separate evaluator opened the two unseen packets. Its source SHA-256 is `45aa659ec4f20f7077a36da600c71965b27323a00cd94c7db080820bc93ab26c`. Both packets were authored and labelled by Codex. The unit of analysis is one prespecified documentary component in one synthetic passage.

| Separate frozen challenge | Main and original draft | Integrated candidate | What the candidate missed |
|---|---:|---:|---|
| A.1, explicit support for a named transparency component | 4/18 each | **5/18** | Found 2 of 9 actual duties. Credited 6 of the 9 passages lacking that duty. |
| Q3, support, denial or unresolved for revision power | 6/18 each | **6/18** | Returned unresolved for all 18, including all 6 supports and all 6 denials. |

These counts use the direct detector with extraction eligibility set to true. The A.1 packet SHA-256 is `66c58c1a95d560170ca0758fb40cbf1ed525d2c2f56654f1857b327d259bd75e`. The Q3 packet SHA-256 is `4ddf1b726096c50753550b90314ff81ad9a1f7cc6469bcd9ae0843921f237619`. The held-back results show how much ordinary wording still escapes the rules, including excessive support on A.1. They supply no basis for relying on the detector to judge the adequacy of a policy. The results have no independent human adjudication or sampling basis for an accuracy estimate.

### Results on known wording

The published main revision `141f0c213eb53173cfdc768ed8bd9fb8b3af76bf` and original draft `5f3268dd9c968a7c8f1b430d2a9b040785657dc5` each matched 11 of 38 new A.1 development controls. The integrated candidate matched 38. The controls exercise reasons, uncertainty with limitations, personal entitlements, teaching materials, time-limited actual duties, and two duties in a sentence. Twenty Q3 development examples check assignments and denials of revision power, ten related or ambiguous acts, and a two-passage conflict. The candidate met all 20 expectations. On the original 34 context controls, main matched 14 and both draft versions matched 34. The 24 original single-component deletions still removed their targeted support.

A separate replay passed six synthetic policies through the document CLI in both external and native modes. In both modes, main had credited three A.1 components for a course, syllabus and brochure, and zero for an office required to tell applicants how it reached an outcome, describe how sure it was and provide reasons on request. The candidate gave the training document zero explicit components and the ordinary-language policy three. The mandatory control also had three. The slogan, optional and forbidden controls had zero. Formal native compliance was FAIL on all six. Operational support remained unestablished throughout. These were known development examples.

### Retained-source replay

Direct assessment of the same five hash-checked texts produced 40 criterion judgments per revision. Compared with the original draft, the candidate changed one label. DTA moved from not established to partial Q3 support on the sentence “Agencies may modify existing policies, procedures and frameworks, or create new ones.” This supports a power to change existing policy. It does not establish the other two Q3 components. The internal LAIF and clinical PDCA texts remained partial on Q3 while their explicit counts fell from 1 to 0 and 2 to 1 respectively. All five retained A.1 labels and explicit counts stayed the same. Compared with current main, eight of 40 labels changed, with four further changes to explicit component counts. The six controlled policies and all five retained inputs were also processed in both document CLI modes, for 22 runs with raw-input hashes checked. The [source manifest](predictions.json) records the distinct editions and source tiers.

All three predeclared NIST deletion experiments met their relative witness-count expectations. Removing the deactivation passage reduced the targeted witness count by one. Removing either control passage left that count unchanged. Removing all matching passages in each applicable retained criterion produced the expected absence of support in 19 cases. The other 21 had no matching passages to remove. These are sensitivity checks on chosen text.

The release candidate regenerated the corpus reports and the two synthetic reader examples. The corpus fingerprint is `a603d21e8b5439f970d207388df9dba52c8c01be2d970b93cd2a86455c148707` and the toolchain fingerprint is `c2dd6803dc646659`. The scholarly example retained its contents and the institutional example recorded the new generation date. Focused checks run with `python -m unittest tests.test_auto_criteria tests.test_q3_revision_power`. The locked earlier receipt reproduces with `python scripts/laif_criterion_comparison.py --verify`. The existing draft awaits semantic review.

## Original draft of 26 November 2026

The evidence below describes commit `5f3268dd9c968a7c8f1b430d2a9b040785657dc5`. The 29 November results above identify subsequent changes.

This candidate makes the eight automatic checks more selective about what an excerpt establishes. It retains exact character ranges and quotation hashes. It distinguishes a direct obligation, a denial, a weak mention and a passage that needs context. Authored review remains a separate judgment.

## Controlled regression results

The previous detector matched the expected witness classifications in **9 of the original 22** controlled examples. This candidate matched **22 of 22**. A second set of 12 cases was added after reading the retained-source comparison. Across all 34 cases, the previous detector matched 14 and this candidate matched 34. The later cases are regression checks for known failures. Both sets are synthetic. They do not measure accuracy on unseen documents.

The cases cover everyday language for giving reasons, requirements that wrap across lines, exceptions, mixed or negated obligations, fences, separate table cells, and the difference between an approval and escalation. For each matched witness, tests verify the quotation against its original characters, line and SHA-256. The earlier 24 single-clause deletion checks still remove the intended component while preserving the other criteria.

## Retained document comparison

Both methods read the same five retained texts from the [locked protocol](predictions.json), with SHA-256 verified before reading and CRLF normalized to LF. The comparison includes their original scope classifications. NIST and OECD remain hash-verified local conversions. LAIF and the clinical PDCA are internal comparators. Seven of 40 criterion labels changed. Two more kept their label and changed their count of explicitly supported components.

| Retained text | Check | Previous → candidate | Why the change merits review |
|---|---|---|---|
| NIST | G.1 | Partial → not established | Assigning or documenting governance review does not show that the governing actors themselves are reviewed. |
| OECD | A.3 | Partial → not established | Broad scope and authorisation wording no longer stands in for operating boundaries or escalation. |
| DTA | A.1 | Not established → partial, zero explicit components | Related reasons or explanation wording becomes visible for review. |
| DTA | A.3 | Partial → not established | Policy applicability and ordinary approval do not establish the containment safeguards. |
| LAIF | A.3 | Provisionally supported → partial, three → two explicit components | The earlier third component used routine sign-off wording as evidence of escalation. |
| LAIF | Q1 | Remains partial, two → one explicit component | The stricter passage boundaries no longer combine adjacent text into the same witness. |
| LAIF | G.1 | Partial → not established | An independent deployment investigation or a board approving a plan does not establish review of the board itself. |
| Clinical PDCA | A.3 | Remains partial, two → one explicit component | Authorisation and human escalation are assessed separately. |
| Clinical PDCA | G.1 | Partial → not established | The prior related words did not establish a governing actor as the review target. |

The NIST comparison isolates MANAGE 2.4 (interruption/deactivation) and GOVERN 1.7 (decommissioning) as their own quotations while their criterion labels stay partial. The earlier baseline packet remains reproducible from the historical method. A lower or higher label can affect what a reviewer checks first. The comparisons here establish changes in the software’s reading, with no independent labels of document adequacy.

## Remaining interpretation work

Rules can miss equivalent wording, roles established elsewhere, obligations inherited from table headings, provisions spread over several paragraphs, and carefully drafted exceptions. Some legitimate passages will move to manual review. The software still cannot judge whether obligations are enforceable, apply in a particular situation, or are carried out. Evidence targets and qualifications are recurring challenges in contract inference research. [ContractNLI](https://aclanthology.org/2021.findings-emnlp.164/)

To repeat the controlled checks, run `python -m unittest discover -s tests -p test_auto_criteria.py`. To verify the historical packet and exercise the retained-text deletions, run `python scripts/laif_criterion_comparison.py --verify`. The candidate uses the existing automatic result schema and adds a reason beside each witness classification.
