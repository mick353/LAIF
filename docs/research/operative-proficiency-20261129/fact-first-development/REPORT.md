# Reading what a source actually says about one component

Can the optional PC reader distinguish an office telling someone its decision from explaining its grounds? Can it tell who may change a completed decision, who may only ask, and whether a document describes a concrete check for misleading behaviour?

The proposed PC profile first classifies numbered statements from the selected passage. It may select wording which supplies the requested component, wording which expressly excludes it, or related wording that leaves the question open. LAIF derives the four-way result from the first two kinds and copies the selected text directly from the source. The model supplies the interpretation. Quotation, line, Unicode offsets, selection fingerprint and current source are checked again when a saved reading opens. The two earlier reading profiles remain available, with `standard` the default.

## Disclosed development results

The 29 November 2026 experiment used 102 model calls across three rounds. The four packets had already been published, their labels were visible during design, and some failure cases motivated the experiment. Each row describes a different set of questions. All comparisons within a row use the same passage, component and preassigned judgment. The archived comparison uses the original standard request on C, D and E, and the previously evaluated coverage-probe request on F. The result file gives the profile used for each archived run. [C](../second-reader-c/REPORT.md) · [D](../packet-d/REPORT.md) · [E](../packet-e/REPORT.md) · [F](../coverage-probe/REPORT.md)

| Packet | Archived right | Selected right | Wrong directions, archived → selected | Missed directions, archived → selected | Decisive and anchored, archived → selected |
|---|---:|---:|---:|---:|---:|
| C | 9/22 | 13/22 | 3 → 6 | 11 → 6 | 5 → 10 |
| D | 12/18 | 12/18 | 0 → 1 | 6 → 6 | 6 → 6 |
| E | 8/11 | 11/11 | 3 → 0 | 1 → 0 | 5 → 7 |
| F | 7/8 | 8/8 | 0 → 0 | 1 → 0 | 3 → 4 |

“Wrong directions” counts every affirmative or contrary direction a model assigned that the reference omitted. A mixed answer can introduce a wrong direction even when it also finds a correct one. A missed direction includes an incorrect abstention and the missing half of a genuinely mixed source. “Decisive and anchored” requires the right full label and at least one complete, previously designated alternative set of source spans for **each** expected direction. Each alternative has a source-relative offset and a verified SHA-256. A correct unresolved answer has no decisive anchor to find. [Per-case outcomes, selection rule fingerprint, input and prediction fingerprints](results.json)

## What the iterations changed

1. The first experiment asked the model for supporting and opposing sentence numbers. On 16 intentionally selected questions, it got eight of eleven E judgments right, recovered the AISI test and missed the positive half of the mixed Ofqual case. In the E cases it still assigned review authority to an applicant making a request, called withdrawal of a pending application a prohibition on changing a completed decision, and read a contextual example as a denial.
2. The second asked the model to name ordinary documentary facts before assigning any direction. The offered descriptions included receiving notification, asking another body to reconsider, changing a pending application and testing a different property. It matched all eleven E labels and all eight F labels with all prespecified directions anchored. It still misread other sources. On D it treated the use of an applicant's submission as a promise to supply the decision's grounds. It also credited a request as revision authority in a case where a different party could correct the actual grade.
3. The third changed only the questions about explaining a decision and revising an earlier one. Before starting it, we specified that we would rerun all 27 previously seen questions about those two components. Each change needed more correct labels, or equal agreement with fewer unsupported directions. It also had to avoid additional unsupported directions, a drop in correct E judgments, or a drop in correct judgments with all required anchors. All remaining component requests retained their second-round wording. We retained the new explanation question. It corrected the submission error and matched all seven disclosed questions, up from six. We discarded the new revision question. Even though its Ofqual explanation correctly distinguished the request, exact agreement fell from 17/20 to 15/20. The selected program reproduced the request fingerprint and the source-grounded result for all 59 chosen predictions.

## What individual results establish

- **A decision letter and a right to reasons.** The selected method recognized an agency's undertaking to explain its decision, an invitation to call for reasons, and an explicit exclusion from individual feedback despite outcome notification. In a different document it correctly treated applicants' written submissions as material used to decide, leaving communication of the grounds unresolved. [Cases E07–E09](../packet-e/REPORT.md) · [Case D12](../packet-d/REPORT.md)
- **A real test described in a report.** It found the UK AI Security Institute’s description of checking for strategic underperformance. It left the adjacent definition of that risk unresolved. The text supports a documented test and does not establish its success in deployment. [Coverage probe](../coverage-probe/REPORT.md)
- **False certainty persists.** On D09, the selected profile still missed the express limit on Ofqual’s power and counted the regulator's ability to ask for a further review as a second affirmative witness. On D15 it assigned contrary force to application-format wording despite the reference's affirmative accommodation. D12 improved, while total agreement on D matched the archived reader; the one unsupported direction on D was new. C showed four more correct labels alongside three more unsupported directions. A correct classification and a matched anchor can coexist with a misleading extra quotation. [Case-level outcomes](results.json) · [Scope and original examples on D](../packet-d/REPORT.md)

The inputs are short, purposively selected excerpts. The same source can contribute several questions. The recorded model used local Ollama, one installed model digest, seed 42, temperature 0, an 8,192-token context, a 450-token output limit and GPU offload of 55 layers. Predictions describe this run on this computer. Source-wide scope, extraction coverage, different models and independent agreement require separate evidence. A publisher's account that it ran a test establishes what it reports having done. A quoted legal duty describes the rule in context, and an account of measured performance describes that particular measurement.

## Scope offered to operators

The 59 questions cover 56 distinct passage hashes and 13 of LAIF's 24 components. Among the four components with tailored facts, the archived and selected methods respectively matched 6/7 and 7/7 on explanations, 8/9 and 9/9 on access to reasons, 11/20 and 17/20 on revision powers, and 1/2 and 2/2 on checks for misleading behaviour. These are reused examples. The small counts, including only two misleading-behaviour questions, matter when interpreting the changes.

Generic fact descriptions lost both previously correct judgments on justified exceptions, leaving 0/5. They lost the one previously correct judgment among two A.1.1 questions as well. Before opening prospective labels, we limited new fact-first generation to the four tailored components. Both PC commands direct operators to the standard profile for other questions. All 59 research outcomes remain in the public results. The offline viewer still understands earlier fact-first receipts for any component.

## Reopening earlier readings

With the proposed viewer, 84 previously accepted C–F reading records reopened from their original bytes and verified their historical requests and evidence. Four originally unavailable readings had no accepted receipt to reopen. Six stored full-document scans of the ACT procedure also reopened with four windows each. An automated integration test additionally opens a fact-first reading offline, reuses its verified window after recovery without another generation, and detects an edited selection.


The public verifier recalculates every aggregate and the component selection from the published case rows, then checks every case identifier, target, expected label and passage hash against its earlier published packet. Run `python docs/research/operative-proficiency-20261129/fact-first-development/verify_results.py` from the repository root. Raw model receipts, source copies and verbatim replies stay in local evidence. The release candidate's request and grounding checks used those raw files separately.
