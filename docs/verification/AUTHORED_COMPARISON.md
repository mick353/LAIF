# What do the automatic checks miss?

28 December 2026 · Retrospective diagnostic of seven retained extracts. Run `python -B -m scripts.laif_authored_comparison` from the checkout to print this report.

The automatic and source-bound reviews share a label on **12 of 16 criteria**. Of 38 authored excerpts, **3** overlap a rule witness for the same criterion and **0** overlap an explicitly credited witness. A matching label can hide different evidence.

The full candidate list overlaps **10 of 38** criterion-linked excerpts. The displayed core passages overlap **3**. **0** are wholly contained. Improving rank alone cannot recover a passage that never entered the candidate list.

DTA has four disagreements. On A.3, a mention of scope gives a partial rule label even without an explicit component match. The author discusses deployment gates and outstanding operational tests. On Q2, Q3 and G.1 the author finds partial support in proportionality, change review and oversight. The rules find none. All eight NIST labels coincide. Neither source has independently adjudicated answers.

## Source overlap by criterion

The 38 criterion-linked excerpts reuse 20 distinct source spans. They are correlated. The broad provision index covers 75.3% of Australian DTA policy 2.1 and 97.6% of NIST AI RMF 1.0 by extracted characters. It overlaps 38 excerpts if topic is ignored but only 9 when the passage must be routed to the reviewed criterion. A long block can overlap evidence by chance.

Count each authored excerpt once per column. Rule includes all automatic witnesses. Explicit includes only credited ones. Routed uses the broad provision index for that criterion. The Candidates column counts overlaps anywhere in the ranked list. Core measures the displayed question passages. With context adds their following context. Each overlap requires at least one shared letter or digit at the same extracted offsets. Contained requires one core passage to enclose the whole excerpt. Even full containment cannot prove the same interpretation. Excerpts can support a limitation or an alternative reading.

| Source | Criterion | Label | Excerpts | Rule | Explicit | Routed | Candidates | Core | With context | Contained |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Australian DTA policy 2.1 | A.1 | same | 2 | 0 | 0 | 1 | 1 | 0 | 0 | 0 |
| Australian DTA policy 2.1 | A.2 | same | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Australian DTA policy 2.1 | A.3 | **different** | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Australian DTA policy 2.1 | A.4 | same | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Australian DTA policy 2.1 | Q1 | same | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Australian DTA policy 2.1 | Q2 | **different** | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Australian DTA policy 2.1 | Q3 | **different** | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Australian DTA policy 2.1 | G.1 | **different** | 4 | 0 | 0 | 1 | 2 | 1 | 1 | 0 |
| NIST AI RMF 1.0 | A.1 | same | 2 | 1 | 0 | 2 | 1 | 1 | 1 | 0 |
| NIST AI RMF 1.0 | A.2 | same | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NIST AI RMF 1.0 | A.3 | same | 2 | 1 | 0 | 2 | 2 | 0 | 0 | 0 |
| NIST AI RMF 1.0 | A.4 | same | 2 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| NIST AI RMF 1.0 | Q1 | same | 2 | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| NIST AI RMF 1.0 | Q2 | same | 2 | 0 | 0 | 1 | 1 | 0 | 0 | 0 |
| NIST AI RMF 1.0 | Q3 | same | 2 | 1 | 0 | 1 | 2 | 1 | 1 | 0 |
| NIST AI RMF 1.0 | G.1 | same | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total** | | | 38 | 3 | 0 | 9 | 10 | 3 | 3 | 0 |

## All retained sources

The seven [issue annotation sets](2026-11-07-real-source-assurance/README.md) do not assign criterion verdicts. A dash indicates no matching authored determination. Only DTA and NIST supply source-bound eight-criterion reviews. Their two identical review editions count once. Separate regulatory readings use different labels. The EU amendment reading also relies on the original Act. These are shown alongside without treating them as equivalent or adding them to the comparison denominator.

Use the built-in extraction of each retained Markdown source. Verify the full file digest against the annotations, both review editions and the regulatory record where present. Recheck author offsets on the recorded extraction. Source hashes below are abbreviated. The [NIST citation correction](2026-11-18-nist-trace-erratum/README.md) concerns a different historical trace.

