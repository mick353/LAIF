# Trial documentary scoring · 17 December 2026

Codex owns this experiment on `codex/documentary-scoring-20261217` from `42e89a2`. The proposed interpretation needs dedicated human review. It does not replace the canonical documentary judgments, numerical dimensions, Integrity Layer, Coherence Test, certification or operational findings.

Run `python scripts/laif_documentary_score.py INPUT --scope excerpt` from the checkout. The command emits JSON on standard output, retaining source metadata and separate baseline and trial method identities. It reuses the local extractor and existing primary quotation gate. It needs no external account or model. To revert, stop invoking this command. Older assessments remain unchanged.

## Decision rule

Read the eight checks as 24 separate questions about supplied wording. Keep the original order and component names. Split coordinated operators, recover soft wraps, carry governing list introductions, include immediate qualifications and distinguish reported examples from directed action. Each witness has an exact end-exclusive span in Unicode characters, extracted line, text and SHA-256. The operator is a normalised cue. Read the surrounding quotation before relying on it.

A part earns one credit for direct duty wording, including a conditional duty only within its stated scope. A right or capability, advice, a denial, an unresolved question or opposing wording earns no duty credit. The exception for a required right concerns the ability to challenge or secure access where that ability is itself the component. A direct prohibition on transferring protected data can impose a protective restriction. A prohibition on an intervention can instead deny it. Opposing wording requires scope review. A part can have multiple witnesses and a passage can bear on more than one part. The summary gives priority to duty wording when recommendations or powers also appear. Review every direction separately.

This count measures a selected form of documentary specificity. Do not rank documents on it. A recommendation can be useful and contain no mandatory language. Applicability, legal force, actual implementation, the complete actor hierarchy and long-distance cross-references are unresolved. The method uses bounded English patterns, with no learned language understanding. It can misread quotations, headings, abbreviations, nested conditions, other languages and actor changes. It can miss equivalent unrecognised wording. An unrecognisable source, closed evidence gate, oversized block or lack of interpretable evidence withholds the total. The English check is only a basic screening heuristic. At most three quotations per observed direction per component are retained. Omitted matches are counted.

## Development checks

Two separate sets of official excerpts were prepared with reference spans before the corresponding outputs were frozen. The implementer did not see each key before that set's first prediction. One AI annotator selected the evidence, without independent human agreement or legal adjudication. These are development materials, separate from registered holdouts. Results concern the supplied excerpts only, including historical sources. A hit needs the same component and direction plus an overlapping citation. Conditional duties count as duties. Full coverage additionally requires every non-space character of the target across linked quotations and governing context. Missing and gated outputs stay in the denominator. These selected targets cannot measure precision across unlabelled claims.

| Set | First method prefix | Direction and overlap | Also full evidence | Revised development replay |
|---|---|---:|---:|---:|
| B, eight sources | ccd30d49 | 3/12 | 2/12 | 10/12 with full evidence |
| C, six sources | 4ade4bef | 2/10 | 2/10 | 6/10 with full evidence |

The first version lost a written reasons requirement when a following footnote introduced a quotation and failed to connect statutory subdivisions. The second mistook an appellate body's name for evidence of a duty to challenge, and a grant of power for ambiguous wording. Both needed correction. The final replay still lost five targets at the primary quotation gate. Publication of a decision was insufficient by itself to infer publication of governance reasoning. No issue here establishes a breach. The two unrelated controls were gated. They cannot establish specificity. Three B and one C review targets received no firm reading on the overlapping span on their initial runs. These scores exclude those four review targets.

Trial source SHA-256 `707d12dc55029dd491ffd7cdc239b954bb5858bc4caf78f201b3b4a0f7a4eac3`. No publisher text, workspace records or private URLs are committed. Test the exact version on new inputs before considering promotion. The separate Workspace release and acceptance record belong in the PR handoff.

### Public source index

