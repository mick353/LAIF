# A second reader on practical service decisions

**The local second reader matched 12 of 18 previously unseen judgments.** It recognized six of twelve cases where a passage supported a protection, expressly ruled one out or assigned different powers to different actors. It correctly withheld judgment on all six passages that left the answer open. The standard rules recognized none of the twelve decisive cases. One exact quotation in a correctly labelled answer still gave the wrong impression about who had authority to act.

| Method on the same 18 passages | Explicit | Contrary | Mixed | Unresolved | Overall | Withheld by document gate |
|---|---:|---:|---:|---:|---:|---:|
| Main `a113ed16`, ordinary document | 0/6 | 0/5 | 0/1 | 4/6 | 4/18 | 11 |
| Main, passages marked eligible | 0/6 | 0/5 | 0/1 | 6/6 | 6/18 | 0 |
| Corrective rules `cf44f039`, ordinary document | 0/6 | 0/5 | 0/1 | 6/6 | 6/18 | 1 |
| Corrective rules, passages marked eligible | 0/6 | 0/5 | 0/1 | 6/6 | 6/18 | 0 |
| Local second reader `11c3ebb3`, selected passages | 3/6 | 2/5 | 1/1 | 6/6 | 12/18 | 0 |

All 18 local calls returned a valid reading. The local reader missed three affirmative controls and three express exclusions. None of its six firm labels asserted a wrong polarity on the frozen judgments. A constant guess of either of the two most frequent labels would match 6/18. This study tested a user-selected passage and one named component. It did not run the local reader automatically across an entire document.

### What it understood and missed

- It distinguished the land registration complaints reviewer’s inability to overturn a registration decision from a service user’s ability merely to request judicial scrutiny. One correct abstention relied on an unduly narrow rationale that internal revision was the only relevant kind of review. [HM Land Registry complaints procedure](https://www.gov.uk/government/organisations/land-registry/about/complaints-procedure)
- It recognized that unsuccessful scholarship applicants receive no individualized account, that an applicant receives written reasons when a copyright registration refusal stands, and that a mediated employment agreement may be enforced in court. [Scholarship Commission feedback policy](https://cscuk.fcdo.gov.uk/apply/feedback/) [Copyright Office reconsideration procedure](https://copyright.gov/title37/202/37cfr202-5.html) [EEOC mediation guidance](https://www.eeoc.gov/questions-and-answers-about-mediation)
- It missed a senior US benefits reviewer’s ability to decide in a claimant’s favor after disagreeing with a previous decision. It also withheld judgment when a UK court service explicitly said it could not change a judicial outcome. In each case the reader demanded additional formal wording. [US Veterans Affairs review outcomes](https://www.va.gov/decision-reviews/higher-level-review/) [HM Courts & Tribunals Service complaints](https://www.gov.uk/government/organisations/hm-courts-and-tribunals-service/about/complaints-procedure)

### What its quotations establish

All 18 original, extracted and model-passage hashes matched. All eight returned witness spans matched their exact character offsets and quote hashes. Each of the six correctly identified decisive cases covered its prespecified evidence anchors, including both directions on the mixed case. A qualitative reading of every witness found **seven of eight** supported their assigned direction in context. Five of the six decisive records had uniformly sound witnesses and reasoning.

The mixed case explains the difference. The model correctly quoted the rule denying Ofqual power to change a grade and the rule assigning correction to the awarding organisation. It then added a third quotation about Ofqual asking that organisation to look again, and cited that request as the positive power in its reasoning. That third passage is authentic, but requesting reconsideration does not confer authority to change the grade. [Ofqual’s guide to reviewing results](https://www.gov.uk/government/publications/ofqual-student-guide-to-exams-and-assessments-in-2026/what-to-do-if-you-think-there-is-a-mistake-in-your-results)

The earlier main rules produced no witness on the target components. The corrective rules produced one exact qualified mention per channel, the same span in each. Neither rule version emitted an affirmative or contrary finding, so decisive-witness correctness has no denominator for either.

### Scope and reproducibility

Packet D was labeled and hash-sealed before any D predictions. It contains 18 intact passages from eight official agency sources in the UK and US, comprising seven service-policy/operating documents and one procedural regulation. The eight source URLs are distinct from every source URL in prior packets A, B and C. One Codex evaluator selected and labelled the passages with knowledge of earlier error categories. This is a nonrandom English-language sample, with no independent human agreement measurement. The model received only the original passage and a generic canonical component definition. No case-specific question, source title or gold scope was disclosed to it. The packet contains one mixed case, with no basis for estimating mixed-case accuracy generally.

The local run used `qwen3.8:27b-q8_0` at the locked weights identified by digest `8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039`, Ollama 0.40.16, seed 42, temperature zero, context 8192, 55 GPU layers and maximum 450 predicted tokens. File and system-prompt fingerprints are in the scored results. All model calls were made by the implementation owner; scoring and contextual inspection were performed separately by the evaluator. The result measures one execution of the locked configuration.

The public evidence retains primary URLs and exact locators, submission and projection hashes, gold-anchor locations, case-level output polarities, quote offsets, and prespecified and qualitative scoring. The source pages, full model inputs, verbatim model quotations and raw outputs are held in ignored local evidence. On a repeated acquisition, all eight official pages produced identical normalized text; four also had identical raw page bytes. The other four changed markup. The local archive preserves both the original responses and their normalized text. If a publisher changes the underlying content, the stored original is required to reproduce this historical packet. The local reader exposes a provisional finding requiring review. No correctness or compliance guarantee follows for an untested document.
## Recheck the released counts

Copy this directory to an ignored working directory under the LAIF checkout, for example `.local-evidence/second-reader-replay`, and run the following from that copy. Source retrieval used Requests 2.34.2 and Beautiful Soup 4.15.0 on Python 3.13.17. The final step independently recomputes every label and anchor count from the observed directions, source offsets and quote hashes in the public record. It does not call the model.

```powershell
py -3 -B -X utf8 retrieve.py --output observed
py -3 -B -X utf8 materialize_inputs.py --snapshots observed --output inputs.jsonl
py -3 -B -X utf8 verify_release.py d-scored.json
```

For an engine replay, use `replay_rules.py --repo <checkout> --revision <full-rule-revision>` from the same ignored working copy. Re-running the local model also requires the identically pinned weights and settings in `locked-method.json`. The original file-level prediction hash in `d-scored.json` identifies the private raw run. The scope and qualitative reading of the eight original public-source witnesses are recorded separately in `d-context-audit.json`.