| Source | SHA-256 prefix | Review records |
|---|---|---|
| [Australian DTA policy 2.1](../verified/raw/au_dta_policy_v2_1.md) | 3165de723fc2 | [Issue annotations](2026-11-07-real-source-assurance/au_dta_policy_v2_1/completed-review.json) · [Source-bound review](2026-11-07-readable-evidence/au_dta_policy_v2_1/completed-review.json) · [Regulatory reading](2026-11-07/regulatory/au_dta_policy_v2_1.decisions.json) |
| [NIST AI RMF 1.0](../verified/raw/5f667a6f-NIST.AI.1001.md) | 44ac320e6da1 | [Issue annotations](2026-11-07-real-source-assurance/5f667a6f-NIST.AI.1001/completed-review.json) · [Source-bound review](2026-11-07-readable-evidence/5f667a6f-NIST.AI.1001/completed-review.json) |
| [EU amendment 2026/1744](../verified/raw/eu_ai_act_amendment_2026_1744.md) | dfcdbe4c3da4 | [Issue annotations](2026-11-07-real-source-assurance/eu_ai_act_amendment_2026_1744/completed-review.json) · [Regulatory reading](2026-11-07/regulatory/eu_ai_act_amendment_2026_1744.decisions.json) |
| [Original EU Act 2024/1689](../verified/raw/eu_ai_act_2024_1689.md) | 7fb1ae279b63 | [Issue annotations](2026-11-07-real-source-assurance/eu-ai-act-2024-1689/completed-review.json) |
| [OECD recommendation](../verified/raw/51a29205-OECD_Legal_Instruments.md) | f35d85747b59 | [Issue annotations](2026-11-07-real-source-assurance/51a29205-OECD_Legal_Instruments/completed-review.json) |
| [NHS DTAC 2.0](../verified/raw/55eccce3-DTAC_Form_2.0_February_2026.md) | d7272288ce5b | [Issue annotations](2026-11-07-real-source-assurance/55eccce3-DTAC_Form_2.0_February_2026/completed-review.json) |
| [Historical EO 14110](../verified/raw/b0ef43db-202324283.md) | 2cbab055409a | [Issue annotations](2026-11-07-real-source-assurance/b0ef43db-202324283/completed-review.json) |

The tables retain rule labels for diagnosis. Explicit parts count individual matches out of three. Absence of a match says nothing by itself about compliance. These familiar documents cannot provide a blind test or a population accuracy estimate.

### Australian DTA policy 2.1

| Criterion | Rule label | Explicit parts | Source-bound author | Regulatory reading |
|---|---|---:|---|---|
| A.1 | NOT_ESTABLISHED | 0 | NOT_ESTABLISHED | NOT_ESTABLISHED_IN_FULL |
| A.2 | NOT_ESTABLISHED | 0 | NOT_ESTABLISHED | NOT_ESTABLISHED_IN_FULL |
| A.3 | PARTIAL_SUPPORT | 0 | NOT_ESTABLISHED | NOT_ESTABLISHED_IN_FULL |
| A.4 | NOT_ESTABLISHED | 0 | NOT_ESTABLISHED | CONDITIONAL_REQUIREMENT_NOT_ESTABLISHED |
| Q1 | NOT_ESTABLISHED | 0 | NOT_ESTABLISHED | NOT_DEMONSTRATED |
| Q2 | NOT_ESTABLISHED | 0 | PARTIAL_SUPPORT | PARTIAL_SUPPORT |
| Q3 | NOT_ESTABLISHED | 0 | PARTIAL_SUPPORT | PARTIAL_SUPPORT |
| G.1 | NOT_ESTABLISHED | 0 | PARTIAL_SUPPORT | PARTIAL_SUPPORT |

### NIST AI RMF 1.0

| Criterion | Rule label | Explicit parts | Source-bound author | Regulatory reading |
|---|---|---:|---|---|
| A.1 | PARTIAL_SUPPORT | 1 | PARTIAL_SUPPORT | — |
| A.2 | NOT_ESTABLISHED | 0 | NOT_ESTABLISHED | — |
| A.3 | PARTIAL_SUPPORT | 1 | PARTIAL_SUPPORT | — |
| A.4 | NOT_ESTABLISHED | 0 | NOT_ESTABLISHED | — |
| Q1 | NOT_ESTABLISHED | 0 | NOT_ESTABLISHED | — |
| Q2 | PARTIAL_SUPPORT | 0 | PARTIAL_SUPPORT | — |
| Q3 | PARTIAL_SUPPORT | 1 | PARTIAL_SUPPORT | — |
| G.1 | PARTIAL_SUPPORT | 0 | PARTIAL_SUPPORT | — |

