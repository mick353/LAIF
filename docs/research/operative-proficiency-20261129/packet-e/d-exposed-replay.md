# Disclosed passage replay following the original D study

On the 18 passages in the original D study, the revised reader found two previously missed decisive judgments. It also lost two correct abstentions to unavailable responses. Overall agreement remained **12/18**. The original D results had already informed the revised method. This replay measures retention and error correction on known material and is reported separately from the fresh E comparison. [Original prospective D study](https://github.com/mick353/LAIF/tree/main/docs/research/operative-proficiency-20261129/packet-d) · [Revised replay data](d-exposed-scored.json) · [Case-by-case interpretation](d-exposed-context.json)

| Same 18 passages | Original D test | Revised replay |
|---|---:|---:|
| Accepted readings | 18/18 | 16/18 |
| Correct directions including unresolved | 12/18 | 12/18 |
| Correct directions on the 12 decisive cases | 6/12 | 8/12 |
| Decisive cases with correct label and full prespecified signed anchors | 6/12 | 8/12 |
| Explicit / contrary / mixed / unresolved matched | 3/6 · 2/5 · 1/1 · 6/6 | 4/6 · 3/5 · 1/1 · 4/6 |
| Issued witnesses that match original bytes and offsets | 8/8 | 11/11 |
| Issued witnesses substantively supporting their direction in context | 7/8 | 10/11 |

The revised reader recognised that a US veterans' benefits reviewer can depart from an earlier decision and that the UK court service's complaints body cannot change the decision in a case. The reader rejected responses about a Board Appeal request and a potential judicial review for missing signed evidence. On the mixed Ofqual case the new rationale correctly identified the awarding organisation as the actor who can correct a grade. It still included a separate quotation about merely requesting a further review as an affirmative revision witness. [Veterans Affairs higher-level review](https://www.va.gov/decision-reviews/higher-level-review/) · [HM Courts & Tribunals Service complaints](https://www.gov.uk/government/organisations/hm-courts-and-tribunals-service/about/complaints-procedure) · [Ofqual guide](https://www.gov.uk/government/publications/ofqual-student-guide-to-exams-and-assessments-in-2026/what-to-do-if-you-think-there-is-a-mistake-in-your-results)

One accepted response survived an interrupted local session. Execution resumed at the next passage, using the same locked program, model identity and decoding settings. The final receipt contains one result or explicit error for each of the 18 original identifiers. The D score verifier reconstructed every reported quotation and count from the sealed D inputs and this redacted replay. The original D instructions describe how to materialise the requisite inputs alongside its verifier. Run `verify_release.py` from that packet with the path to this `d-exposed-scored.json` file.
