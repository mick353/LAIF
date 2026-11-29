# Who can change a decision, and who receives its reasons?

On 11 previously unseen practical passages from seven public service guides, the original local reader matched **8/11** frozen judgments and the revised reader matched **7/11**. Both correctly identified five of the seven cases that expressly supplied or excluded a protection. The revision issued fewer unsupported positive readings, issued more unsupported denials, and returned no usable opinion on two questions. This test provides no basis to replace the original method across the board. [Frozen protocol](protocol.md) · [Paired outcomes](paired.json) · [Context audit](context-audit.json)

| Result on identical input | Original, 11c3ebb | Revised, 21566f1 |
|---|---:|---:|
| All questions, including unavailable readings | 8/11 | 7/11 |
| Explicit / contrary / unresolved matched | 4/4 · 1/3 · 3/4 | 3/4 · 2/3 · 2/4 |
| Accepted local readings | 11/11 | 9/11 |
| Correct decisive judgments | 5/7 | 5/7 |
| Correct decisive judgments with all prespecified quotation anchors | 5/7 | 4/7 |
| False positive / false contrary directions issued | 2 / 1 | 0 / 2 |
| Verbatim quotations at the correct source location | 11/11 | 11/11 |
| Quotations that established their assigned direction in context | 7/11 | 7/11 |

Six judgments were correct under both methods. The revision gained one and lost two. Two judgments were wrong or unavailable under both. A mixed answer can introduce a false direction despite also containing a correct one. An unavailable reading is included in every relevant agreement denominator. Two constant-class guesses, always affirmative or always unresolved, would each match 4/11. The study had no genuinely mixed target. [Original results](e-old-scored.json) · [Revised results](e-new-scored.json)

## What changed in practice

- **Qualified authority.** The revised reader correctly located the condition limiting an independent assessor's ability to overturn an earlier student-finance decision. Its explanation dropped that condition and gave a broader impression. In the council-tax guide, it recognised the power to change a valuation band but also counted the promise to explain an unsuccessful challenge as a denial of authority. That wording may suggest that some particular changes are impossible. The passage also expressly allows the office to revise the band and does not identify the promised explanation as a restriction on its authority. [Student finance appeals](https://www.gov.uk/guidance/appeals-procedure) · [Council Tax challenges](https://www.gov.uk/challenge-council-tax-band/after-you-make-challenge)
- **Which action belongs to whom.** Both models misread a visa applicant's ability to cancel a pending application. The original supplied both an affirmative and a contrary judgment about revision. The revision called the same cancellation deadline an express denial of the power to revise a completed outcome. The passage describes what the applicant can do while waiting. [Visa cancellation guidance](https://www.gov.uk/cancel-visa)
- **Receiving an answer or receiving its reasons.** The original wrongly treated notification of an arts-funding result as access to reasons, although it also identified an explicit exclusion of individual feedback. The revised response failed its own check for signed evidence and returned no reading. A different revised response correctly recognised access to reasons for a benefit decision, yet its quote started with a pronoun and omitted the precise route through the responsible benefits office. It was contextually appropriate and missed the prespecified anchor. [NSW application guidance](https://www.nsw.gov.au/grants-and-funding/downing-centre-first-nations-art-commissions%E2%80%8B-eoi) · [Benefit decision explanations](https://www.gov.uk/mandatory-reconsideration/before-you-start)

## Scope and evidence

A separate Codex evaluator knew the earlier error types, selected the targeted passages and froze the expected labels and signed evidence before either reader was run on E. Both model methods were fixed before the implementation owner saw the packet. Each received only a passage and the generic LAIF component. The same installed model and decoding settings were used. Local output validation kept missing or unusable answers in the denominator. The same evaluator inspected every emitted quotation and rationale in the context of its original passage and noted ambiguities. [Source map](sources.json) · [Frozen expected readings](packet.json) · [Quotations and interpretation audit](context-audit.json)

This is a deliberately small challenge on three components. Four cases came from one student-finance procedure. The sample contains no independently adjudicated human labels or population sampling. A review of meaning and an exact quotation check answer different questions. D was used for diagnosis after its initial test; the service-policy packet C was previously exposed. Each packet retains its own denominator and role.

All seven normalized publisher pages matched on a second acquisition; one original HTML response was byte-identical. The eleven model inputs reconstructed byte-for-byte from those seven snapshots. The source record retains URL, selection location, SHA-256 identity and dates. Raw agency material and unrestricted model output remain in local evidence. [Source recheck](source-refetch.json) · [Reproduction instructions](REPLAY.md)
