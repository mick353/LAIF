# Reading before topic selection

17 December 2026 · Codex · codex/open-reading-20261217 from 42e89a2. Experimental English inspection only. No canonical reader, rubric, saved assessment, source corpus, server, score or holdout changes. Do not promote this trial. Remove the optional invocation to revert.

## Question

Can an inspection pass find instructions, modal wording, subjects, actions and scope before it knows a document's subject? It accepts only source text. A versioned hash covers all three runtime modules. The inspection surface can expose original wording alongside the existing topic-based analysis. No match means only that this pass found no candidate.

Run Node 26 with `node scripts/laif_open_run.mjs NEW_DIRECTORY INPUT.txt [...]`. The new directory is created exclusively. UTF-8 input is preserved. Start and end refer to Unicode code points, with end exclusive. Retain original bytes with the results. The JSON contains original text and belongs in private evidence storage. Use `node scripts/test-open-reading.mjs` for standalone regressions.

The method first separates sentences and lists. It keeps shared wording for multiple directions, marks likely passive subjects and possible by-phrases separately, and preserves the original context. It uses English grammatical cues plus a small CPU neural classifier to propose subjectless commands. Features come from the first twelve tokens, spelling, position and adjacent pairs. Ambiguous modal meanings can go to review. No classification establishes legal force or operational behaviour. The choice to treat unmarked commands separately protects the distinction between an instruction and an obligation. See [agent-specific obligations](https://aclanthology.org/2022.emnlp-main.795/) and [evidence and exceptions](https://aclanthology.org/2021.findings-emnlp.164/).

## Classifier provenance

[Universal Dependencies English Web Treebank](https://github.com/UniversalDependencies/UD_English-EWT/tree/491be069d36e378f67c29f183699eea88308ea42), English EWT contributors, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The separate derived weights file retains this attribution and licence. LAIF source licensing is unchanged. No training sentences are included. Save en_ewt-ud-{train,dev,test}.conllu as ewt-{train,dev,test}.conllu in DIR. `python scripts/laif_train_instructions.py DIR OUTPUT.mjs` checks the three SHA-256 identities. Dependencies are confined to rebuilding. The model uses 8,192 hashed inputs, a 12-unit tanh layer and quantized input weights. It learned grammatical imperative mood at the root or its auxiliary. It does not predict jurisdiction, binding force or LAIF compliance.

Initial classifier test on EWT found 52 of 113 imperative sentences, with 60 predictions across 2,077 sentences. A trial adding all eligible synthetic verb-phrase fragments from training data found 69 with 148 predictions. Retaining a deterministic subset of these generic fragments gave 60 with 89 predictions. The last model prioritises a balance of specificity and coverage. Two margin units below its development threshold are for review only. These EWT test results were seen during development and are exploratory.

## Cross-subject evaluation

A separate AI annotator selected and labelled public English excerpts before their corresponding predictions. Source groups were kept apart. The reader never receives an answer key or filenames. One AI key cannot establish human agreement. Real-world prevalence and legal interpretation are outside the study. Keep publisher text and labels out of the repository. Results include failed cases. Run `python scripts/laif_open_evaluate.py SOURCE_FOLDER OUTPUT_DIRECTORY` only after sealing predictions. The folder contains UTF-8 sources and key.json keyed by filename with sha256 and expected entries containing label, start, end, actor, action and qualifier. Empty fields indicate no required substring.

A located target needs a candidate cue inside its reference interval, including review candidates. Matching direction requires a unique prediction with the reference label. Full span additionally requires that the entire interval is in context. All fields also requires each nonempty reference substring in the corresponding extracted field. A longer-than-necessary selection can pass. A passive subject recorded as the reference actor can fail. These are diagnostics, not measures of full semantic accuracy. Controls count false non-review alerts on annotated ambiguous text separately. Unmatched predictions require inspection.

| Stage | Targets | Cue | Direction | Full span with direction | All fields | Control alerts |
|---|---:|---:|---:|---:|---:|---:|
| F initial, no classifier | 46 | 20 | 15 | 10 | 2 | 1/6 |
| G initial, first classifier | 45 | 24 | 7 | 6 | 3 | 0/10 |
| F revised replay | 46 | 32 | 18 | 17 | 12 | 0/6 |
| G revised replay | 45 | 28 | 14 | 12 | 7 | 0/10 |

F and G became development data on inspection. They include independently selected instructions where the annotator inferred strength from the broader context. The initial method confused descriptive necessity with an obligation and cut lists at paragraph breaks. Training on structural commands and retaining list context helped some cases. Remaining limitations include short commands, passive attribution, nested quotations, implicit obligations, cross-sentence conditions, punctuation and linguistic variation. Inputs over two million UTF-16 units or 5,000 candidates require smaller excerpts. Oversize blocks or blocks with more than 32 modal markers are disclosed as skipped. The inspection feature must stay distinct from rubric measurements. The PR records a further source-disjoint check of the locked method, deployment and open work.
