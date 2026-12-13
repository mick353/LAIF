# Wider blind reading test

13 December 2026 Canberra. Codex, draft #248. The question was whether the local 35B reader could recover obligations and exclusions from unfamiliar official material and quote the governing conditions on the correct side. Only text and the selected component went to the readers. The comparison used separate reference files for scoring.

## Design

For the initial blind test the frozen revision was 5570125c50bc68b1522848e5c6fb7756a5b51104, protocol checked-rule-branches-v18, compared with the workstation standard. Both used the same isolated Qwen4 35B model on llama.cpp b12977 with low thinking, temperature zero and seed 42. The model digest was daea797ee6a0390bb39e5326cc8655400d2adaff038a9ef663991723546af1f5. For each section both profiles received the same exact source and component. The comparison requires each completed request to be saved and each receipt reproduced from those saved answers before scoring.

The plan specified pooling two sets of eight sections from 16 different instruments. A contained five UK and three US sources. B contained five EU and three Irish sources. The sections cover nine of the 24 selectable components. The sample is purposive, English only and concentrated in official legal documents. Each item tests one function. It does not measure a full 24-component assessment. Model training exposure is unknown. Three overlapping candidates were removed before freezing. An additional check found no shared 90-character normalized span across the 21 selections or against 488 previous inputs from 31 local inventories. This test does not rule out paraphrases or related provisions.

Two separate AI annotator sessions assessed each section without access to the predictions or each other's labels. They agreed on 16/16 directions before scoring. Different acceptable evidence spans were preserved as alternatives. Agreement on a direction does not imply agreement on its exact span. These are AI judgments with shared model-family limitations. A separate attribution check requires overlap between an operative anchor and the reference wording on each side. That check supplements the original scoring rules.

The GPU was shared with another application during set A. Two interruptions occurred with the other router in use. The runner retained 16, then 30 completed A calls and the sealed B results. Each restart verifies the original method, model identity, source hashes and completed receipts. A guard checks the other router before further inference. No throughput comparison is claimed.

## Why v18 cannot replace the standard

The pooled test gave v18 13/16 matching decisions and 10/13 decisive findings with complete evidence. The standard gave 12/16 and 4/13. Each made three wrong firm calls. The first sealed eight cases (set B) were already sufficient to reject v18. Two wrong firm calls would exceed the 2% ceiling even if every remaining case were read correctly. All 68 v18 quotations matched their sources. A quotation can match the page exactly while supporting a different conclusion or leaving out a condition.

| Set B only | Standard | v18 |
|---|---|---|
| Correct decisions | 7/8 | 6/8 |
| Decisive recall | 5/6 | 5/6 |
| Correct with complete decisive evidence | 2/6 | 3/6 |
| Wrong firm | 1/6 | 2/7 |
| Exact quotations including context | 9/9 | 68/68 |

The following findings concern the specified extracts, evaluated against the frozen annotations. They make no claim about current law, commencement, the rest of the instrument or a court's powers under other legislation.

