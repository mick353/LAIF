# Recognizing safeguards in real service procedures

**The third candidate matched 6 of 22 judgments on previously unseen service procedures.** The deployed baseline matched one. Most of the gain came from processing passages that the earlier document gate had withheld. When presented directly with all 19 passages, the core judge gained one correct judgment, from 5/22 to 6/22. It recognized one of twelve explicit controls and none of five express exclusions. All five genuinely unresolved cases were classified correctly.

| Frozen target category | Deployed document processor | Candidate document processor | Deployed eligible-text judge | Candidate eligible-text judge |
|---|---:|---:|---:|---:|
| Explicit controls or powers | 0/12 | 1/12 | 0/12 | 1/12 |
| Expressly contrary evidence | 0/5 | 0/5 | 0/5 | 0/5 |
| Unresolved from the passage | 1/5 | 5/5 | 5/5 | 5/5 |
| All judgments | 1/22 | 6/22 | 5/22 | 6/22 |
| Judgments withheld at the document gate | 19 | 2 | 0 | 0 |

The ordinary path gained five exact matches and lost none. Four gains were appropriate unresolved answers on cases previously gated. The fifth was a correctly recognized court power. The direct judge returned unresolved on all 22 judgments at baseline and on 21 in the candidate. The candidate’s ordinary path returned unresolved on 19, withheld two and found support on one. Neither revision falsely asserted support or an exclusion on a target in this sample. The candidate made just one substantive positive or negative assertion. An all-explicit guess would have matched 12/22 in this purposely selected sample. After excluding four predeclared scope-sensitive cases, document agreement was 0/18 at baseline and 5/18 in the candidate. Eligible-text agreement was 4/18 and 5/18, respectively.

## What a user would see

- The candidate correctly recognized a court’s power to overturn the binding outcome of a school admissions appeal. The single source witness contained the decision, court, judicial review route and power to overturn. [Department for Education, after the appeal hearing](https://www.gov.uk/government/publications/admission-appeals-for-school-places/advice-for-parents-and-guardians-on-school-admission-appeals)
- A US postal customer whose insurance claim is denied is promised the reasons in the decision letter. The Australian benefit agency explains how its independent officer can change a wrong decision. The candidate returned unresolved on both under ordinary processing and direct judgment. [USPS, denied claims](https://www.usps.com/help/claims.htm) [Services Australia, formal review](https://www.servicesaustralia.gov.au/explanations-and-formal-reviews-centrelink-decision?context=64107)
- A driving-test court can award a retest or refund after a successful procedural challenge but cannot alter the original result. The candidate returned unresolved on both powers. A parent’s right to receive the panel’s written explanation by email also went unrecognized, despite a clear distinction between email delivery and the refusal to give the result by telephone. [DVSA test appeals](https://www.gov.uk/guidance/appeal-your-driving-test) [West Northamptonshire Council, appeal outcomes](https://www.westnorthants.gov.uk/school-admissions-and-appeals/school-appeals-process/when-you-will-hear-outcome-your-school-appeal)
- Two express exclusions were still gated in the ordinary workflow. One limits the Ombudsman’s jurisdiction when a legal route is available. The other denies a council appeal panel authority to order a change to a child’s waiting-list place. The eligible-text judge returned unresolved for each. [HM Passport Office, section 7.2](https://www.gov.uk/government/publications/complaints-handling-overview/complaints-handling-overview-accessible) [Council panel powers](https://www.westnorthants.gov.uk/school-admissions-and-appeals/school-appeals-process/when-you-will-hear-outcome-your-school-appeal)

All 19 assessed input hashes matched per revision, with no adapter errors. No baseline witness was emitted for a scored component. The candidate emitted one such witness, the same span in the ordinary and direct channels. Its exact character offsets and quoted-text hash matched, and inspection confirmed the span included the responsible actor and the power. This verifies the one emitted finding. The eleven missed positive judgments and five missed exclusions supplied no anchored interpretation at their target components.

These results support the narrower conclusion that more short passages now enter analysis. Performance on these previously unseen practical service instructions gives insufficient evidence that LAIF can reliably identify ordinary safeguards, powers of review or restrictions on redress. A system that relies on these findings would still need source review for missed protections and exclusions.

## How to read these results

An evaluator selected 19 intact passages from nine real service procedures in Australia, the UK and the US. The documents covered benefits, postal claims, school admissions, passport services, driving tests, weather warnings and access to a national park. The study graded 22 judgments. Three passages each addressed two different questions. This intentionally focused on everyday instructions and real qualifications people encounter when using a service. The target mix was 12 explicit safeguards or powers, five exclusions and five questions the passage left unresolved. The benchmark set three targets about explanations, access and uncertainty, plus five about governance powers and remedies. The additional LAIF components were outside its scope.

The annotated scope matters. A court may be able to reimburse a driver while being barred from changing a driving score. A service may tell a claimant when a hearing occurs without committing to explain the outcome in that notice. A rule about a pending application need not confer power to reverse a final decision. The program saw each complete selected passage without the evaluator’s question, answer, rationale, title or citation. The primary test used the normal document command with the builtin extractor in external-framework mode. The secondary test sent identical text directly to the judge marked eligible, to distinguish shortcomings in the initial document gate from shortcomings in classification. This is not an evaluation of searching long documents or real operational compliance.

A Codex evaluator who knew findings from earlier packet A selected and annotated the passages. The evaluator had no access to packet B, the third-candidate implementation or its development examples when building C. All annotations were sealed before any execution, and neither examples nor baseline scores were shared with developers before candidate freeze. The official sources were new to packet A. Exact URLs and the first twelve tokens of each passage produced no match in the tracked deployed baseline. These checks do not rule out pretraining exposure, shared subject matter or other unpublished use. The UK national and local school admissions guides describe related mechanisms, and two passport documents share an issuer. Two additional source pages were excluded when direct retrieval returned HTTP 403. The material is real, nonrandom, in English and predominantly public sector. Single-evaluator judgments have no measured human agreement.

## Evidence and replay

The publication package contains primary URLs, precise locators, original-page and normalized-text hashes, half-open Unicode offsets, exact passage hashes, label rationales and scored witness offsets. It excludes copies of official prose and complete agency webpages. Every successfully retrieved original was archived locally. The nine normalized inputs were recovered again from their primary URLs with matching hashes. The raw page bytes also matched for eight of nine pages. The local council page changed markup while its normalized text remained identical. The replay requires matching normalized source and exact passage hashes. A future change to a source page can require the archived original to reproduce this particular frozen run.

Use a Git checkout containing both tested commits, Python 3.13.17, Requests 2.34.2 and Beautiful Soup 4.15.0. Run these commands from the packet directory. Each evaluated revision starts a fresh worker in an archive of that exact Git tree. Output packages and temporary checkouts are created only in the checkout’s ignored local evidence area.

```powershell
$repo = (git rev-parse --show-toplevel)
$evidence = Join-Path $repo '.local-evidence/operative-policy-replay'
$snapshots = Join-Path $evidence 'observed'
py -3 -B -X utf8 retrieve.py --output $snapshots
py -3 -B -X utf8 replay_external.py --repo $repo --evidence-dir $evidence --snapshots-dir $snapshots --revision ecc92650d58a8524abcfa4271610351b5e65261d
py -3 -B -X utf8 replay_external.py --repo $repo --evidence-dir $evidence --snapshots-dir $snapshots --revision 4031221891a6677c1d06ab61e634ca9081f32fa5
```
