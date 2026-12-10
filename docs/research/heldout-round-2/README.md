# Held-out round 2: sealed evaluation packet (annotator 1)

Status: annotator-1 labels sealed on 6 December 2026; blind annotator 2
labelled all 60 rows; the 7 disagreements were adjudicated and the adjudicated
packet sealed on 6 December 2026 ([seal-adjudicated.json](seal-adjudicated.json)).
Not yet scored.

## Purpose

Round 1 was scored once and is now development material
([results](../heldout-round-1-results/README.md)). This round is a fresh
held-out sample for the next scoring run. It uses the same task and pass marks:
for one passage and one LAIF component, a reader decides whether the passage
establishes the function (EXPLICIT), expressly rules it out (CONTRARY), does both
(MIXED) or neither (UNRESOLVED), and quotes evidence. The pass marks from
[pass-marks.json](../../reader-programme/pass-marks.json) are sealed inside
`eval-packet.json`.

This is passage reading only. It does not test retrieval, legal compliance,
organisational practice or model behaviour, and a score on it is not a
certification of any document or reader.

## Builder rule

**No session or person who builds or changes the reader may open the labels in
this folder until the round has been scored.** That covers `packet-source.json`,
`eval-packet.json`, any annotator or adjudication file, and the local
materialized texts. Reader builders may read this README and `seal.json`. Do not
tune prompts, rules or models on these passages, before or after scoring.

Packet digest for scoring with `--expect-packet-sha256`:
`eval_packet_adjudicated_sha256` in [seal-adjudicated.json](seal-adjudicated.json)
(`d2c251192d4b1dcca1fd8d174f7eb2a212d82464a87773b5c141e915599a1c32`). The
annotator-1 packet and its digest in [seal.json](seal.json) are unchanged. The
`README.md` hash in `seal.json` is of this file before the adjudication update.

## Annotation status

- **Annotator 1:** Claude (`claude-annotator-1`), the annotation session, which
  does not build the reader. No reader or model was run on these passages.
- **Annotator 2:** a fresh Claude session (`claude-annotator-2-blind`) labelling
  blind to annotator 1 (decision D6); `annotator-2.jsonl` holds offsets and
  hashes only.
