# Reading before topic selection

17 December 2026 · Codex · codex/open-reading-20261217 from 42e89a2. Experimental English inspection only. No canonical reader, rubric, saved assessment, source corpus, server, score or holdout changes. Do not promote this trial. Remove the optional invocation to revert.

## Question

Can an inspection pass find instructions, modal wording, subjects, actions and scope before it knows a document's subject? It accepts only source text. A versioned hash covers the runtime modules in import order (three in the initial version, five in the context trial below). The inspection surface can expose original wording alongside the existing topic-based analysis. No match means only that this pass found no candidate.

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

## Context trial · 17 December 2026

The second experimental pass uses a small convolutional network trained only on the EWT training split. It proposes grammatical roles from spelling, nearby words and position. Three layers (widths 5, 5, 3) see up to five tokens on each side. The browser examines up to 16 initial tokens per command candidate. English rules still interpret direction and attach scope. The system has no input for publisher, subject, filenames or reference answers. This design cannot recover general world knowledge.

Rebuild with `python scripts/laif_train_context.py DIR OUTPUT.mjs` using the pinned data and attribution above. The new derived weights carry their own CC BY-SA 4.0 notice. With the quantized table, development tag accuracy plus first-token imperative F1 selected epoch 5 and threshold 0.35. On the EWT test split 23,313 of 25,094 tags matched. Of 70 predicted first-token commands, 55 matched among 67 references. This differs from sentence-root detection and says nothing about full document accuracy.

The reader separates the wording assigning an action from the party asked to act. It distinguishes possible passive performers from deadlines, keeps linked numbered introductions and adjacent exceptions for checking, and flags uncertain attachments. Contractions expressing relief, conflicting directions, negative commands and reported claims have explicit regression cases. All added spans must agree with the retained text and fall inside the cited context. Only the original target fields are scored. The new attribution and link hypotheses still need separate review.

The source selector was a separate AI worker. For each new group both prediction directories were written before the implementing session read the key. I exposed a failure to improve full evidence and more unmatched calls. It became development material before further work on negation, introductory phrases and command recognition. J was then scored once on the revised reader. The groups below are exploratory, small, English-only, and now spent. They cannot establish human agreement, independence from pretraining or accuracy on a new population.

| Sample and stage | Targets | Located | Direction | Full span with direction | All fields | Control alerts | Unmatched classifications |
|---|---:|---:|---:|---:|---:|---:|---:|
| I original | 66 | 46 | 29 | 29 | 20 | 2/23 | 4 |
| I first trial | 66 | 47 | 29 | 29 | 21 | 2/23 | 7 |
| I revised replay | 66 | 59 | 38 | 38 | 29 | 1/23 | 2 |
| F revised replay with context | 46 | 37 | 23 | 22 | 15 | 0/6 | 9 |
| G revised replay with context | 45 | 36 | 21 | 19 | 16 | 0/10 | 4 |
| H revised replay with context | 37 | 31 | 25 | 24 | 19 | 0/4 | 1 |
| J original | 32 | 27 | 9 | 9 | 3 | 2/12 | 9 |
| J revised trial | 32 | 29 | 12 | 12 | 8 | 2/12 | 8 |

No blocks were skipped. On J, seven of twelve full-span successes came from one home-maintenance excerpt. The reader matched no direction on the workplace evidence or golf excerpts. Two controls triggered alerts in licensing and jury material. The two descriptive excerpts produced only review candidates. Keep this trial optional and separate from scores. Next measure modality, list scope and actor attribution on new publisher groups with blinded human references and disagreement recorded before adjudication.

The combined identity hashes colon-joined SHA-256 hex digests of the runtime modules in the order in `laif_open_run.mjs`. Normalize runtime CRLF to LF only. Source bytes remain untouched.

