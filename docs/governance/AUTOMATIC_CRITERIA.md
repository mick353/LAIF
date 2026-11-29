# Automatic eight-criterion documentary judgments

The normal engine, document runner and guided research report now produce an
automatic judgment for each of A.1–A.4, Q1–Q3 and G.1. These are deterministic
English-language rules over supplied text, not model API calls. The module is
`scripts/laif_auto_criteria.py`; its orchestrator and imported relation readers are bound into the method identity. The broader toolchain fingerprint also includes the extraction and reporting code.
This is a new detector and interpretation layer. Existing numerical dimensions,
native certification and source-bound authored reasoning remain separate.

## Decision contract

Each criterion has three explicit components, recorded in the result. A witness
must come from a contiguous source passage. For transparency and the three
Coherence questions the reader checks the action that an obligation or
power governs. Some relations can use up to three adjoining clauses within
1,100 characters if a specific rule connects the named notice, safeguard,
certification or listed decision. It retains the entire passage including
conditions. Unsupported lexical matches remain review leads.
The result retains the exact clause, character offsets, extracted-text line,
quote hash and its classification. All matching clauses remain available;
deleting one cannot silently retain that clause as evidence.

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

Components can occur in different clauses; the software does not establish that
their actors, scope, dates and exceptions align. Inspect the quotations together.
Legal force, equivalent enforceability, universal application and proportionality
require substantive review. Empirical performance and adversarial robustness
require supplied, evaluated operational evidence. The module does not establish
those properties from policy promises. Source authority is not inferred from
the automatic label. No independent accuracy claim is made.

## Operative wording and quotation admission

An eligible witness can include optional `operative_wording` with exact
subject, duty or power, action and condition spans. Offsets are Unicode
code-point offsets in the retained extraction. A grammatical subject such as
a notice can be the thing regulated. The field does not identify an actor by
inference. A `linked_clauses` witness preserves the adjoining source wording.
The institutional and research reports identify positive, contrary, mixed,
qualified and withheld readings separately. The raw numerical rubric uses
its established dimensions; it cannot identify the direction of an obligation.

A document can put a duty in the introduction to a numbered or bulleted list.
A `governing_list` witness keeps the contiguous source from introduction to
item, plus the end of the introduction and the start of the item. It requires
an operative list introduction and a matched item at the same level. A new
heading or prose paragraph stops inheritance. Alternative items and examples
cannot independently establish a duty. Some short printed continuations
also resolve a named antecedent across an enumerated paragraph break. The full
passage is retained, including any qualifications and intervening words.

An unqualified first-party service promise to give the reader information can
supply documentary wording. Its rationale identifies it as the service's own
undertaking. Implementation and enforceability need separate evidence.

The document processor and research runner also accept a complete statement of
authority as a candidate quotation. When ordinary retrieval finds no suitable
quotation, the runner can admit readable native English prose if the high-confidence
built-in TXT or Markdown extraction reproduces the original UTF-8 byte digest.
The candidate must pass sentence-completeness and damage checks. The original
hash and exact span are retained. This establishes what words the supplied
file contains. An external source attribution or implementation claim still
requires its own evidence.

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
