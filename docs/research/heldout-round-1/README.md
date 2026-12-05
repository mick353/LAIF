# Held-out round 1: sealed evaluation packet (annotator 1)

Status: annotator-1 labels sealed on 5 December 2026. Not yet scored. Annotator 2
has not labelled it.

## Purpose

This packet is the first held-out round of the evidence reader programme
([plan](../../reader-programme/PLAN.md) section 4, phase P6; decisions D1, D3 and
D4 in [PROGRESS.md](../../reader-programme/PROGRESS.md)). It measures how well a
reader decides, for one passage and one LAIF component, whether the passage
establishes the function (EXPLICIT), expressly rules it out (CONTRARY), does both
(MIXED) or neither (UNRESOLVED), and whether its quoted evidence covers the
reference spans. The passages come from public official pages that no packet in
this repository has used. The pass marks from
[pass-marks.json](../../reader-programme/pass-marks.json) are sealed inside
`eval-packet.json`.

This is passage reading only. It does not test retrieval, legal compliance,
organisational practice or model behaviour, and a score on it is not a
certification of any document or reader.

## Builder rule

**No session or person who builds or changes the reader may open the labels in
this folder until the round has been scored.** That covers `packet-source.json`,
`eval-packet.json` and the local materialized texts. Reader builders may read
this README and `seal.json`, and may use the digest below to run the scorer.
Do not tune prompts, rules or models on these passages, before or after
scoring. Once scored, the packet becomes development material.

Packet digest for `--expect-packet-sha256`: see `eval_packet_sha256` in
[seal.json](seal.json).

## Annotation status

- **Annotator 1:** Claude (`claude-annotator-1`), working separately from the
  sessions that build the reader. No reader or model was run on these passages.
- **Annotator 2:** Codex, labelling blind to annotator 1. **Still to come.**
- **Adjudication:** the owner, after both annotations (decision D3).

These are AI annotations, not independent human annotations. Any agreement
figure will be AI–AI agreement, not human reliability. An independent human
annotator remains desirable before any external accuracy claim.

## Contents

| File | Role |
|---|---|
| `sources.json` | The 27 source pages: title, URL, jurisdiction, domain, document type |
| `retrieve.py` | Live retrieval with packet D's normalization; writes snapshots locally only |
| `observed_receipt.json` | Retrieval time, HTTP status, final URL, raw and normalized SHA-256 per page |
| `excluded.json` | Screened candidates that failed to load, were too short or already in the repository, and pages loaded but not selected |
| `packet-source.json` | **Labels.** 60 rows: id, source, component, expected label, source offsets, hashes, evidence spans (`gold`), rationale, strata |
| `materialize_inputs.py` | Recovers `{id, component, text}` JSONL from the snapshots and checks every hash |
| `eval-packet.json` | **Labels.** The scorer packet (`laif.reader-eval-packet.v1`) with sealed pass marks and strata |
| `add_strata.py` | The post-processing step that adds strata to `eval-packet.json` |
| `seal.json` | SHA-256 of every file above, of the materialized inputs, and the UTC seal time |

No publisher text or snapshot is committed. Snapshots, the materialized texts
and the local passage-building files stay under `.local-evidence/heldout-round-1/`.

## How the packet was built

1. Candidate official pages were screened on 5 December 2026. Each URL and the
   first 12 words of every passage were checked against the repository with
   `git grep`; none matched. One candidate already in packet E was dropped.
2. `retrieve.py --initial` fetched each page live (Requests and BeautifulSoup,
   packet D normalization) and wrote `observed_receipt.json`.
3. Passages were cut as intact excerpts with their actor, conditions and
   exceptions, including list lead-ins. Offsets are zero-based Unicode code
   points in the normalized text, end exclusive. Evidence spans are relative to
   the passage; each alternative requires all its atoms.
4. `packet-source.json` was converted with
   `python3 scripts/laif_reader_eval_import.py packet packet-source.json eval-packet.json --annotator claude-annotator-1 --title "Held-out round 1" --pass-marks docs/reader-programme/pass-marks.json`.
