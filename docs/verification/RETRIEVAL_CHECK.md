# Can LAIF find a passage on unfamiliar material?

28 December 2026. An independent AI session selected 11 English public documents or substantial extracts (41,265 words), marked 19 targets across eight questions, and sealed their offsets before retrieval. No reader qualification cases were used. The sampler had the questions. It did not see the candidate algorithms or results. No human adjudication. The sources are purposive and clustered, and the selection may omit other valid evidence. This measures retrieval against chosen passages only.

| Search | First | First three | Any candidate | First, half | First three, half | Any candidate, half |
|---|---:|---:|---:|---:|---:|---:|
| Initial | 2/19 | 6/19 | 13/19 | 2/19 | 6/19 | 11/19 |
| Extra vocabulary, experimental | 2/19 | 7/19 | 16/19 | 2/19 | 6/19 | 14/19 |
| Component ranking | 5/19 | 9/19 | 15/19 | 5/19 | 8/19 | 13/19 |

A hit requires shared alphanumeric text at the marked location. Half requires a single hit covering at least half of one accepted interval. No pooling of partial matches. A hit may still be irrelevant or misinterpreted. Selection between variants used these results. This is now development material.

The new search gives component queries a chance to surface different leads before backfilling from the broader question. It recognises two different five-character word prefixes within one clause. Shorter words retain their entire spelling. Prefixes can conflate unrelated words. Examples, definitions and captions can matter even when downranked. The additional vocabulary experiment was set aside. None of these systems authorises an automatic verdict.

| Source | Words | Targets |
|---|---:|---|
| [US OSHRC, Employee Guide to Review Commission Procedures](https://www.oshrc.gov/employee-guide-to-review-commission-procedures/) | 4862 | G.1, Q3 |
| [US NRC, Decommissioning Process](https://www.nrc.gov/facilities-safety/decommissioning/process) | 4121 | Q3 |
| [UK Regulatory Policy Committee, SaMBA case histories](https://assets.publishing.service.gov.uk/media/5d67a8c240f0b607c23ad897/RPC_Small_and_Micro_Business_Assessment__SaMBA___August_2019.pdf) | 2462 | Q2 |
| [US Federal Reserve and OCC, SR 11-7 attachment, Supervisory Guidance on Model Risk Management](https://www.federalreserve.gov/boarddocs/srletters/2011/sr1107a1.pdf) | 3920 | A.2, A.4 |
| [US VA, Choosing a Decision Review Option](https://www.va.gov/resources/choosing-a-decision-review-option/) | 1420 | G.1, Q3 |
| [England Department for Education, Advice for parents and guardians on school admission appeals](https://www.gov.uk/government/publications/admission-appeals-for-school-places/advice-for-parents-and-guardians-on-school-admission-appeals) | 4314 | Q1, A.1, G.1 |
| [HM Courts & Tribunals Service, Making a claim to an employment tribunal, T420](https://www.gov.uk/government/publications/making-a-claim-to-an-employment-tribunal-t420/making-a-claim-to-an-employment-tribunal-t420) | 2786 | Q1 |
| [US FAA, AC 25.1329-1C, Approval of Flight Guidance Systems](https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_25_1329-1C.pdf) | 7922 | A.2, A.3 |
| [Cannock Chase District Council, Section 33 Procurement Regulations](https://www.cannockchasedc.gov.uk/sites/default/files/document-library/Part%204%20-%20Section%2033%20-%20Procurement%20Regulations.pdf) | 3921 | Q2, A.3 |
| [NOAA National Weather Service, NWSI 10-1601 Verification](https://www.weather.gov/media/directives/010_pdfs_archived/pd01016001e.pdf) | 2288 | A.4 |
| [UK Department for Work and Pensions, DMG Chapter 01 Principles of Decision Making and Evidence](https://assets.publishing.service.gov.uk/media/68e8e657cf65bd04bad76752/dmg-v-1-ch-01.pdf) | 3249 | A.1, Q3 |

## Misses

- hit at 1 missed reactors Q3, burden Q2, bank A.2, bank A.4, school A.1, school G.1, school Q1, justice Q1, flight A.2, flight A.3, procure A.3, procure Q2, decision A.1, decision Q3.
- hit at 3 missed reactors Q3, burden Q2, bank A.2, bank A.4, school G.1, school Q1, justice Q1, flight A.2, flight A.3, procure A.3.
- candidate recall missed bank A.4, justice Q1, flight A.3, procure A.3.

The private manifest SHA-256 is aa42b207bbbf108df984a12d14b72666134128187f7c88f9fefe2bf0f667e7e6. The private runner verifies source, input and target hashes. It was run from the worktree with the path to each retrieval implementation. The release version retains a broad fallback where no specific result qualified. Replaying the full check after that adjustment gave the same aggregate results. These tests cover the default text search. Optional browser meaning search and Swift decision accuracy are separate measurements.