- **Adjudication:** a separate Claude session, delegated by the owner under D6,
  that wrote neither annotation and does not build the reader. No reader or model
  was run on the passages. Pre-adjudication agreement was 53/60 (raw 0.883,
  Cohen's kappa 0.832, from `scripts/laif_reader_eval.py` with an empty
  predictions file). Of the 7 disagreements, 6 were resolved to annotator 1's
  label and 1 to annotator 2's, with no third labels (`adjudication.json`). After
  adjudication the class counts are EXPLICIT 26, CONTRARY 10, MIXED 9,
  UNRESOLVED 15 (H018 moved from MIXED to EXPLICIT; the label count tables below
  are annotator 1's).

These are AI annotations, not independent human annotations. Agreement between
two Claude sessions is same-model agreement, weaker evidence than a cross-model
or human check. An independent human annotator remains desirable before any
external accuracy claim.

**Disclosure.** Annotator 1 had seen the round 1 results, including which kinds
of passage the reader missed, before building this round. The design was fixed
before sources were chosen: about 60 judgments, at least 10 per class, every
component and every domain, jurisdictions round 1 could not reach, and no round 1
sources. Passages were chosen for that coverage, not to target the reader's
known weaknesses. The same shared reading guidelines as round 1 apply
(`annotation_rules` in `packet-source.json` and in the
[annotator brief](../../reader-programme/HELDOUT_R1_ANNOTATOR2.md)).

## Contents

| File | Role |
|---|---|
| `sources.json` | The 36 source pages: title, URL, jurisdiction, domain, document type |
| `retrieve.py` | Live retrieval with packet D's normalization (same script as round 1, including `--keep-changed`) |
| `observed_receipt.json` | Retrieval time, HTTP status, final URL, raw and normalized SHA-256 per page |
| `excluded.json` | Candidates that failed to load, were too short or were already in the repository, and pages loaded but not selected |
| `packet-source.json` | **Labels.** 60 rows with offsets, hashes, evidence spans (`gold`), rationale and strata |
| `materialize_inputs.py` | Recovers `{id, component, text}` JSONL from the snapshots and checks every hash (supports `--allow-source-drift`) |
| `eval-packet.json` | **Labels.** The scorer packet with sealed pass marks and strata |
| `add_strata.py` | Adds domain, jurisdiction and document-type strata to `eval-packet.json` |
| `seal.json` | SHA-256 of every file above, of the materialized inputs, and the UTC seal time |
| `annotator-2.jsonl` | **Labels.** Blind annotator 2, offsets and hashes only |
| `adjudication.json` | **Labels.** Adjudicated label and reason for each of the 7 disagreements |
| `eval-packet-adjudicated.json` | **Labels.** The adjudicated scorer packet, to be used for scoring |
| `seal-adjudicated.json` | Digests, adjudicated rows, resolution counts, AI–AI agreement and seal time |

Annotator 2 and adjudication use
[`../heldout-round-1/combine_labels.py`](../heldout-round-1/combine_labels.py)
with this folder's paths. No publisher text or snapshot is committed;
snapshots and texts stay under `.local-evidence/heldout-round-2/` (the
adjudication session kept them outside the repository, in `$HOME/r2-evidence/`).

## How the packet was built

1. The environment's network was opened to all hosts by the owner on
   6 December 2026, so this round reaches jurisdictions that round 1 could not.
2. Each URL and the first 12 words of every passage were checked against the
   repository with `git grep`. No passage opening matched. Six selected URLs
   appear only in `heldout-round-1/excluded.json`, as pages round 1 could not
   load; their text was never fetched or used before.
3. `retrieve.py --initial` fetched all pages live and wrote the receipt. One
   fetched page that ended up unused was removed from `sources.json` and the
   receipt and is listed in `excluded.json`.
4. Passages were cut as intact excerpts with actor, conditions, exceptions and
   list lead-ins. Offsets are zero-based Unicode code points in the normalized
   text, end exclusive. Evidence spans are relative to the passage.
5. `scripts/laif_reader_eval_import.py packet` converted the packet, then
   `add_strata.py` added strata (before sealing), and `seal.json` was written last.

## Sources

| Source id | Publisher and page | Jurisdiction | Domain | Document type | Rows |
|---|---|---|---|---|---|
| `ca_dadm` | Treasury Board of Canada Secretariat, Directive on Automated Decision-Making | Canada (federal) | AI governance | Government directive | 3 |
| `ca_genai` | Government of Canada, Guide on the use of generative AI | Canada (federal) | AI governance | Government AI guidance | 3 |
| `ico_explain` | ICO, Explaining decisions made with AI: legal framework | UK | AI governance | Regulator guidance | 3 |
| `anthropic_aup` | Anthropic, Usage Policy | Company policy | AI governance | AI developer usage policy | 2 |
| `anthropic_rsp` | Anthropic, updated Responsible Scaling Policy announcement | Company policy | AI governance | AI developer safety framework | 1 |
| `uk_daef` | UK Government, Data and AI Ethics Framework | UK | AI governance | Government AI framework | 1 |
| `ie_sw_appeal` | Social Welfare Appeals Office, How to appeal a decision | Ireland | Public service | Service guide | 4 |
| `ca_ei_recon` | Government of Canada, EI reconsideration | Canada (federal) | Public service | Service guide | 2 |
| `nz_msd_review` | Work and Income, Review of a decision | New Zealand | Public service | Service guide | 1 |
| `uk_visa_admin_review` | GOV.UK, Ask for a visa administrative review | UK | Public service | Service guide | 1 |
| `scot_rft_reasons` | Scottish Government, Right First Time, Q21 giving reasons | Scotland | Public service | Administrative law guidance | 1 |
| `ie_dsp_reasons` | Department of Social Protection, reasons for decisions | Ireland | Public service | Operational guidelines | 1 |
| `nz_bankomb_closing` | Banking Ombudsman Scheme, Closing accounts | New Zealand | Consumer finance | Ombudsman guide | 1 |
| `obsi_ended` | OBSI, Relationship ended | Canada | Consumer finance | Ombudsman approach | 3 |
| `uk_fos_closures` | Financial Ombudsman Service, Bank account closures | UK | Consumer finance | Ombudsman guidance | 1 |
| `uk_fos_help` | Financial Ombudsman Service, Complaints we can help with | UK | Consumer finance | Ombudsman guide | 1 |
| `uk_fca_consumer` | FCA, How to complain | UK | Consumer finance | Regulator consumer guide | 1 |
| `nz_cccfa` | Consumer Protection (MBIE), Credit Contracts and Consumer Finance Act | New Zealand | Consumer finance | Regulator consumer guide | 1 |
| `ie_fspo` | Financial Services and Pensions Ombudsman, How to make a complaint | Ireland | Consumer finance | Ombudsman guide | 2 |
| `nz_hdc` | Health and Disability Commissioner, Code of Rights | New Zealand | Health and care | Statutory code of rights | 2 |
| `ie_hse_consent` | HSE, consent policy (staff guidance) | Ireland | Health and care | Health service policy | 1 |
| `cqc_reg9` | CQC, Regulation 9: person-centred care | England | Health and care | Regulator guidance | 1 |
| `on_po_cancant` | Patient Ombudsman, What we can and can't do | Ontario | Health and care | Ombudsman scope page | 1 |
| `nhse_complaint` | NHS England, Feedback and complaints | England | Health and care | Complaints guidance | 2 |
| `nhsuk_consent` | NHS website, Consent to treatment | England | Health and care | Patient information | 2 |
| `on_esa_term` | Government of Ontario, ESA guide: termination | Ontario | Employment | Statutory guide | 2 |
| `acas_code` | Acas, Code of Practice on disciplinary and grievance procedures | Great Britain | Employment | Statutory code of practice | 2 |
| `ie_unfair` | Citizens Information, Unfair dismissal | Ireland | Employment | Public information service | 4 |
| `nz_dismissal` | Employment New Zealand, Dismissal | New Zealand | Employment | Regulator guide | 1 |
| `ca_unjust` | Government of Canada, Termination of employment | Canada (federal) | Employment | Service guide | 1 |
| `ie_dpc_access` | Data Protection Commission, Right of access | Ireland | Privacy | Regulator guidance | 2 |
| `ico_sar` | ICO, Getting copies of your information (SAR) | UK | Privacy | Regulator guidance | 2 |
| `nz_privacy_commissioner` | Office of the Privacy Commissioner, Our privacy statement | New Zealand | Privacy | Privacy notice | 1 |
| `nz_ipp6` | Office of the Privacy Commissioner, Privacy principle 6 | New Zealand | Privacy | Regulator guidance | 1 |
| `ie_revenue_privacy` | Revenue, Privacy | Ireland | Privacy | Privacy notice | 1 |
| `irs_privacy` | IRS, Privacy policy | US federal | Privacy | Privacy notice | 1 |

Full URLs are in `sources.json`. Jurisdictions: Canada (federal and Ontario),
Ireland, New Zealand, UK, England, Scotland, Great Britain, US federal and
company policies. All sources are in English. Australian Commonwealth pages
still timed out or refused (`excluded.json`).

## Label counts

60 passage–component judgments from 36 sources.

| Class | Count |
|---|---|
| EXPLICIT | 25 |
| CONTRARY | 10 |
| MIXED | 10 |
| UNRESOLVED | 15 |

| Component | EXPLICIT | CONTRARY | MIXED | UNRESOLVED | Total |
|---|---|---|---|---|---|
| A.1.0 explanations of decisions or outputs | 1 | 3 | 3 | 2 | 9 |
| A.1.1 uncertainty and limitations | 2 | 1 | 0 | 1 | 4 |
| A.1.2 access for affected people | 2 | 1 | 4 | 1 | 8 |
| Q1.0 restriction linked to a protected interest | 3 | 1 | 1 | 0 | 5 |
| Q1.1 equally enforceable protection | 1 | 1 | 2 | 1 | 5 |
| Q1.2 remedy when the protection fails | 2 | 2 | 0 | 2 | 6 |
| Q2.0 consideration of the smallest affected actor | 3 | 0 | 0 | 1 | 4 |
| Q2.1 reasoning across comparable actors | 3 | 0 | 0 | 1 | 4 |
| Q2.2 justified exceptions | 4 | 0 | 0 | 2 | 6 |
| Q3.0 revision or withdrawal of decisions | 2 | 1 | 0 | 2 | 5 |
| Q3.1 safe decommissioning | 1 | 0 | 0 | 1 | 2 |
| Q3.2 justification and authority for irreversible action | 1 | 0 | 0 | 1 | 2 |

| Domain | EXPLICIT | CONTRARY | MIXED | UNRESOLVED | Total |
|---|---|---|---|---|---|
| AI governance | 6 | 1 | 2 | 4 | 13 |
| Public-service decisions and appeals | 5 | 0 | 1 | 4 | 10 |
| Consumer finance and complaints | 4 | 3 | 1 | 2 | 10 |
| Health and care governance | 5 | 2 | 1 | 1 | 9 |
| Employment and workplace | 3 | 3 | 2 | 2 | 10 |
| Privacy notices | 2 | 1 | 3 | 2 | 8 |

Q3.1 and Q3.2 have only two rows each, because few official pages address
safe decommissioning or irreversible action directly. Their per-component
results will be very uncertain. Two passages are each judged against two
components, and two more overlap a passage used for another component.