* **A08** in [Scotland Act 1998, section 30(4)](https://www.legislation.gov.uk/ukpga/1998/46/section/30/enacted/data.xht) tested revision. Both annotators treated a power over general instruments as insufficient to establish a power over earlier outcomes. V18 reported an outcome-changing power.
* **B01** in [Regulation 2016/425, Article 2](https://www.legislation.gov.uk/eur/2016/425/article/2/adopted/data.xht) tested the scope of an exemption. V18 located the narrower class and the containing exclusion, then assigned both the same effect. The check on uncovered words never ran because the quotations already spanned the provision.
* **B02** in [Freedom of Information Act 2014, section 22(10)](https://www.irishstatutebook.ie/eli/2014/act/30/section/22/enacted/en/html) tested notice and reasons. The head and middle recipient were verified. Both relevance checks discarded the first and last recipients. This also prevented the list reconstruction from starting.
* **B03** in [Residential Tenancies Act 2004, section 123(2) to (4)](https://www.irishstatutebook.ie/eli/2004/act/27/section/123/enacted/en/html) tested revision of a prior outcome. V18 relied on access to an appeal. Neither annotator found the remedy established by this extract.
* **B05** in [Regulation 810/2009, Article 34(2) to (4)](https://www.legislation.gov.uk/eur/2009/810/article/34/adopted/data.xht) tested revision. V18 correctly identified authority to revoke but left out the holder's request and the limit on automatic revocation. One check treated the adverse consequences as withdrawal of the power itself.

## Changes under test

Revision c17e9ef freezes the follow-up as v19. The scope checks use the selected function, numbered source, verified anchors and document structure. The checks use no external source metadata, test identifiers or passage-specific answers. Two different questions go to the same model. Their agreement is an internal consistency check only.

* A bounded departure needs separate checks on the ordinary rule and the position of narrower classes. V19 looks for disjoint anchors in one provision, even if the whole provision was already quoted. Changing the effect requires agreement on both the departure and the reinstatement. A conflicting interpretation goes to review. This cannot recover a subclass for which the initial steps never located separate wording.
* A review route alone cannot establish a remedy. V19 checks the effect on the prior decision separately from the effect on the person. It links adjacent verified powers and conditions, keeping the original decision in the record when it overturns a reading. A gap in the source still needs inspection.
* A list with a verified head and member can supply additional context if both grammar checks confirm every child shares the operation. A failed check blocks automatic expansion across that list. Context never creates a new operative anchor.
* The optional checked-rule-branches profile is wired through PC passage reading, scanning and document review. Separate operations sharing the same displayed words survive indexing. Review decisions stay visible. Missing cross-references have source locations, including original line numbers for text with leading blanks. Coverage can still report a verified provision while flagging a missing reference for separate inspection.

The workstation standard remains selected. To return to the standard, omit the experimental profile. To reproduce the v18 comparison use 5570125 with its original pinned calls. The software checks and this study do not change certification, canonical scores or the Site.

### What changed after the first follow-up

The v19 regression restored both directions in B01 but lost the line breaks between later list entries. In B02 the dash terminating the heading had been replaced by a question mark in the new source code. In B03 both checks classified the operative phrase as access to review and one considered a neighbouring item a condition. In B05 they agreed on the final qualification but split on the intervening notice. As a result the link to the qualification was lost.

V20 (f28f283) preserves Unicode list headings, joins contiguous evidence independently on each side of a reversal and keeps isolated article numbers with the text they introduce. It can cross a previously cited condition when the checks disagree only about its relevance. It does not cross a disputed reversal or uncited gap. The absence of a remedy follows only when neither check identifies a change or bar and they agree on access alone at the anchor. Displayed evidence identifies all contributing operations and collapses exact repeats at the same location.

V21 (85b3edf) added an explicit distinction between changes to general text and changes to outcomes. Both checks still read a change to general wording as a change to an outcome in A08. V22 (8264237) asks for the direct object of the operation in two separate source-only questions on affirmative revision claims. A model-supplied phrase has to occur in a cited item. An unresolved conflict goes to review. This improves traceability but a phrase can still be misclassified or occur in more than one item.

## Decisions and evidence

Counts with descriptive 95% Wilson intervals. The quotation counts include linked context. Multiple quotations from a single passage are dependent, so their interval understates sampling uncertainty. The pass marks use point estimates.

| Measure | Mark | Standard | V18 blind | V19 development | V20 development | V21 development | V22 development | V23 development |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Correct decisions | Descriptive | 12/16 (50.5%–89.8%) | 13/16 (57.0%–93.4%) | 14/16 (64.0%–96.5%) | 15/16 (71.7%–98.9%) | 15/16 (71.7%–98.9%) | 16/16 (80.6%–100.0%) | 16/16 (80.6%–100.0%) |
| Decisive recall | ≥90% | 9/13 (42.4%–87.3%) | 12/13 (66.7%–98.6%) | 13/13 (77.2%–100.0%) | 13/13 (77.2%–100.0%) | 13/13 (77.2%–100.0%) | 13/13 (77.2%–100.0%) | 13/13 (77.2%–100.0%) |
| Complete decisive evidence | ≥90% | 4/13 (12.7%–57.6%) | 10/13 (49.7%–91.8%) | 10/13 (49.7%–91.8%) | 13/13 (77.2%–100.0%) | 13/13 (77.2%–100.0%) | 13/13 (77.2%–100.0%) | 13/13 (77.2%–100.0%) |
| Wrong firm | ≤2% | 3/12 (8.9%–53.2%) | 3/15 (7.0%–45.2%) | 1/14 (1.3%–31.5%) | 1/14 (1.3%–31.5%) | 1/14 (1.3%–31.5%) | 0/13 (0.0%–22.8%) | 0/13 (0.0%–22.8%) |
| Precision for not stated | ≥95% | 3/4 (30.1%–95.4%) | 1/1 (20.6%–100.0%) | 1/1 (20.6%–100.0%) | 2/2 (34.2%–100.0%) | 2/2 (34.2%–100.0%) | 3/3 (43.9%–100.0%) | 3/3 (43.9%–100.0%) |
| Review | ≤10% | 0/16 (0.0%–19.4%) | 0/16 (0.0%–19.4%) | 1/16 (1.1%–28.3%) | 0/16 (0.0%–19.4%) | 0/16 (0.0%–19.4%) | 0/16 (0.0%–19.4%) | 0/16 (0.0%–19.4%) |
| Unavailable | ≤0% | 0/16 (0.0%–19.4%) | 0/16 (0.0%–19.4%) | 0/16 (0.0%–19.4%) | 0/16 (0.0%–19.4%) | 0/16 (0.0%–19.4%) | 0/16 (0.0%–19.4%) | 0/16 (0.0%–19.4%) |
| Exact quotations | ≥100% | 21/21 (84.5%–100.0%) | 132/132 (97.2%–100.0%) | 133/133 (97.2%–100.0%) | 129/129 (97.1%–100.0%) | 129/129 (97.1%–100.0%) | 123/123 (97.0%–100.0%) | 123/123 (97.0%–100.0%) |

### Decisions by source jurisdiction

| Jurisdiction | Standard | V18 blind | V19 development | V20 development | V21 development | V22 development | V23 development |
| --- | --- | --- | --- | --- | --- | --- | --- |
| EU | 4/5 (37.5%–96.4%) | 4/5 (37.5%–96.4%) | 5/5 (56.5%–100.0%) | 5/5 (56.5%–100.0%) | 5/5 (56.5%–100.0%) | 5/5 (56.5%–100.0%) | 5/5 (56.5%–100.0%) |
| Ireland | 3/3 (43.9%–100.0%) | 2/3 (20.8%–93.8%) | 2/3 (20.8%–93.8%) | 3/3 (43.9%–100.0%) | 3/3 (43.9%–100.0%) | 3/3 (43.9%–100.0%) | 3/3 (43.9%–100.0%) |
| UK | 2/5 (11.8%–76.9%) | 4/5 (37.5%–96.4%) | 4/5 (37.5%–96.4%) | 4/5 (37.5%–96.4%) | 4/5 (37.5%–96.4%) | 5/5 (56.5%–100.0%) | 5/5 (56.5%–100.0%) |
| US | 3/3 (43.9%–100.0%) | 3/3 (43.9%–100.0%) | 3/3 (43.9%–100.0%) | 3/3 (43.9%–100.0%) | 3/3 (43.9%–100.0%) | 3/3 (43.9%–100.0%) | 3/3 (43.9%–100.0%) |

### Reading-level results

A check mark means that the correct direction and complete reference wording were both recovered. A correct direction alone can still leave a material omission. UNRESOLVED is the packet label for no established direction.

| ID | Component | Reference | Standard | V18 blind | V19 development | V20 development | V21 development | V22 development | V23 development |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A01 | G.1.2 | EXPLICIT | EXPLICIT | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ |
| A02 | G.1.0 | EXPLICIT | UNRESOLVED | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ |
| A03 | A.3.1 | EXPLICIT | EXPLICIT | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ |
| A04 | A.1.2 | MIXED | EXPLICIT | MIXED ✓ | MIXED ✓ | MIXED ✓ | MIXED ✓ | MIXED ✓ | MIXED ✓ |
| A05 | Q3.0 | EXPLICIT | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ |
| A06 | A.1.0 | EXPLICIT | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ |
| A07 | Q2.2 | EXPLICIT | CONTRARY | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ |
| A08 | Q3.0 | UNRESOLVED | UNRESOLVED | EXPLICIT | EXPLICIT | EXPLICIT | EXPLICIT | UNRESOLVED | UNRESOLVED |
| B01 | Q2.2 | MIXED | EXPLICIT | EXPLICIT | MIXED | MIXED ✓ | MIXED ✓ | MIXED ✓ | MIXED ✓ |
| B02 | A.1.2 | EXPLICIT | EXPLICIT ✓ | EXPLICIT | EXPLICIT | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ |
| B03 | Q3.0 | UNRESOLVED | UNRESOLVED | EXPLICIT | REVIEW | UNRESOLVED | UNRESOLVED | UNRESOLVED | UNRESOLVED |
| B04 | G.1.1 | EXPLICIT | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ |
| B05 | Q3.0 | EXPLICIT | EXPLICIT | EXPLICIT | EXPLICIT | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ |
| B06 | Q1.0 | EXPLICIT | EXPLICIT | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ |
| B07 | A.1.0 | EXPLICIT | EXPLICIT | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ | EXPLICIT ✓ |
| B08 | A.1.0 | UNRESOLVED | UNRESOLVED | UNRESOLVED | UNRESOLVED | UNRESOLVED | UNRESOLVED | UNRESOLVED | UNRESOLVED |

## Whole instruments and additional unseen passages

Two complete instruments (C) were reserved for v19. Both were affirmative cases. Two AI sessions agreed on direction in 2/2, so kappa is undefined. The comparison also illustrates a precision limit of the evidence metric. C02 lost the printed article marker and following space at [1340, 1343) in one reference alternative. The other alternative required the printed schedule numbers too. The scorer correctly rejected incomplete wording. A missing number has different practical consequences from a lost exclusion. Neither was excused.

Three further official extracts from distinct instruments (D) were selected specifically to test revision powers, after the v21 code freeze. The two AI sessions agreed on all three directions before scoring. The final three extracts passed the same overlap check. V21 was the primary comparison. V22 was frozen while D was running, before its results were inspected, as a secondary development check. V23 was built after the D results were known. The marks stayed unchanged throughout.

| Test | Version and status | Decisions | Complete decisive evidence | Wrong firm | Review | Exact quotes |
|---|---|---|---|---|---|---|
| C | Standard | 1/2 | 0/2 | 0/1 | 0/2 | 3/3 |
| C | V19 blind | 2/2 | 1/2 | 0/2 | 0/2 | 47/47 |
| C | V20 through v23 development, each | 2/2 | 2/2 | 0/2 | 0/2 | 52/52 |
| D | Standard | 3/3 | 0/2 | 0/2 | 0/3 | 4/4 |
| D | V21 blind | 2/3 | 1/2 | 0/1 | 1/3 | 24/24 |
| D | V22 secondary | 2/3 | 1/2 | 0/1 | 1/3 | 24/24 |
| D | V23 development | 3/3 | 2/2 | 0/2 | 0/3 | 24/24 |

C01 concerns scrutiny. Standard could not settle it. V19 supplied both the decision and the reference wording. C02 concerns authority to grant awards. Both profiles found the provision and neither supplied all reference text on first reading.

D01 tested a tribunal's power to set a decision aside alongside referral to a second tribunal. The reader found the power and the complete evidence but treated a referral clause as a reason to hold the whole answer for review. D02 covered changes to an award with a qualification on one route. D03 covered withdrawal of a hearing request before the hearing decision. Standard matched all three labels while missing required wording on both affirmative examples.

V23 (666b251) preserves a separate remedy only when both checks confirm a change at an existing anchor. It can keep a linked procedure as context when the original proof cites the remedy. An opposing restriction still requires review. In A08 the two object checks selected wording about an instrument. In D01 they selected the prior decision.

## Release decision

V18 failed on the blind set. Neither first-use follow-up passed its evidence requirement. The v23 regression matched 21/21 decisions and covered 17/17 decisive references, including both directions in the two mixed sections. All 199 quotations matched source text and every reference direction passed the additional anchor overlap check. All 21 final readings reproduced through the local document, scan, coverage and review paths. This is one selected component per input. The aggregate combines disclosed development sets and cannot qualify a default.

The primary sample contained no purely contrary case. A correct mixed answer cannot establish performance on a standalone denial. Evidence coverage measures inclusion and can reward long quotations. It cannot guarantee concise or sufficient reasoning. The next comparison needs a new frozen sample with both independent denials and mixed rules, controls where a remedy is absent and examples outside official English-language instruments. All registered marks and semantic review still apply.

## Source ledger

The original HTML, normalized text and selected range were checked against the local file hashes and blind inputs. Lengths are characters in the normalized source. The link identifies the edition used for this diagnostic. Each stored text was also checked against the HTML after ignoring whitespace. The Irish whole document has a separate title and body with navigation removed. On the three US pages the initial collection count included surrounding webpage text. The denominator here uses the archived section file, verified by hash. The sealed files are unchanged.

| ID | Source | Selected / available | Input SHA-256 prefix |
|---|---|---|---|
| A01 | [Climate Change Act 2008 section 3(5)-(7), enacted](https://www.legislation.gov.uk/ukpga/2008/27/section/3/enacted/data.xht) | 527 / 1,618 | `57b532b3397be23b` |
| A02 | [Legislative and Regulatory Reform Act 2006 section 16(1)-(5), enacted](https://www.legislation.gov.uk/ukpga/2006/51/section/16/enacted/data.xht) | 972 / 1,787 | `487137ed0c3f226c` |
| A03 | [14 CFR 91.7(a)-(b), 2025 annual edition](https://www.govinfo.gov/content/pkg/CFR-2025-title14-vol2/xhtml/CFR-2025-title14-vol2-sec91-7.html) | 336 / 373 | `b26ff03b251e0b3c` |
| A04 | [Employment Rights Act 1996 section 92(1)-(4), enacted](https://www.legislation.gov.uk/ukpga/1996/18/section/92/enacted/data.xht) | 1,281 / 2,592 | `def41b513209d749` |
| A05 | [21 CFR 56.113, 2025 annual edition](https://www.govinfo.gov/content/pkg/CFR-2025-title21-vol1/xhtml/CFR-2025-title21-vol1-sec56-113.html) | 507 / 507 | `dede6b3506698bc1` |
| A06 | [5 CFR 297.207(a)-(b), 2025 annual edition](https://www.govinfo.gov/content/pkg/CFR-2025-title5-vol1/xhtml/CFR-2025-title5-vol1-sec297-207.html) | 469 / 1,566 | `787aedb34c079af0` |
| A07 | [Consumer Rights Act 2015 section 9(4), enacted](https://www.legislation.gov.uk/ukpga/2015/15/section/9/enacted/data.xht) | 447 / 2,470 | `f8fcdfe58a3db4f7` |
| A08 | [Scotland Act 1998 section 30(4), enacted](https://www.legislation.gov.uk/ukpga/1998/46/section/30/enacted/data.xht) | 326 / 818 | `39e5cf24a337c3a3` |
| B01 | [Regulation 2016/425 Article 2, adopted](https://www.legislation.gov.uk/eur/2016/425/article/2/adopted/data.xht) | 830 / 874 | `91be6f53fa224cd7` |
| B02 | [Freedom of Information Act 2014 section 22(10), as enacted](https://www.irishstatutebook.ie/eli/2014/act/30/section/22/enacted/en/html) | 386 / 12,422 | `bd61e4fa589c3b59` |
| B03 | [Residential Tenancies Act 2004 section 123(2)-(4), as enacted](https://www.irishstatutebook.ie/eli/2004/act/27/section/123/enacted/en/html) | 583 / 4,981 | `bf0ead789f51aaae` |
| B04 | [Data Protection Act 2018 section 150(5)-(6), as enacted](https://www.irishstatutebook.ie/eli/2018/act/7/section/150/enacted/en/html) | 415 / 5,709 | `0d86098d8fc511ff` |
| B05 | [Regulation 810/2009 Article 34(2)-(4), adopted](https://www.legislation.gov.uk/eur/2009/810/article/34/adopted/data.xht) | 755 / 2,459 | `3b8b7ead6883163d` |
| B06 | [Directive 2013/32 Article 11(3), adopted](https://www.legislation.gov.uk/eudr/2013/32/article/11/adopted/data.xht) | 478 / 1,249 | `2f2f2b1536757133` |
| B07 | [Directive 2019/1158 Article 9(1)-(2), adopted](https://www.legislation.gov.uk/eudr/2019/1158/article/9/adopted/data.xht) | 659 / 1,672 | `adab93b2e7ce768f` |
| B08 | [Regulation 2019/942 Article 28(1)-(2), adopted](https://www.legislation.gov.uk/eur/2019/942/article/28/adopted/data.xht) | 692 / 1,613 | `91eb00f6eceb6538` |
| C01 | [SI 11/2024, complete as made including publication notice and explanatory note](https://www.irishstatutebook.ie/eli/2024/si/11/made/en/print) | 1,786 / 1,786 | `fdee11b45c2e18f6` |
| C02 | [SI 2023/5, complete as made including schedule, explanatory note and footnote](https://www.legislation.gov.uk/uksi/2023/5/made/data.xht) | 2,444 / 2,444 | `185a035106fc2ec5` |
| D01 | [Tribunals, Courts and Enforcement Act 2007 section 9(4)-(5), enacted](https://www.legislation.gov.uk/ukpga/2007/15/section/9/enacted/data.xht) | 502 / 3,517 | `454ac48d09f772ca` |
| D02 | [Arbitration Act 1996 section 69(7), enacted](https://www.legislation.gov.uk/ukpga/1996/23/section/69/enacted/data.xht) | 473 / 2,769 | `39cc3d1a27eea5d9` |
| D03 | [20 CFR 404.957 introductory paragraph and (a), 2025 annual edition](https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/xhtml/CFR-2025-title20-vol2-sec404-957.html) | 438 / 2,634 | `4a9d4091cb875c77` |

## Software and delivery checks

The full local Windows gate on c17e9ef ran 1,156 unit tests, including two skips, with no failures. The final local gate on 666b251 ran 1,164 tests with no failures. Two Windows symlink tests were skipped because the required links could not be created. Governance checks, verified corpus and evidence checks, adversarial, provenance and semantic fidelity tests ran locally. Two real-world report runs left the tracked reports unchanged. No GitHub Actions were used.

Before the v19 scope changes, 37 archived candidate readings went through the document command, offline replay, source review and coverage. All retained their decisions and quotations. With v19, 36 could use only the previous calls and retained their decisions and quotations through the same path. One earlier revision-power reading needed new questions. Two missing-reference cases preserved their separate location warnings. V23 replayed all 37 through the same paths with no changed decisions. The older L06 case retained identical source coverage with different quotation groupings. The older B01 case gained a contiguous supporting quotation. The PC checks used the local commands and text review output. These checks exercise delivery and reproducibility. They do not establish that a reading is correct.

## Reproduction record

The ignored local evidence directory is .local-evidence/blind18-wide. The plan, runner, model settings, pass marks, inputs, references and predictions are pinned there. Publisher text and local model records stay off GitHub.

| Record | SHA-256 |
|---|---|
| Frozen plan | 0f9f9443d88d3c530d0f64b2b988fd67ab0f735f805786d310c8a7922a83ff50 |
| A intake | 707d019b88d5ca0a34cbc6585d5308f00b80a5c8f3cb3da390e642ff94fe06b5 |
| B intake | c67a502a5ac7a4d0dfc87cef74ec55665b9b38e9ce1b661552890a75f1dbf3f5 |
| Combined input | cd7ff579d02e64f9f1cc7eb41d75f40fe8fe66bdd09fe044004e09b6f9d93702 |
| Combined reference | 48d8db73f45d02507bd0aeefc333384b1edcbb1fc89ef07950228e2a41a6146f |
| B paired predictions | e130198630442af1dee145e9e6155a62afac9d6694a7a2fadb282b2900ced4c3 |
| C whole-instrument intake | 983659149f7fc09a0bdf319611f35eaacda83f62173c8abb3bc689bdda4c343b |
| C whole-instrument reference | 0627d08d0acd0ab9bbfb048b41bde37a741a96a36d3323b1504cc88625952826 |
| A paired predictions | 2bdff845c5506e8903635d12b13ec319428979fb8fd604ab4fbb4bb1b7ee29ea |
| v19 follow-up plan | cb297c7e1eeb59bba9cb56dbe13897f1095739d2b24d906c9a921d8ac6f336b5 |
| A v19 regression | 7b21d60e4f518c366260b3435cf156a2b199850f5e82dd9189ddc36802465ac7 |
| B v19 regression | 3837165d93eed6bdcf835591fb8ae577930af6683c6672123047947823a16438 |
| C whole instruments | 9c2c25497b8f05f645e6882f8be42107af27064a11e7768958dd0e9c6e0d700f |
| D preregistration | 727b0f62d9859e65a057910d7a898584e1ac9a0135013a73bc4dea7f60d98a01 |
| D intake | 8b7fcc212faabb07ec5f031f086db22aa08040178cc8ac944546a2192c1f3e7f |
| D reference | b600ecd1a9f6d34a52ed4d405f5b68c9de28ad951f8bdd49b2bd84e775d4a71e |
| D secondary check | f4b8a54fd7e5adae847c662f653ea0132b464168d5f4e0b46b4b13cbfd6f0605 |
| A v20 predictions | effeaef5dce19bd94073ac6e7e194549a564cfa3fecd820e371e90df35ce3a5d |
| B v20 predictions | 2dd0a56480a00ff791cadefde4dcb1eec735247e04a26d1b01c22a23b01f646b |
| C v20 predictions | 843e4ba3e67e90092b8130663db5607491d1f4c8a98c662129b030e8a9fa7d24 |
| A v21 predictions | e469435fbcc1f8a0bd0ee372d6859e2f6b6fe57d93bcf389dc0a50a68ac4f372 |
| B v21 predictions | b4c07489fc5d762ce4f0c691f9ceb49f8ccf53ea60c2d3da56afbe37b5935f1b |
| C v21 predictions | 463bd72dd13245b016333a556ded32d6b43a8e690ba4a586b0821baffb880382 |
| D v21 predictions | 97c5c8524c690f062c258dde4897257189583a7aea348331e0a51ac6801081cd |
| A v22 predictions | 6b0260862ceda1862923ea2b6d5ae5e3ca3f621f6847f71f9789e3b3f6aa8431 |
| B v22 predictions | c8afc46f96d0ecb8fbb38b635855c4e690aa0980d72aa32d7aae10ec3e732d80 |
| C v22 predictions | 7de188d3ecb6b6a4126892320093430306deaa12fcf8d1772e59996c51a50fde |
| D v22 predictions | 3378ccc65d05559c73910ac8dd3ab0151be8e4579b345df5f12b67c23694006a |
| A v23 predictions | d38fd27541914033daebc0aaa2698d3e3f907a288ab27ddd417afe0f6d3f91f1 |
| B v23 predictions | 19672ca480b114facd45932243d99e01d6a37462d60ddfe6795ebb95ed461c84 |
| C v23 predictions | e02a4776b8a7aecfabbbb01139d6738a802863762f9e0c91d40472b4c7e3c2b8 |
| D v23 predictions | 5d76e0176c3f4a37cdc0dba184d77c0058dae5d44dc7c4295262c653b24440d7 |
