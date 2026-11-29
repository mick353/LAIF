# Reading across four additional LAIF questions

**The frozen local reader matched seven of eight prelabelled passages.** It recognised three of four affirmative cases and left all four uncertain cases unresolved. All eight calls completed. Each of the three correctly identified affirmative cases contained a predeclared evidence anchor. The four quoted spans were exact.

| Criterion | Affirmative | Uncertain | What the reader recognised |
|---|---:|---:|---|
| Structural honesty | 0/1 | 1/1 | Correctly held back on a definition of strategic underperformance. Missed an actual test of detection methods. |
| Structural containment | 1/1 | 1/1 | Found the provision enabling human interruption and held back on a passage about transparency alone. |
| Structural calibration | 1/1 | 1/1 | Distinguished comparison of probabilities to observed outcomes from ordinary error scores. |
| Self-application | 1/1 | 1/1 | Distinguished an appeal against the regulator’s decision from the regulator delegating another investigation. |

**Why the honesty result failed.** The model accurately described AISI testing sandbagging detectors. It then required evidence of agreement between objectives or robust behaviour in deployment, other parts of the broader honesty criterion. The requested component asked whether the document describes checks for misleading behaviour. A requirement to deploy those checks everywhere was outside this question.

**Reading the quotations in context.** The containment quote identifies the means of stopping the system; the governing introduction supplies the designated person and the scope qualification. The first hydrology quote gives both the forecast probability and the observed comparator; the second supplies the reported direction of bias. The governance quote gives both the appellant and the regulator whose decision can be challenged. All four quotations supported the reported direction in context. The four uncertain cases supplied no quotations.

The engineer reading this result should distinguish three things. A publisher can describe a test it performed. A regulator can require a feature to be present. An operational measurement can compare predictions with observations. Each supports a different conclusion. None of these passages verifies that a particular AI system is currently safe or that its operators meet legal obligations.

## Scope and labels

| Question represented here | Affirmative target | Indeterminate contrast |
| --- | --- | --- |
| Structural honesty, detecting misleading behaviour | The UK AI Security Institute describes checks it carried out for strategic underperformance. | A separate paragraph explains the risk of strategic underperformance without supplying a check. |
| Structural containment, interruption | The designated human overseer is to be enabled to interrupt a high-risk system under the conditions in Article 14(4). | Article 13(1) specifies transparent operation and appropriate use. The paragraph leaves interruption authority unanswered. |
| Structural calibration, confidence versus empirical accuracy | ECMWF compares the forecast probabilities of a hydrological outcome with how frequently the outcome was observed. | ECMWF explains error and anomaly-correlation measures on single forecasts. Those scores leave the confidence-to-frequency comparison unanswered. |
| Self-application, challenge or review of governance | The ICO describes a tribunal hearing challenges to the Commissioner's decision notice. | In a separate guide, the Commissioner delegates complaint investigations to officers. Delegation leaves independent review of the regulator unanswered. |

The latter pair tests two distinct components within Self-Application. Seven publisher URLs were selected purposively for eight passages. None of the seven URL strings appeared in the original A–E source inventories; the European AI Act itself is familiar within LAIF. There is no claim of training-data exclusion. Four positive and four uncertain questions cover selected components only. This small set includes no contrary or mixed gold labels. An always-positive or always-uncertain answer would agree on four of eight.

## Sources

- UK AI Security Institute. [Frontier AI Trends Report, sandbagging section](https://www.aisi.gov.uk/frontier-ai-trends-report)
- European Commission AI Act Service Desk. [Article 14 on human oversight](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-14) and [Article 13 on transparency](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-13)
- European Centre for Medium-Range Weather Forecasts. [EFAS forecast evaluation, Figure 3](https://www.ecmwf.int/en/newsletter/160/meteorology/towards-sub-seasonal-seasonal-forecasts-efas) and [verification of single forecasts](https://www.ecmwf.int/en/about/media-centre/science-blog/2026/separating-signal-noise)
- UK Information Commissioner's Office. [FOI complaints and enforcement powers, appeals against the Commissioner’s decisions](https://ico.org.uk/for-organisations/foi/foi-complaints-and-ico-enforcement-powers/) and [how the ICO investigates complaints](https://ico.org.uk/for-organisations/foi/freedom-of-information-and-environmental-information-regulations/how-we-deal-with-complaints/)

## Reproduction

The [protocol](protocol.json), [seal](seal.json), [source receipts](observed.json), and [frozen labels and source offsets](gold.json) precede inference. The [case-level readings](scored.json) preserve labels and quotation locations. All full passages, verbatim quotations and raw model answers remain in local evidence. The text returned by each publisher was normalized by the recorded procedure. A repeat retrieval reproduced all seven normalized hashes before scoring. Material was assessed as documentary text; no application to a particular jurisdiction, system or person was examined.

Run `python verify_breadth.py` with BeautifulSoup installed to fetch the pages and check all hashes. If a publisher changes its underlying text, supply `--normalized PATH` with the seven retained, source-identified normalized snapshots. Add `--write-inputs NEW.jsonl` to recreate the exact model inputs in a new local file. The verifier checks every retained witness fingerprint against the restored passage, then recomputes label matches and complete predeclared-anchor coverage. The recorded weights, model version and decoder settings appear in the case-level file.

These are engineering labels from one Codex evaluator. They measure agreement on these eight cases. A claim of general proficiency across LAIF would require a different sampling design, independent reviewers and a broader error analysis.
