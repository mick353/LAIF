# Which Swift reader should LAIF keep?

28 December 2026 · Internal development evidence · [results](RESULTS.md) · [per-row decisions](scores.csv) · [metrics and runtime](metrics.json)

## Decision

Keep the current development reader. **Neither reader qualifies.** The default gave 227 correct labels, including 170 of 184 decisive rows. It made 15 wrong firm calls out of 185 (8.1%). Candidate #248 fixed seven decisions and lost 27 others, with 15 wrong out of 166 firm calls. It required 3,489 calls against 2,518 for the default. It covered seven additional complete evidence sets in total, but missed 19 more decisive labels.

The default misclassified six passages as mixed. Another three mixed passages lost one side. Six of 15 wrong firm answers were on rows where the annotators disagreed before adjudication. The other nine remain errors against agreement. No labels, thresholds or weights changed. Every paired prediction replayed exactly. The first attempt on r4-012 exposed a repeated request. The 21 calls were repeated once for recovery. The two streams were byte-identical and contained 20 unique requests. Replay now verifies every record seal and request digest before accepting an identical repeat. Conflicting repeats remain errors.

### How much evidence was missed?

The default covered the official reference in 78 of 184 decisive rows. The historical scorer takes the first matching annotation. A [separate diagnostic](evidence_view.py) verifies the adjudicator's recorded alternatives and evaluates those where available. It finds 113 complete rows on the same default answers, gaining 14 in round 3, 20 in round 4 and one in round 5. No new wording was recovered by changing reference. Round 9 has no separate adjudicated evidence field.

Supplementing the actual citations with case reconstruction raises the official count from 78 to 113, and the alternative count from 113 to 139. Twelve gains are common to both changes. Character volume by direction rises from 85,066 to 153,942 and mean citation overlap on correctly decided decisive rows drops from 74% to 61%. Completeness can be bought with irrelevant text. Neither result clears a reader for use as a judge.

### Further attempts

Four follow-up methods ran after inspecting failures. All are development work. The unchanged scorer was applied separately.

- Independent, defer and supplement use case reconstruction, described below.
- [Challenge](challenge.py) asks the same model to falsify both directions independently. Challenged defers disagreements with the default. Expanded retains the default and adds agreed citations.
- [Relationship](relationship.py) receives the union of proposed items by direction from the two original readers, together with the full component definition and surrounding text. It has to identify the actor, operation and object and test whether an exception changes that operation. Verified_only defers disputes and linked supplements without changing labels.
- [Dual](dual.py) requires a separate actor selection and two numbered fields for positive and negative evidence. It lets either field be zero. The earlier free-form case method could stop after one side. In recorded outputs the relationship experiment emitted cases before its objection and missed every mixed row. Q05 supplied no actor/action for one case. That malformed response remains unavailable in all three dependent results. No claim that the error rate improved by dropping it.
- Each follow-up uses 264 source windows across 248 cases. The first four readings unanimously made three wrong firm calls. The same model can repeat the same error.

The dual experiment recovered 22/32 mixed decisions against 0/32 for relationship and 29/32 for the default. Several inputs and instructions changed together. This cannot establish which change mattered. Using dual only for evidence gave 125/184 complete rows, with 47 gains and no losses on the official reference. It increased quoted characters by direction to 158,205 and brought mean overlap down to 60%. Using it as an agreement filter left seven wrong firm answers out of 155 and 41 reviews, exceeding both limits. **None of these approaches is eligible.**

The low thinking setting allows direct answers. The runtime reported reasoning on 2,416/2,518 default calls and 2,897/3,489 candidate calls. Eight of 15 wrong firm default rows included at least one direct answer, as did 64 of 227 correct rows. A direct answer is neither a necessary nor a sufficient explanation of an error. No private model thought text is needed for these checks.

## Check the saved words

The [optional offline view](../../reader-programme/READING_CONTEXT.md) recovers source context without changing a reading. On the archived default responses, a previously expanded clause on r4-054 ended inside its own operative selection. The view restores the full operation. It groups duplicate anchors, keeps linked support distinct and leaves ambiguous pairings visible. Across all 248 exports and 264 windows, an independent software check traced 917 displayed intervals, 495 highlights and all 435 support references. It did not assess the soundness of the reasoning.

## Design

The comparison covers the entire 248-row English development set across rounds 3, 4, 5 and 9. No selection on past correctness. The readers receive the passage and component, without the reference readings. These cases have been used in reader development. They cannot establish performance on new documents.

Default uses checked-linked-operations from a93c8eb. Candidate uses the ten added modules of checked-rule-branches from 5447f36 (#248) over the same common dependencies and scoring code. This compares the reading strategies on Swift. It does not measure a complete alternate application. The common dependencies were checked against their committed bytes, allowing line endings. The comparison used Swift Qwen4 35B A3B on Basalt with temperature 0, seed 42, low thinking, 1,536 reasoning tokens, 8,192 requested context, four private concurrent slots and 65,536 total capacity. Paired order uses a seed-42 shuffle and alternates which reader goes first. Both use the same source windows and merge policy in [reader_run.py](../swift-honesty-20261228/reader_run.py). This four-slot setup differs from single-user execution.

[Reconstruction](reconstruct.py) is a separate follow-up on all the same inputs. It was designed after inspecting earlier errors. It asks for the actor and operation, a possible mistaken interpretation, operative source items, foundations and limitations. It sees no prior answer. It can name only item numbers, and code recovers exact wording from the source. Different clauses can supply the trigger and consequence. A shared operative item for both effects prompts review. A shared foundation can still appear on both sides. No independent verifier validates the model's reasoning.

[Proof assembly](proof.py) measures two alternatives on those readings. Supplement keeps the original decision and joins overlapping or contiguous quotations separated by at most one line break of whitespace. It also includes the second reading's selected passages where labels agree and each direction has overlapping letters or digits. This is a loose overlap check, not proof that both identify the same operative words. Defer sends disagreements or insufficient overlap to review. Neither mechanism treats a review as a correct answer. Increased quotation volume can inflate coverage. Check citation overlap and review costs alongside completeness.

## Reading the numbers

The [unchanged scorer](../../../scripts/laif_reader_eval.py) requires full coverage of the marked offsets for each required direction. Even a missing space can break a reference interval. A literal quote can still concern the wrong actor. A correct label without the required evidence is incomplete. We track decision accuracy and quotation quality separately, following the distinction studied in [ContractNLI](https://aclanthology.org/2021.findings-emnlp.164/) and [ALCE](https://aclanthology.org/2023.emnlp-main.398/). Neither paper validates LAIF. The supplementary overlap diagnostic compares sets of letter and digit positions by direction on correctly classified decisive rows, using the reference alternative with greatest intersection over union. It excludes punctuation and is not a release metric.

To regenerate the tables, run `python -B docs/research/swift-paired-20261228/summary.py` from the repository root. This checks row counts and label consistency. Re-scoring quotations requires the retained private source files, packets and sealed responses. Publisher wording and model transcripts are excluded from this publication. With the private evidence present, run `python -B docs/research/swift-paired-20261228/verify_overlays.py .local-evidence` to reproduce the four follow-ups from sealed calls and rescore both stored original predictions. This requires no inference. The full paired replay used the two original revisions. No code in this research directory is imported into the Site or the production reader.
