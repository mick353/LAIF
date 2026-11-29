# Corroboration on previously disclosed service-policy cases

The unchanged local second reader matched **9 of 22** judgments on packet C, a previously exposed sample of 19 practical passages. It detected six of twelve affirmative controls and none of five exclusions. It correctly withheld judgment on three of five unresolved targets. All 22 calls returned a reading. This is a supplementary replay on known cases, separate from the frozen packet D study.

| Label in the original packet C | Explicit response | Contrary response | Unresolved response | Exact |
|---|---:|---:|---:|---:|
| Explicit control | 6 | 0 | 6 | 6/12 |
| Express exclusion | 1 | 0 | 4 | 0/5 |
| Unresolved | 2 | 0 | 3 | 3/5 |

A constant explicit answer would score 12/22 on this selected set. C includes no mixed gold case. The reader produced three false indications of support and no false denials under the original scoped labels. In two false-support cases it quoted a true fact bearing on a different aspect of the procedure. The model saw the generic LAIF component and intact passage, while the narrower original question stayed with the evaluator. Those cases expose the effects of scope as well as classification.

- The driving-test page gives a general appeal route and then excludes a specific ground if a test was stopped for dangerous driving. LAIF quoted the general rule and acknowledged the exception in its reasoning. It assigned a supportive label where the scored target concerned the exclusion. In a different passage it missed both the court’s power to offer a retest or refund and its inability to change the test result itself. [DVSA, Appeal your driving test](https://www.gov.uk/guidance/appeal-your-driving-test)
- The Yosemite policy allows a seasonal closure to run longer to protect late-fledging birds. LAIF correctly described that exception to the usual date. It supplies no evidence of the separately scored exception for an individual climber. In the passport example, the right to cancel a pending application was reported as affirmative evidence about revising a completed decision. [Yosemite Raptor Protection Program](https://www.nps.gov/yose/planyourvisit/climbingclosureprocess.htm) [Passport application terms](https://www.passport.service.gov.uk/help/terms-and-conditions)
- The reader correctly explained that a Centrelink review officer can change a wrong decision. Its quotation contained only the action. The officer was named in the enclosing list and in the model’s rationale, but omitted from the quoted span. The strict test had required the action and actor to be covered by the witnesses. [Services Australia, formal review](https://www.servicesaustralia.gov.au/explanations-and-formal-reviews-centrelink-decision?context=64107)

### Evidence quality

Six of the 17 decisive targets received the correct label. Five of those six also met the atomic anchor rule. Counting correct abstentions gives **8/22** exact answers with complete strict evidence. Every one of the 14 output spans was authentic at its supplied offsets, but only seven were decisive for the target in source context. Two supplied related details without sufficient evidence on their own. Two added off-target details to an otherwise correct answer. Three addressed the wrong originally scored target. The evaluator reviewed all cases and all 14 spans. [Case-by-case contextual review](c-context-audit.json)

The source, extracted text and model-passage hashes matched for every case. Code, model weights, system prompt and decoding settings matched the packet D run. Original packet C supplied the labels and scope. The evaluator additionally locked strict anchor sets before seeing second-reader outputs for C. C had previously informed engineering work and is reported on its own. No extra private model prompt, retry, corrected answer or per-case scope hint was used.

### Recompute from public evidence

Rebuild the original packet C normalized source files using its retrieval utility in an ignored working copy. Supply that copy, which should include `packet.json`, `seal.json` and `observed/`, to `materialize_c_inputs.py`. Then run the shared verification utility from packet D. The public results use content hashes and offsets in place of verbatim quotations.

```powershell
py -3 -B -X utf8 materialize_c_inputs.py --source $packetC --output c-inputs.jsonl
py -3 -B -X utf8 $packetD/verify_release.py c-scored.json --c-anchors c-anchors.json --c-inputs c-inputs.jsonl
```

The frozen model input hash is `85f29482081018c86656be23c62535a887c91e277b42251396537bd865453eff`. The additional C anchor file hash is `d62dada92adc8729fc2bcfa7d68b3464c6809504bb25401927d5df7dd9943aca`. No raw agency page, complete passage or verbatim model quotation is included in this release.
