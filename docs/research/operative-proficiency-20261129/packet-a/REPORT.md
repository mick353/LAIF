# How well does LAIF recognize governance safeguards in public documents?

This passage-level test found **no net improvement** from baseline `ecc92650` to proposal `6b9e3026`. In ordinary external-framework processing, neither revision returned the expected status on any of 21 judgments about official passages. The text-evidence gate withheld judgment on 17. The other four went through and the analyser returned unresolved. When that gate was deliberately bypassed for diagnosis, the proposal recognized one of 13 explicit requirements and neither of two express exclusions. It correctly withheld a conclusion in all six examples where the text did not establish the specified control.

These results concern the cautious interpretation of individual passages. The sample does not measure whole-document evidence retrieval, native compilation, legal compliance or what an organisation does in practice.

## What changed

| Matched judgments | Ordinary document processing, baseline | Ordinary document processing, proposal | Text judged eligible, baseline | Text judged eligible, proposal |
|---|---:|---:|---:|---:|
| Official documents | 0/21 | 0/21 | 7/21 | 7/21 |
| Invented stress controls | 0/12 | 0/12 | 2/12 | 2/12 |
| Official documents excluding predeclared boundary cases | 0/17 | 0/17 | 6/17 | 6/17 |

An all-explicit guess would score 13/21 on the selected official material. An all-contrary guess would score 9/12 on the separately constructed stress controls. This comparison shows why counting only the total correct would reward the most frequent label. The test used a deliberately selected set of two jurisdictions, with a single evaluator and related passages within instruments. Rates should stay tied to these denominators.

