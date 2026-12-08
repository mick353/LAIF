# Automatic eight-criterion documentary judgments

The normal engine, document runner and guided research report now produce an
automatic judgment for each of A.1–A.4, Q1–Q3 and G.1. These are deterministic
English-language rules over supplied text, not model API calls. The module is
`scripts/laif_auto_criteria.py`; its bytes are included in the toolchain identity.
This is a new detector and interpretation layer. Existing numerical dimensions,
native certification and source-bound authored reasoning remain separate.

## Decision contract

Each criterion has three explicit components, recorded in the result. A witness
must match all patterns for its component in one contiguous source clause.
Word lists or matches assembled from disconnected passages cannot support it.
The result retains the exact clause, character offsets, extracted-text line,
quote hash and its classification. All matching clauses remain available;
deleting one cannot silently retain that clause as evidence.

The decision-explanation and decision-revision components check whether the
governing words apply to explaining or changing the outcome itself. A request
to reverse a decision and instructions for delivering a decision notice can
still appear as passages to inspect. For direct readings, the JSON records
the actor, governing words, action and any recognised opening condition at
their exact offsets. A stated power to revise can support the revision
component. A permission to explain leaves an explanation duty open. A passive revision
clause can establish what must or may happen to a decision while leaving
the decision-maker unidentified. For required denial notices, the reader
uses the [source structure](../LOCAL_SETUP.md#trace-a-passage-to-its-heading-and-list-introduction)
to link the mandatory list introduction to wording that identifies the
unmet conditions leading to the outcome. The exact passage includes both.
The method digest covers the automatic reader and its structure reader.

An immediately following reference to “this duty” or “this requirement” can
supply a separately quoted waiver of a single reasons duty. A reviewer can
therefore see the main rule and the exception together. Indirect references,
intervening paragraphs, unrecognised roles and more complex grammar can
remain unresolved. Source eligibility still governs every conclusion.

| Automatic determination | Meaning |
|---|---|
| PROVISIONALLY_SUPPORTED | All three components have explicit documentary-requirement witnesses and no detected contrary wording |
| PARTIAL_SUPPORT | Some requirements or qualified mentions were found, but at least one explicit component is unresolved |
| NOT_ESTABLISHED | The rules did not establish the required support, or found only contrary wording |
| SOURCE_CONFLICT | Supporting requirements coexist with detected contrary wording; scope and exceptions need review |
| REVIEW_REQUIRED | Input is empty or the extraction-quality gate does not admit documentary conclusions |

Recommendations, hypothetical/historical examples and clauses longer than 1,600
characters are retained as qualified/context evidence rather than sufficient
requirements. Explicit denial phrases cannot count as positive support. These
are bounded lexical rules, not complete negation, exception or legal analysis.
The absence of a match does not demonstrate absence of a safeguard.

Every criterion supplies a separate plain reader summary, missing components,
framework basis, component counts and an unvalidated-inference confidence label.
No probability is fabricated. A.4 applicability remains for review; the engine
does not silently assign NOT_APPLICABLE. Operational status remains
NOT_ESTABLISHED even when documentary requirements are provisionally supported.

## Interpretation limits

In `laif.automatic-criteria.v2`, when the extraction gate closes or the retained text is blank, all eight
judgments abstain. Each component keeps its name. Its `supported` and
`contrary` values, the criterion's `supported_component_count` and its
`missing_components` are JSON null. The required component count still
describes the rubric. An eligible source with no match can instead produce
a measured count of zero. Consumers must preserve this distinction.
Located words in an ineligible extraction retain their quotation, offsets,
line and digest as `SOURCE_VERIFICATION_REQUIRED` leads for checking the
original. Historic runs preserve their original method identity and fields.
A reader of an earlier `REVIEW_REQUIRED` row should also withhold component
counts and substantive polarity until the source has been checked.

For a new single-document run with a closed gate, the institutional report
also withholds the positive wording summary. If the extraction is readable but
the search admits no passage, the report directs the reader to inspect the
original before citation. In its JSON, the top-level and
executive-summary `strengths` lists are empty and
`diagnostic_interpretation_status` is `SOURCE_VERIFICATION_REQUIRED`.
Raw wording signals and their rubric summary remain available in
`withheld_strength_diagnostics` for tracing. The empty display lists indicate
withheld interpretation. The original source, numerical diagnostics and any
attributed human reasoning retain their own identities.

Components can occur in different clauses; the software does not establish that
their actors, scope, dates and exceptions align. Inspect the quotations together.
Legal force, equivalent enforceability, universal application and proportionality
require substantive review. Empirical performance and adversarial robustness
require supplied, evaluated operational evidence. The module does not establish
those properties from policy promises. Source authority is not inferred from
the automatic label. No independent accuracy claim is made.

## Authored review and compatibility

The additive `automatic_criteria` field never overwrites `criteria_review`,
`submitted_review` or canonical reasoning. An authored review remains visibly
attributed. The research dossier's unannotated status becomes
AUTOMATIC_DOCUMENTARY_DRAFT; poor-source and author-annotated states remain.
Consumers of the old status should use the new state or inspect the additive
field. Retained reports keep their original method and wording. Old source-
locked review files must not be silently rebound to the new fingerprint.

## Verification and rollback

Focused tests cover all eight complete/partial/missing cases, 24 targeted clause
deletions and unaffected criteria, weak wording, explicit contrary requirements,
hypotheticals, exact spans, unsafe markup, extraction abstention, engine output
and a retained real NIST deactivation-clause mutation. These validate specified
mechanics and selected examples, not general accuracy. Broad historical scores
can stay constant while the new component evidence changes appropriately.

Run `python -m unittest tests.test_auto_criteria` and the full local verifier.
The committed corpus reports are regenerated; historical protected reports stay
untouched. Rollback is a revert of the release commit and restored Site engine
pin. Existing source documents and authored reviews need no content migration;
new automatic outputs retain their own method identity.
