# Testing a local reader on previously unseen passages

**Question.** Given an intact passage and one named LAIF component, does the reader identify a commitment, an express limitation, both directions or insufficient information? The study tests literal documentary interpretation. It cannot establish the position in law, whether anyone implemented a control, or safety in operation.

On 29 November 2026 one analyst selected 12 passages across six publisher sources. The analyst labelled the passages and identified ten decisive spans before model inference. There are seven decisive cases and five unresolved controls. Cases distinguish asking a decision-maker to reconsider from holding a power, receiving notification from receiving reasons, and describing deceptive behaviour from actually testing for it. Several passages come from the same publisher. The labels are internal analyst judgments and have no independent adjudication.

The reader developer received the input and reference hashes only. The development set was separate. Freeze the candidate implementation and runtime settings before showing it these passages. Use identical passages, named components and local model settings. The standard PC reader is the primary comparator. The previously released scope-focused reader is a secondary comparator. The default research dossier has its own source-eligibility gate and is measured through its ordinary entry point. Keep withheld cases in the denominator. Run each model profile once per input and retain every failure.

Report agreement across all 12, decisive cases identified, unsupported firm answers, unanswered cases and unavailable executions. Check exact quotation offsets and context, including actors and exceptions. Count how many prespecified decisive spans any returned quotation fully contains as a separate literal-coverage measure. A valid offset alone cannot establish a sound interpretation. This purposive, clustered sample cannot estimate general accuracy or an effect size in the population.

The retained original and normalized-source hashes and publisher URLs are in [provenance.json](provenance.json). [gold.json](gold.json) contains the passage offsets, expected direction, rationale and hashed decisive spans. [protocol.json](protocol.json) preserves the original pre-run description. Dates matter for the statutory sources. The Irish reference is the enacted 2014 text; the UK source is the publisher's section 17 XML captured on the observation date. Each target concerns the wording of the supplied excerpt only.

The frozen SHA-256 values are:

| File | SHA-256 |
|---|---|
| inputs.jsonl | `46594528fd21b722fd3140c58c3b56f06f7168baaef5145fe536777c6701fe71` |
| gold.json | `df6dd91bf33a79429de42b6fca92730af2be75a102673db6f36994d789af1921` |
| provenance.json | `705f9f467fe59c067f35dbf82784ecbbc831ab20f1668bef5843bed4a57559ed` |
| protocol.json | `3e2041ddade5b5d6a30bed5d34e559e62a56aa16a538795f98c259a5fe82ca0b` |

The local evidence retains the publisher bytes and normalized text separately. Normalization collapsed whitespace after HTML/XML text extraction or PDF text extraction. Use [rebuild_inputs.py](rebuild_inputs.py) with the six exact normalized snapshots to re-create the complete input. A changed publisher page must have a new identity. Bulk publisher text is retained locally.