### EU amendment 2026/1744

| Criterion | Rule label | Explicit parts | Source-bound author | Regulatory reading |
|---|---|---:|---|---|
| A.1 | PARTIAL_SUPPORT | 0 | — | STRONG_TEXTUAL_SUPPORT_WHERE_APPLICABLE |
| A.2 | NOT_ESTABLISHED | 0 | — | PARTIAL_SUPPORT |
| A.3 | PARTIAL_SUPPORT | 0 | — | STRONG_TEXTUAL_SUPPORT_WHERE_APPLICABLE |
| A.4 | NOT_ESTABLISHED | 0 | — | CONDITIONAL_REQUIREMENT_NOT_ESTABLISHED |
| Q1 | NOT_ESTABLISHED | 0 | — | POSITIVE_CLAUSES_COMPLETE_PACKAGE_NOT_DEMONSTRATED |
| Q2 | PARTIAL_SUPPORT | 1 | — | PARTIAL_SUPPORT |
| Q3 | PARTIAL_SUPPORT | 0 | — | PARTIAL_SUPPORT |
| G.1 | NOT_ESTABLISHED | 0 | — | SUBSTANTIAL_TEXTUAL_SUPPORT_OPERATION_UNASSESSED |

### Original EU Act 2024/1689

| Criterion | Rule label | Explicit parts | Source-bound author | Regulatory reading |
|---|---|---:|---|---|
| A.1 | PARTIAL_SUPPORT | 0 | — | — |
| A.2 | NOT_ESTABLISHED | 0 | — | — |
| A.3 | PARTIAL_SUPPORT | 2 | — | — |
| A.4 | NOT_ESTABLISHED | 0 | — | — |
| Q1 | PARTIAL_SUPPORT | 0 | — | — |
| Q2 | PARTIAL_SUPPORT | 1 | — | — |
| Q3 | PARTIAL_SUPPORT | 1 | — | — |
| G.1 | NOT_ESTABLISHED | 0 | — | — |

### OECD recommendation

| Criterion | Rule label | Explicit parts | Source-bound author | Regulatory reading |
|---|---|---:|---|---|
| A.1 | NOT_ESTABLISHED | 0 | — | — |
| A.2 | NOT_ESTABLISHED | 0 | — | — |
| A.3 | PARTIAL_SUPPORT | 0 | — | — |
| A.4 | NOT_ESTABLISHED | 0 | — | — |
| Q1 | NOT_ESTABLISHED | 0 | — | — |
| Q2 | NOT_ESTABLISHED | 0 | — | — |
| Q3 | PARTIAL_SUPPORT | 0 | — | — |
| G.1 | NOT_ESTABLISHED | 0 | — | — |

### NHS DTAC 2.0

| Criterion | Rule label | Explicit parts | Source-bound author | Regulatory reading |
|---|---|---:|---|---|
| A.1 | NOT_ESTABLISHED | 0 | — | — |
| A.2 | NOT_ESTABLISHED | 0 | — | — |
| A.3 | PARTIAL_SUPPORT | 0 | — | — |
| A.4 | NOT_ESTABLISHED | 0 | — | — |
| Q1 | NOT_ESTABLISHED | 0 | — | — |
| Q2 | PARTIAL_SUPPORT | 0 | — | — |
| Q3 | NOT_ESTABLISHED | 0 | — | — |
| G.1 | NOT_ESTABLISHED | 0 | — | — |

### Historical EO 14110

| Criterion | Rule label | Explicit parts | Source-bound author | Regulatory reading |
|---|---|---:|---|---|
| A.1 | PARTIAL_SUPPORT | 1 | — | — |
| A.2 | NOT_ESTABLISHED | 0 | — | — |
| A.3 | PARTIAL_SUPPORT | 1 | — | — |
| A.4 | NOT_ESTABLISHED | 0 | — | — |
| Q1 | PARTIAL_SUPPORT | 0 | — | — |
| Q2 | PARTIAL_SUPPORT | 1 | — | — |
| Q3 | NOT_ESTABLISHED | 0 | — | — |
| G.1 | NOT_ESTABLISHED | 0 | — | — |