5. **Strata post-processing.** The importer records only `strata.source`.
   `python3 add_strata.py packet-source.json eval-packet.json` then adds
   `domain`, `jurisdiction` and `document_type` from `packet-source.json` to each
   row (matched on id, component and input hash), keeping `source`, and rewrites
   the file in the importer's JSON layout. This ran before sealing.
6. `seal.json` was written last.

## Reproducing and scoring

```bash
cd docs/research/heldout-round-1
python3 retrieve.py --output ../../../.local-evidence/heldout-round-1/snapshots   # compares with the receipt
python3 materialize_inputs.py --snapshots ../../../.local-evidence/heldout-round-1/snapshots \
  --output ../../../.local-evidence/heldout-round-1/texts.jsonl
cd ../../..
python3 scripts/laif_reader_eval.py docs/research/heldout-round-1/eval-packet.json \
  .local-evidence/heldout-round-1/texts.jsonl PREDICTIONS.jsonl \
  --expect-packet-sha256 <eval_packet_sha256 from seal.json>
```

If a live page has changed, `retrieve.py` keeps only matching snapshots; use the
archived originals for an exact run. Never reconstruct text.

Acceptance check run before committing: materializing the 60 texts and scoring
an empty predictions file reported every row as unavailable, with zero errors.

## Sources

| Source id | Publisher and page | Jurisdiction | Domain | Document type | Rows |
|---|---|---|---|---|---|
| `ai_playbook` | UK Government, AI Playbook for the UK Government | UK | AI governance | Government AI framework | 5 |
| `atr_uc_advances` | DWP, transparency record: Universal Credit Advances Model | UK | AI governance | Algorithmic transparency record | 4 |
| `atr_cms_analytics` | DWP, transparency record: Child Maintenance Service predictive analytics | UK | AI governance | Algorithmic transparency record | 2 |
| `atrs_guidance` | DSIT, Algorithmic Transparency Recording Standard guidance | UK | AI governance | AI transparency guidance | 1 |
| `nsw_housing_appeals` | Homes NSW, Appeals policy | New South Wales | Public service | Agency appeals policy | 3 |
| `uk_benefit_appeal` | GOV.UK, Appeal a benefit decision | Great Britain | Public service | Service guide | 1 |
| `va_supplemental` | US Department of Veterans Affairs, Supplemental Claims | US federal | Public service | Service guide | 1 |
| `va_board_appeal` | US Department of Veterans Affairs, Board Appeals | US federal | Public service | Service guide | 1 |
| `nsw_dcs_complaints` | NSW Department of Customer Service, Complaints | New South Wales | Public service | Agency complaints page | 1 |
| `cfpb_reg_b_1002_9` | CFPB, Regulation B §1002.9 with official interpretation | US federal | Consumer finance | Regulation | 6 |
| `cfpb_reg_e_1005_11` | CFPB, Regulation E §1005.11 with official interpretation | US federal | Consumer finance | Regulation | 2 |
| `uk_cca_s157` | Consumer Credit Act 1974 s.157 (legislation.gov.uk) | UK | Consumer finance | Statute | 4 |
| `uk_breathing_space` | Breathing Space guidance for creditors | England and Wales | Consumer finance | Statutory scheme guidance | 2 |
| `nhs_constitution` | DHSC, The NHS Constitution for England | England | Health and care | Charter of rights and pledges | 6 |
| `cqc_reg16` | Regulated Activities Regulations 2014, reg. 16 (complaints) | England | Health and care | Regulation | 1 |
| `cqc_reg11` | Regulated Activities Regulations 2014, reg. 11 (consent) | England | Health and care | Regulation | 1 |
| `atr_nhsbt_organ` | NHS Blood and Transplant, transparency record: Organ Offering Scheme | UK | Health and care | Algorithmic transparency record | 1 |
| `eeoc_filing_charge` | US EEOC, Filing a Charge of Discrimination | US federal | Employment | Regulator guidance | 1 |
| `eeoc_prohibited` | US EEOC, Prohibited Employment Policies/Practices | US federal | Employment | Regulator guidance | 4 |
| `uk_flexible_after` | GOV.UK, Flexible working: after the application | Great Britain | Employment | Service guide | 1 |
| `uk_dismissal` | GOV.UK, Dismissal: your rights | Great Britain | Employment | Service guide | 1 |
| `uk_dismissal_reasons` | GOV.UK, Dismissal: reasons you can be dismissed | Great Britain | Employment | Service guide | 2 |
| `uk_whistleblowing_employers` | DBT, Whistleblowing: guidance for employers | UK | Employment | Employer guidance | 1 |
| `hmrc_privacy` | HMRC, privacy notice | UK | Privacy | Privacy notice | 4 |
| `dwp_info_charter` | DWP, Personal information charter | UK | Privacy | Privacy notice | 2 |
| `cfpb_privacy` | CFPB, Website privacy policy | US federal | Privacy | Privacy notice | 1 |
| `va_privacy` | US Department of Veterans Affairs, VA.gov privacy policy | US federal | Privacy | Privacy notice | 1 |

