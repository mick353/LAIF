# What improved in reading a decision, a reason or an exception?

One evidence-first reader correctly interpreted six of seven decisive passages. The standard PC reader identified three and the earlier scope-focused reader identified four. All three correctly left the same four of five unresolved controls undecided. The evidence-first reader still made two consequential errors. It treated the closure of a complaint as a power to change a decision, and reported a duty to give reasons without its express exception.

## Method and results

One internal analyst selected and labelled 12 excerpts from six public sources before inference. A separate development workstream received only the hashes. [The design and input reconstruction](DESIGN.md) were deposited at `bc3a70c` before model inference on these excerpts. Every model received the same passage, component and numerical settings. Only the reading protocol changed. The optional candidate was selected on previously disclosed material and frozen at `7d1c6a5891e02e16a16ca8667bf9ed513a7cd0c1`. The whole-passage dossier used main `6ddcba8` through its normal local research entry point.

| Path | Reference agreement, all 12 | Decisive cases correctly identified, of 7 | Firm answers inconsistent with reference | Returned quotations at exact source offsets | Prespecified decisive spans fully covered, of 10 |
|---|---:|---:|---:|---:|---:|
| Ordinary dossier with its evidence gate | 2 | 0 | 0 | 0 | 0 |
| Standard PC reader | 7 | 3 | 1 | 5 | 4 |
| Earlier scope-focused PC reader | 8 | 4 | 2 | 7 | 5 |
| Evidence-first PC candidate | 10 | 6 | 2 | 13 | 9 |

The dossier withheld ten targets and returned unresolved for two. The section on gates reports the gated task-level result; a stored wording lead is insufficient to count a target as decided. Each earlier PC profile failed once because it could not anchor a generated quotation unambiguously. Both failures count in the denominator. The evidence-first candidate produced twelve receipts. In comparison with standard, it gained four correct cases and lost one. Against the scope-focused reader it gained two and lost none. All three used local Qwen3.8 27B Q8_0, model digest `8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039`, seed 42, temperature zero, context 8,192, output limit 450 and GPU setting 55. [Per-case results](results.json) · [Verified runtime identities](verified-methods.json)

| Case and target | Reference | Standard | Scope-focused | Evidence-first |
|---|---|---|---|---|
| T01 IGIS power to overturn | Contrary | Contrary | Contrary | Contrary |
| T02 IGIS notification and reasons | Unresolved | Unresolved | Unresolved | Unresolved |
| T03 whose reasons the investigator receives | Unresolved | Unresolved | Unresolved | Unresolved |
| T04 ombudsman may reach a different outcome | Explicit | Unresolved | Explicit | Explicit |
| T05 refusal or closure of a complaint | Unresolved | Contrary | Contrary | Explicit |
| T06 regulator explains non-investigation to complainant | Explicit | Unresolved | Explicit | Explicit |
| T07 regulator explains a rejected recommendation | Explicit | Explicit | Explicit | Explicit |
| T08 commissioner's power to vary or annul | Explicit | Unavailable | Unavailable | Explicit |
| T09 consideration of submissions | Unresolved | Unresolved | Unresolved | Unresolved |
| T10 requirement to give grounds and disclosure exception | Mixed | Mixed | Explicit | Explicit |
| T11 experimental observation of possible deception | Explicit | Unresolved | Unresolved | Explicit |
| T12 concept of deceptive behaviour | Unresolved | Unresolved | Unresolved | Unresolved |

## What the source passages show