- Original at 9e8f8fa, LF `febad7b266279184e3bbfcca6a894523e9d13b1ddfc0cd22738036105d315714`. The Windows baseline recorded raw `14702dfc2c9ab0a32bfc947eea47f2eef13d83be3c2e8f6468265be7c4e4096d`.
- First unshipped I trial, raw Windows `44f032c0010248062cbfa983a9fdf55a69b60afeb2d534c3cfa88a9cea0cfc4b`.
- Revised trial, LF `140fe6545de821b485f84888f494207184c4bd0aecc5ecf2e73aac6daf52492d`.
- I key `438e1d3d7690d6d9ff5c59a0c0213f9b8966805e961e00de8459693e537e6840`.
- J key `9b6c2d111c15f3b0f5efe7c206963283840e2c8a0e018a9b32d6b9c3f267d83b`.

### Source register

Public English excerpts selected on 17 December. Page contents can change. SHA-256 identifies each exact private evaluation input.

- I01 [Residential Tenancies Board, Ireland - Security deposits](https://rtb.ie/renting/rights-responsibilities/security-deposits/) `b929d98fada5f56ea8ca91d81c9e0cd8e10baa5c8f56d123dcac4ec660c9dd3e`
- I02 [Irish Revenue - Rules for duty relief on gift consignments](https://www.revenue.ie/en/customs/individuals/relief-gifts-low-value/rules-gifts.aspx) `eb274e556f1cfb86f29da0e828dd909adf8270b67d767f32b05a4b36387d5a93`
- I03 [German Bundestag - Visiting the dome](https://www.bundestag.de/en/visittheBundestag/dome/registration-245686) `41a565f1dde7e605f3e58e1af4d8414b04bb041d415ab16f13afe5857174e256`
- I04 [UK Parliament - Giving written evidence to a select committee](https://publications.parliament.uk/pa/cm/written-evidence-guidance.htm) `014bfa4afb4b4aace61071b4693fed48114be988ad0543dd95f4ce7205704430`
- I05 [Australian Electoral Commission - Postal voting FAQs](https://www.aec.gov.au/FAQs/postal-voting.htm) `39adb5314451946e407b3b23b495617f4caaab0410f4b4e31f41ea55d8428068`
- I06 [GitHub Docs - Downloading source code archives](https://docs.github.com/en/repositories/working-with-files/using-files/downloading-source-code-archives) `e5f4d458d047d74252348f67d69342fe28cf031b71061a3c5fef83ea6c4c10a0`
- I07 [Google Docs Editors Help - Print a file](https://support.google.com/docs/answer/143346?hl=en-001) `e9927841952c1a3612fcf82f5141155553f6c87e432c8ea0b630ec48e91621e3`
- I08 [University of Wisconsin-Madison Division of Extension - 5 Steps to Plant a Tree](https://hort.extension.wisc.edu/articles/5-steps-to-plant-a-tree/) `f833b6611a1076d2c02a9cac556e10895fc208f68bf5d57725fc3e80f6240d5f`
- I09 [Natural History Museum, London - Were all mammoths woolly?](https://www.nhm.ac.uk/discover/were-all-mammoths-woolly.html) `59647438ee18da6f88f6f30f124d00ab8b864525cc0e290ac40dd7529f66cff0`
- I10 [European Southern Observatory - Galactic Centre](https://www.eso.org/public/science/gc/) `c4bc173058d9d353941284da497ed830dc422f14ea8b9799a8e847a76bbc647a`
- J01 [Fair Work Ombudsman, Australia - Notice and medical certificates](https://www.fairwork.gov.au/leave/sick-and-carers-leave/paid-sick-and-carers-leave/notice-and-medical-certificates) `48d5c48d8c4f7bc26b410bdfa7ba4e54c28dcba178c18bdfef2327e984ee8db5`
- J02 [Creative Commons - Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/deed.en) `28117df58b1205cbadb4ae5a9c8fb43b55d51cc06413f8e182745c976c691623`
- J03 [Royal Canadian Mint - Coin care](https://www.mint.ca/en-us/get-started/coin-care) `87c738e48cb145eae7b7d23cba5fc2a9a5b5a97b71506161784678c9be8974f7`
- J04 [US District Court, Middle District of Florida - Qualifications, Excuses, and Exemptions](https://www.flmd.uscourts.gov/qualifications-excuses-and-exemptions) `7c488589587fdc3d1b3e2ec726986c182ef93ad0b707f355d9fbb75d5379bf65`
- J05 [US Environmental Protection Agency - WaterSense Home Maintenance](https://www.epa.gov/watersense/home-maintenance) `69358621a2ca256a106ae00b363d8ee6b38096a56ba9a7da5a7a151f85a771e3`
- J06 [The R&A - Rule 8, Course Played as It Is Found](https://www.randa.org/rog/the-rules-of-golf/rule-8) `0ccec77cf8741e351c2a54517ea3565ba902f22546fc1940a737748f8580df67`
- J07 [Te Ara, Encyclopedia of New Zealand - Glow-worms](https://teara.govt.nz/en/glow-worms/page-1) `afcf626dd3027f3ac2a60d6e4c5d7c33dfd63ab6ebfc485ab2da811772a746e6`
- J08 [English Heritage - Stonehenge reconstructed](https://www.english-heritage.org.uk/visit/places/stonehenge/history-and-stories/stonehenge-reconstructed/) `672ad724ac1b0e4bd49c64f769bc83db8fd1661ad7b31e7f716cf8a0db8620d5`

## Scope safety follow-up · 17 December 2026

Inspecting J revealed that treating a numbered continuation as a new command could reverse a prohibition. The follow-up preserves the introductory clause across sentence breaks and unfinished sublists, and separates negative imperatives from affirmative instructions. The regression set varies marker style, punctuation, line endings and governing direction. A list with neither repeated markers nor a structural introduction can still be split incorrectly. A repeated marker need not actually share the same parent.

Revised identity `ef0abce747fcea71fa9307358ed867e7ec5751d3d69cfc52e899c486f8946734`. J is now development evidence. Counts on F through I were unchanged. Another AI-selected sample K targeted list scope and negative instructions. All three versions wrote predictions before the key was opened. K key SHA-256 `20e68963782945d15680dda47811f8c26d66c78ee20992af18e5214cb5b12276`.

| Sample and stage | Targets | Located | Direction | Full span with direction | All fields | Control alerts | Unmatched classifications |
|---|---:|---:|---:|---:|---:|---:|---:|
| J scope replay | 32 | 29 | 15 | 15 | 10 | 2/12 | 3 |
| K original | 19 | 14 | 5 | 3 | 2 | 0/2 | 5 |
| K context | 19 | 14 | 7 | 5 | 4 | 0/2 | 4 |
| K scope follow-up | 19 | 14 | 6 | 5 | 4 | 0/2 | 4 |

On K the follow-up lost one direction-only match from an incomplete list. Extending its context admitted quoted terms, triggering the quotation safeguard. The full evidence count was unchanged against the preceding trial. A descriptive title also triggered a candidate outside the marked control interval. The control count does not cover all spurious classifications. No skips. Keep this experimental. Nested lists, quotations, heading detection and implicit subjects remain unresolved. K is now spent.

- K01 [United States Copyright Office - Chapter 4 Copyright Notice, Deposit, and Registration](https://www.copyright.gov/title17/92chap4.html) `43403c9fbe40b51a58180dd3e59089e9272ef25473a6632709594292de8efff7`
- K02 [Greenways Ireland - Code of Conduct](https://greenways.gov.ie/code-of-conduct/) `20b6ea3b05cb2a972101f5c95d652e41660ee375570e21e4034ff21233d587bc`
- K03 [New Zealand Consumer Protection - Quotes and estimates](https://www.consumerprotection.govt.nz/general-help/guide-to-buying-smart/quotes-and-estimates) `7176d2d86ff699bafe96fc3aa872ce0633a844006515a87ad1c20614edd25c74`
- K04 [Monterey Bay Aquarium - Moon jelly](https://www.montereybayaquarium.org/animals-the-ocean/animals-a-to-z/moon-jelly) `ed260b42ef2f921ff5256cad11771ecc1909027fee9882307563ae0370b3b9e1`