- [B01 · US Consumer Financial Protection Bureau, Circular 2022-03](https://www.consumerfinance.gov/compliance/circulars/circular-2022-03-adverse-action-notification-requirements-in-connection-with-credit-decisions-based-on-complex-algorithms/) · af0fbd59f5406c946fa6b0195d03cd6742c8aa23b4caf9276e37ef08a747c7d4
- [B02 · Government of Ontario, Responsible Use of Artificial Intelligence Directive](https://www.ontario.ca/page/responsible-use-artificial-intelligence-directive) · ea44cae4a0a7a5982f4d65957b77b6b7956058d7ec9fdabe1f6dbbb2b68481d5
- [B03 · UK Government, Code of Practice for the Cyber Security of AI](https://www.gov.uk/government/publications/ai-cyber-security-code-of-practice/code-of-practice-for-the-cyber-security-of-ai) · 39bb67cbabb5b67f898806b713eb6639cf4e0af4b6be84fe82dbe841f59917b9
- [B04 · Province of British Columbia, Policy on the use of generative AI](https://digital.gov.bc.ca/ai/gen-ai-policy/) · e6da5c51782c5c786c7c101e3c4ca7cb898f7082eef2bbfacf3add53738d76fb
- [B05 · Irish Statute Book, Pensions (Amendment) Act 2002](https://www.irishstatutebook.ie/eli/2002/act/18/section/3/enacted/en/html) · 9896e93418508901bc8482bf9f06d49af60bb8142c8ae404e874dd217af65548
- [B06 · Tasmanian Civil and Administrative Tribunal Act 2020](https://www.legislation.tas.gov.au/view/whole/html/current/act-2020-024) · f139d9ff1c135e8dc2d23ae80643f5526af69dda05af070e8f157357e4278af5
- [B07 · Australian Federal Register of Legislation, Administrative Review Tribunal Act 2024](https://www.legislation.gov.au/C2024A00040/2026-01-22/2026-01-22/text/original/epub/OEBPS/document_1/document_1.html) · 986a29a36a84ee184f1c5e2d63b0ec46406b3b8160a0d2de224bf7ae3e1a0506
- [B08 · US National Hurricane Center, Forecast Models](https://www.nhc.noaa.gov/modelsummary.shtml) · 373896eb560f9a2e22f1bf0c6832966ba3662afc9c74c333768342d363c925e2
- [C01 · South Africa, Department of Justice and Constitutional Development, Constitution of the Republic of South Africa](https://www.justice.gov.za/legislation/constitution/chp02.html) · 357e2cb169d3023f70fa4771b3d4c8ffc47b16f15ee6cd6e57cec25e2f81879f
- [C02 · UNESCO, Recommendation on the Ethics of Artificial Intelligence](https://www.unesco.org/en/legal-affairs/recommendation-ethics-artificial-intelligence) · dc7df8b4042759a5e522618af657e8e1dd39e57f50924d94fa26d26f5d4d8c15
- [C03 · United States Code, Title 38, Part V](https://uscode.house.gov/us/usc/t38/partV.html) · cc44ef622853a0774737a331dd83c0a31150a2ba7afe08a8e34b3fa372e2f08e
- [C04 · ICANN, Rules for Uniform Domain Name Dispute Resolution Policy](https://www.icann.org/resources/pages/udrp-rules-2024-02-21-en) · 4c41cb8c2146e730e4d275a2188aae424e87c589b66a2fba931be87a80ae90c5
- [C05 · United Kingdom, Budget Responsibility and National Audit Act 2011](https://www.legislation.gov.uk/ukpga/2011/4/enacted/data.html) · 830b7c0cd5a1eccd7dfcd1c939fb334094ae807f80a1825b40208250d7544ea4
- [C06 · European Space Agency, Euclid](https://www.esa.int/media/euclid-esa-s-mission-into-the-unknown) · cc740db025159fdb90ac07125a4699aee49acc639ec94279c05515ec24997ec8

## Qualification outcome

**Do not adopt the trial score.** On fresh set D, locked before inspection, zero of seven selected targets received the right component, direction and overlapping quotation. The existing primary quotation gate withheld five on D02 and D03. D01 missed a restriction in an inline list. D04 missed a discretionary referral and turned an opinion into advice on one of three review controls. Failure combines source screening and actual misreading. Removing a safety check cannot resolve this. The earlier baseline also had no direct duty matches on those selected targets. That comparison cannot establish a trend in overall performance.

## Neural retrieval and inference experiment

The separate CPU test asks whether the evidence can be found before deciding what it means. Compare [precise retrieval](https://arxiv.org/abs/2408.10343), [evidence spans and exceptions](https://aclanthology.org/2021.findings-emnlp.164/), [deontic modality](https://aclanthology.org/2023.nllp-1.15/) and [shortcuts in inference](https://aclanthology.org/P19-1334/). These sources motivate separate measurements. They do not validate this system.

Use scripts/laif_cpu_retrieval.py with --assets DIR --out NEW --nli followed by paths to UTF-8 text files. Each of retrieval/ and inference/ in DIR needs its original tokenizer.json and the ONNX file listed in FILES. SHA-256 checks are mandatory. The Windows CPU run used onnxruntime 1.32.0, tokenizers 0.22.2 and numpy 2.4.6. Optional dependencies load only on request.

- [MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41), onnx/model_quint8_avx2.onnx with masked pooling, unit normalisation and cosine similarity.
- [DeBERTa-v3-xsmall NLI](https://huggingface.co/Xenova/nli-deberta-v3-xsmall/tree/2a4f614a701367a02d51389039afc998faeda637), onnx/model_int8.onnx for a four-way diagnostic on the first dense hit. Pick the largest entailment probability across four hypotheses. Forced choice cannot abstain and conflates different roles. No use for scoring or certification.
- BM25 uses the same 72-word windows, stride 36 and 24 generic queries as MiniLM. The hybrid starts with [reciprocal rank fusion](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf), ensures a representative of each method and fills remaining positions from fusion. The browser search has its own tokenizer and uses dense order alone if lexical overlap is completely absent. The numbers below apply to the CPU experiment only.

Run scripts/laif_evaluate_retrieval.py FOLDER NEW after freezing predictions. The local FOLDER contains sources and key.json mapping each filename to sha256 and expected component, criterion, label and end-exclusive character spans. Exclude review-only controls for this retrieval metric. Count half or more non-space target characters in the first hit and complete coverage across three hits. Joint requires both half coverage in the first dense hit and correct direction. E used a separate AI annotator and six fresh official excerpts, with the answer key hidden from the implementer through prediction. No registered holdout used. Reader SHA-256 b9491b98229d0ec7c3976b10f4896f1bcbc1cac291f72732c034ec0df3c14fdc.

| Set | Targets | BM25 first / three | MiniLM first / three | Hybrid first / three | Joint |
|---|---:|---:|---:|---:|---:|
| B development | 12 | 7 / 8 | 10 / 7 | 10 / 9 | 4 |
| C development | 10 | 5 / 6 | 4 / 8 | 6 / 8 | 1 |
| D development for retrieval | 7 | 2 / 4 | 3 / 2 | 3 / 3 | 2 |
| E unseen | 10 | 0 / 3 | 5 / 5 | 2 / 5 | 3 |

Hybrid helped on some targets and lost first-place relevance on E. The classifier often confused permission and guidance. Small clustered selections, incomplete negative labels and possible pretraining exposure prevent a general accuracy estimate. Next test requires source-disjoint labels for actor, action, modality, qualification and evidence, including unrelated passages. Keep retrieval under manual inspection only. No changes to website scoring, model defaults or historical results.

### Further public sources

- [D01 · US Food and Drug Administration, Code of Federal Regulations, Title 21, Part 11](https://www.govinfo.gov/content/pkg/CFR-2025-title21-vol1/xhtml/CFR-2025-title21-vol1-part11-subpartB.html) · 6cbd237de6a2fec5a40ebc24f8fe04c900fb28407d29516f6e333cf874c4e61a
- [D02 · Public Service Commission of Canada, Artificial intelligence in the hiring process](https://www.canada.ca/en/public-service-commission/services/appointment-framework/guides-tools-appointment-framework/ai-hiring-process.html) · d3dfa7921b797c5548af0fa230633a25ca5dd7cfa62664246aee1a56c9f5dfbe
- [D03 · Maine Legislature, Title 28-A, Local approval of bottle clubs](https://www.legislature.maine.gov/statutes/28-A/title28-Asec161-B.html) · 5cd5c6971d623569361b2950a2b376c4517d3757131aba7934f7e98d15ea6e3c
- [D04 · New Zealand Ombudsmen Act 1975](https://www.legislation.govt.nz/act/public/1975/9/en/latest/sections/DLM431166/) · f866ef078802032e50fbe96c54dc54cf716cc55cc3b5caa978f0269be8da5761
- [E01 · World Wide Web Consortium, Process Document dated 18 August 2025](https://www.w3.org/policies/process/20250818/) · 5f25b8e7883dce082182e4d1a9d1c1a29d2b6fc1b50b88e90ec9651105cf51dd
- [E02 · U.S. Equal Employment Opportunity Commission, Management Directive 110, Chapter 9](https://www.eeoc.gov/federal-sector/management-directive/chapter-9-appeals-commission) · 4d71e66287d51d5af0404a72c0b123c5829560a7fb89686d2cb59e6e13222cca
- [E03 · NATO, Summary of the NATO Artificial Intelligence Strategy, 22 October 2021](https://www.nato.int/en/about-us/official-texts-and-resources/official-texts/2021/10/22/summary-of-the-nato-artificial-intelligence-strategy) · a5464f28549c342b988e0197f679364a353e03146e76d109d33d5deb75f338ba
- [E04 · European Commission Directorate-General for Competition, Merger procedures](https://competition-policy.ec.europa.eu/mergers/procedures_en) · 01f91dacf36288a636baf34096be3fab4cc5c4c7b90d22ddbf393b662d0c9d1a
- [E05 · South African Department of Justice and Constitutional Development, PAJA citizen guidance](https://www.justice.gov.za/PAJA/citizen.htm) · 191562edf7a691d81c172afa05e270afe382bc056c44104aca8f62ee2a5ae110
- [E06 · Internet Engineering Task Force, RFC 2026 The Internet Standards Process, Revision 3](https://www.rfc-editor.org/rfc/rfc2026.txt) · a3bddf4b6edb08addab220bc22e45e6b0aba995056f0dadd3419ef7858205573