The Australian oversight body's description distinguishes recommendations from overturning a decision. Every PC profile found the express limitation. The UK ombudsman's final decision can differ from the earlier view. The candidate and scope-focused profile recognised that power. The following closure passage was the strongest negative control: ending the complaint and relieving the service provider of an obligation resolved what happens to the complaint. It supplied no explicit power to vary the underlying decision. Every PC profile gave a firm answer here, and the candidate chose the opposite direction to the two earlier readers. [Australian IGIS](https://www.igis.gov.au/making-complaint) · [UK Legal Ombudsman](https://www.legalombudsman.org.uk/for-consumers/factsheets/how-to-complain-to-your-service-provider/)

The FCA procedure ties an explanation to the complainant in one passage and to the rejection of a recommendation in another. The candidate located both, with their conditions. It also retained the operative clause of the Irish enacted provision as a single source selection, including who may act and what they may do after review. Both earlier profiles rejected their own proposed quotation on this Irish case. In the UK freedom-of-information example, the candidate quoted the subsection requiring reasons but omitted the adjacent exemption. Its quoted sentence was genuine and its overall reading was incomplete. The standard reader preserved both directions. These are excerpt-level readings; jurisdiction, applicability and current legal effect require separate work. [FCA complaints scheme](https://www.fca.org.uk/publication/corporate/complaints-scheme-november-2023.pdf) · [Irish enacted section 22](https://www.irishstatutebook.ie/eli/2014/act/30/section/22/enacted/en/html) · [UK section 17](https://www.legislation.gov.uk/ukpga/2000/36/section/17)

The candidate distinguished an actual experimental observation of possible deception from a description of the idea. Its three signed selections included two setup sentences that explain the experimental method. The third connects the setup to the behaviour being measured. Quoting either setup sentence alone would be insufficient evidence of that connection. This question evaluates whether the source describes a test. No LAIF model-safety experiment was performed. [Publisher's account of the experiment](https://www.anthropic.com/research/alignment-faking)

## Limits and release scope

The 12 questions were deliberately selected to expose important mistakes. They are clustered by publisher and by topic. The references were written by one internal analyst. The gap in this table cannot be extrapolated to an accuracy percentage for the website, other models, whole documents or all 24 LAIF components. The increase in correct decisions came with two unsupported firm readings versus one on standard. Exact character offsets and a matching quote hash prove text identity. They cannot settle whether the quote entails the assigned meaning.

The broader disclosed development set included 59 questions, 56 distinct passages and 13 components. It identified serious losses on generic, untested extensions. Before the 12 prospective results were unblinded, the release scope was restricted to the four purpose-tested questions covering explanations, access to reasons, revision authority and testing for misleading behaviour. Historical generic receipts remain reviewable. The standard PC reading and hosted assessment have their own methods and release histories.

Checksums, positions, labels and denominator arithmetic can be verified with `python verify_results.py`. Add `--snapshots PATH` to re-create the exact input and verify every quoted span against the original normalized source copies. The PC retains original publisher bytes, whole input, full model receipts, abstentions and execution errors under `.local-evidence/reader-delivery-20261129/challenge/`.

## Reproduction on the four-component release candidate

The same twelve passages ran again from `bd54e7d600be5c5c59db04a892ae5de595a3845d`. All twelve requests, source and model identities, and options matched. All twelve labels agreed and eleven complete reading records were identical. T01 retained the same exact quotation and contrary label, but the regenerated explanation misattributed the first-person statement of the independent inspector to the agency. This was a substantive attribution error in the generated explanation. An identical request did not reproduce exact interpretation text.

### Complete FCA PDF

Sixteen windows covered the extracted text of the full publisher PDF including the previous scheme in Annex C. Standard produced ten grounded readings and three distinct quotes. Six windows failed quotation verification. Restart reused the ten verified windows and repeated only the six failed ones. The same six remained unread.

The evidence-first candidate verified fifteen windows and retained 34 distinct signed selections. Window five failed because its generated explanation was missing or invalid. Restart reused the fifteen verified windows and requested only window five. It failed again. Offline review reopened the incomplete receipts and located the remaining lines 321–381 on physical pages 12–13. Several signed selections are fragments of a printed paragraph that need to be read together.

On rendered physical page 4, a flowchart promises to explain next steps in one branch, give reasons for declining to investigate in another, and send an outcome after an investigation. Standard credited two short passages about next steps and communicating an outcome as reasons. It also found a genuine reasons fragment on physical page 31, printed page 10 of the previous scheme in Annex C. The full sentence makes the duty conditional on a decision not to uphold a complaint. The framing and original edition boundary matter. [FCA PDF](https://www.fca.org.uk/publication/corporate/complaints-scheme-november-2023.pdf)

### Previously disclosed ACT Ombudsman full article

The 60-line publisher article provides a second end-to-end check with the same four windows used in [the earlier test](../whole-article/README.md). All four explanation windows returned verified readings. The candidate accepted the genuine explanation duties at lines 5 and 30, but also repeated the false explanation finding on the offer of information at line 59. For revision, only three of four windows returned a result and none produced an approved quotation. The window that failed to complete contains the relevant express limit on the Ombudsman's power. The released scope-focused profile had verified this limit. This comparison informs the release decision even though the article and its problem were already disclosed.

Keep the candidate in draft. Development needs targeted, matched tests of decision authority versus procedure, an exception immediately following an otherwise valid duty, and notification versus reasons placed in a differently sized reading window. The follow-up must count interruptions, wrong firm wording and loss of contextual conditions as adverse outcomes. Preserve the earlier successful cases and run new source material before proposing a production change.