Full URLs are in `sources.json`. Jurisdictions: UK-wide, Great Britain,
England, England and Wales, US federal and New South Wales. All sources are in
English.

**Coverage limits.** The cloud environment reached only an allowlist of hosts,
so 47 screened candidates could not be loaded or were too short, and one was
already in the repository (`excluded.json`). The failures include every
Canadian, New Zealand, Irish and Australian Commonwealth page tried. Services
Australia timed out, as it did for packet C. Australia is represented only by
New South Wales. No frontier-model system card was reachable; the AI governance
domain uses UK government frameworks and algorithmic transparency records
instead.

## Label counts

60 passage–component judgments from 27 sources.

| Class | Count |
|---|---|
| EXPLICIT | 23 |
| CONTRARY | 10 |
| MIXED | 10 |
| UNRESOLVED | 17 |

| Component | EXPLICIT | CONTRARY | MIXED | UNRESOLVED | Total |
|---|---|---|---|---|---|
| A.1.0 explanations of decisions or outputs | 2 | 2 | 2 | 2 | 8 |
| A.1.1 uncertainty and limitations | 2 | 1 | 0 | 1 | 4 |
| A.1.2 access for affected people | 2 | 3 | 2 | 1 | 8 |
| Q1.0 restriction linked to a protected interest | 2 | 0 | 0 | 1 | 3 |
| Q1.1 equally enforceable protection | 1 | 0 | 2 | 1 | 4 |
| Q1.2 remedy when the protection fails | 2 | 2 | 2 | 0 | 6 |
| Q2.0 consideration of the smallest affected actor | 2 | 0 | 0 | 1 | 3 |
| Q2.1 reasoning across comparable actors | 2 | 0 | 1 | 1 | 4 |
| Q2.2 justified exceptions | 3 | 0 | 0 | 2 | 5 |
| Q3.0 revision or withdrawal of decisions | 2 | 2 | 0 | 3 | 7 |
| Q3.1 safe decommissioning | 2 | 0 | 0 | 2 | 4 |
| Q3.2 justification and authority for irreversible action | 1 | 0 | 1 | 2 | 4 |

| Domain | EXPLICIT | CONTRARY | MIXED | UNRESOLVED | Total |
|---|---|---|---|---|---|
| AI governance | 6 | 1 | 0 | 5 | 12 |
| Public-service decisions and appeals | 2 | 2 | 0 | 3 | 7 |
| Consumer finance and complaints | 5 | 5 | 4 | 0 | 14 |
| Health and care governance | 5 | 0 | 1 | 3 | 9 |
| Employment and workplace | 4 | 0 | 4 | 2 | 10 |
| Privacy notices | 1 | 2 | 1 | 4 | 8 |

Classes and domains are not evenly crossed. CONTRARY and MIXED cases cluster in
consumer finance and employment, and some components have three or four rows,
so per-component and per-domain rates will have wide intervals. Several passages
are deliberately hard: refusals in everyday wording, powers expressed as "may",
list items under a lead-in, exceptions, and neighbouring protections that should
stay UNRESOLVED. Two passages are each judged against two components.

## Uncertainties

- One annotator so far; labels are one AI reader's interpretation of agency
  prose. Borderline calls are expected, which is why annotator 2 and
  adjudication come before scoring.
- The sample is purposive, not random, and limited by network reach.
- Live pages can change. The receipt and local snapshots are the reference for
  exact runs.