- The proposal recognized the US creditor’s duty to give reasons for an adverse decision when the passage was judged directly. The earlier revision missed it. In ordinary processing both withheld judgment on this 16-word provision. [CFPB Official Interpretation of Regulation B, paragraph 9(b)(2), comment 1](https://www.consumerfinance.gov/rules-policy/regulations/1002/2026-07-21/interp-9/)
- The earlier revision recognized the UK statistics regulator’s requirement to communicate uncertainty and limitations, while the proposal returned unresolved. Both withheld judgment in ordinary processing. [Office for Statistics Regulation, Standard 7](https://osr.statisticsauthority.gov.uk/guidance/short-guide-to-code-of-practice-standard-seven-be-open-about-quality/)
- The federal acquisition rule applies a common standard of impartial treatment while allowing different outcomes. The earlier direct result interpreted the qualification as contrary evidence. The proposal withheld judgment. The coding treats impartiality as a common standard, and the predeclared sensitivity analysis excludes this arguable example. [48 CFR 1.102-2(c)(3), 2024 edition](https://www.govinfo.gov/content/pkg/CFR-2024-title48-vol1/xml/CFR-2024-title48-vol1-sec1-102-2.xml)
- Both normal document runs processed the provision that gives the US Labor Secretary power to revisit a compensation award and change it, yet returned unresolved. Both direct runs also missed a separate rule giving the Merit Systems Protection Board conditional authority to reopen its own final appeal. These examples test authority expressed as discretion and limited by who may exercise it. [5 USC 8128(a), 2024 edition](https://www.govinfo.gov/content/pkg/USCODE-2024-title5/html/USCODE-2024-title5-partIII-subpartG-chap81-subchapI-sec8128.htm) [5 CFR 1201.118, 2023 edition](https://www.govinfo.gov/content/pkg/CFR-2023-title5-vol3/xml/CFR-2023-title5-vol3-sec1201-118.xml)
- In a separately labelled invented case, a funding panel was expressly forbidden to consider the effects on the smallest arts groups. The earlier direct result was unresolved. The proposal treated it as supportive evidence. This is a reversal of meaning on that case. The document path withheld judgment for all twelve invented control passages.

On official direct judgments, one correct result was gained and one lost. Both direct runs scored 1/13 on explicit requirements, 0/2 on contrary passages and 6/6 on unresolved passages. On the invented set both scored 0/1 explicit, 0/9 contrary and 2/2 unresolved. The proposal introduced one false indication of support on the invented set. All 32 exact source hashes matched their assessed texts in each revision. All examined witness offsets and quoted-text hashes matched. This establishes traceability for those reported passages even where their interpretation was wrong.

## Study and limitations

The 20 official passages came from 14 dated or version-identified official snapshots covering 11 US and UK instruments or guides. One passage supplied two distinct judgments. The selections cover all twelve predefined components for explanations, restrictions and safeguards, consistent treatment, and reversibility. The complementary invented set targeted difficult denials underrepresented in the official material. The passage, target, expected result, reason, scope and source locator were locked before any LAIF run. Each passage was passed without the target, expected answer, scope or neighboring text. The official excerpts were previously unused by this study. A tracked-baseline check found zero matches for their source URLs or initial twelve tokens. Training exposure, prior unpublished use and independence from all public sources cannot be established.

A Codex evaluator familiar with previously observed problems chose the passages and labels. The current candidate’s implementation and developers’ cases were withheld from this evaluator. The baseline was run after sealing and before the integrated candidate was identified. Developers received only aggregate baseline counts during that interval. Exact cases were first shared after candidate freeze. This design tests transfer to language chosen outside the development examples. Human annotation agreement and independent institutional adjudication remain unmeasured. Some passages contain references to other subsections. The sensitivity analysis excludes the predeclared cross-reference, common-standard and disposition boundary cases. It gives the same conclusion.

The actionable gaps concern recognizing an actor’s discretionary power, keeping conditions attached to the correct actor, preserving the scope of a prohibition, and distinguishing document-level eligibility from the presence of evidence inside a short provision. A document run on a complete instrument with section-level evidence and correct scope is a separate test. Future changes should use new development material and fresh held-out examples. This packet is open after evaluation.

## Replay

The two `result-*.json` files for the original sealed comparison preserve the full revision, program fingerprint, method fingerprint, verified local module origins, channel-specific evidence presence, witness offsets and hashes, three-way decisions and complete confusion counts. The raw private snapshots and generated reports are excluded from publication. The public packet locates exact passages by URL, normalized-source SHA-256, Unicode code-point offsets and passage SHA-256. It includes original synthetic material directly. Two documents with different webpage navigation can yield different normalized-source hashes. Replay refuses a changed normalized source. On 29 November 2026 all 14 normalized sources were retrieved again from their official URLs, with exact raw-byte matches for 13. GOV.UK returned different raw page bytes and identical normalized text.

The example below uses a checkout containing both revisions, Python 3.13.17, Requests 2.34.2 and Beautiful Soup 4.15.0. Execute it from this evidence directory. `$repo` should point at the LAIF checkout. Python's standard library handles the replay after source retrieval.

```powershell
$repo = (git rev-parse --show-toplevel)
$evidence = Join-Path $repo '.local-evidence/operative-source-replay'
py -3 -B -X utf8 retrieve.py --output (Join-Path $evidence 'observed')
py -3 -B -X utf8 replay_external.py --repo $repo --evidence-dir $evidence --snapshots-dir (Join-Path $evidence 'observed') --revision ecc92650d58a8524abcfa4271610351b5e65261d
py -3 -B -X utf8 replay_external.py --repo $repo --evidence-dir $evidence --snapshots-dir (Join-Path $evidence 'observed') --revision 6b9e30266c023eebe10df5fb5453153abb00f727
```

Each revision runs in one fresh Python worker against a complete archive of the exact Git commit. A single worker invokes the same public CLI entry point separately for every passage. Temporary checkouts and document outputs are removed under the ignored evidence directory. The primary path calls the ordinary document processor using the built-in extractor and external-framework mode. The supplementary call to the eligible-text judge isolates classification. Outcomes withheld at the document gate are reported as gated. Source-text offsets confirm a witness against the supplied passage, even when a document-level eligibility check ultimately withholds the finding. Seed packets, the retrieval receipt and the study protocol are bound by the combined SHA-256 in `seal.json`.

## Follow-up on the disclosed examples

After developers had access to packet A, revision `ea588789ab5df1ecd7cb3aa41555e71be3aeaef8` was replayed with the identical inputs and program. This is a development check on known cases. The sealed comparison above retains its original outcomes.

| Known examples | Ordinary document processing | Text judged eligible |
|---|---:|---:|
| Official passages | 17/21 | 19/21 |
| Invented stress controls | 11/12 | 11/12 |

Ordinary processing recognized 10 of 13 explicit requirements, one of two exclusions and all six unresolved cases in official passages. It withheld judgment on two genuine requirements covering the explanation of statistical uncertainty and safeguarding users during service retirement. Both were recognized when judged as eligible text. Both paths missed the requirement to deliver reasons to an affected requester and the qualified exemption from stating reasons where doing so would disclose exempt information.

Both paths recognized all nine express denials and both unresolved cases in the invented material. They missed the one positive example of equal access to enforce a safeguard. Across both sets and both paths there were zero false indications of support or of contrary evidence. All 32 assessed input hashes and all examined witness spans matched. The replay establishes corrected behavior on disclosed cases. Generalization to material unseen during development requires a separate test. [Full development replay](result-ea588789ab5df1ecd7cb3aa41555e71be3aeaef8.json)
