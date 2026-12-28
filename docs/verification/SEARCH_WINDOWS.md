# What did the browser search add?

28 December 2026 · Private Site v60, source commit b945ceed42ec8986f230f860c2a57d0b1d59e005. Use the [retrieval check](RETRIEVAL_CHECK.md) for the source links, selection procedure and limitations.

The default ranking found 9 of 19 marked targets in its first three passages. The supplementary search recovered all four missed by the entire default candidate list. That union required looking beyond the first three results. It does not establish complete or correct interpretation.

| Search budget | Any overlap | At least half |
|---|---:|---:|
| First three standard passages | 9/19 | 8/19 |
| Standard candidates, any rank | 15/19 | 13/19 |
| Browser first window for each part | 10/19 | 4/19 |
| Browser first three per part | 13/19 | 10/19 |
| Browser first ten per part | 16/19 | 15/19 |
| First three standard plus first three per part | 15/19 | 13/19 |
| Any standard candidate plus first ten per part | 19/19 | 17/19 |

The browser search uses overlapping 72-word windows with a 36-word step and subdivides oversized token sequences. Each of the three component queries can return ten windows. These windows are longer than many standard quotations. Overlap is easier with longer quotations and a larger search budget. A hit can be irrelevant. The test checks raw source locations, before joining nearby results or showing surrounding paragraphs.

The browser worker ran locally in Node using the published WebAssembly encoder and vocabulary, with the normal message handler and local asset reads. The exact input digest and all returned window coordinates were verified. This is a supplemental comparison on already selected documents, after the standard ranking test. The live signed-in browser check used separate DTA and EU records. No user source text was sent to a model service.

## Largest share of one marked interval covered by one result

Values below are fractions rounded to three decimals. The browser columns use the best match across all three parts. Scores are computed before rounding. Each source name corresponds to its retained extract, not necessarily the entire publication.

| Source | Question | Standard 3 | Standard all | Browser 1 | Browser 3 | Browser 10 |
|---|---|---:|---:|---:|---:|---:|
| US OSHRC, Employee Guide to Review Commission Procedures | G.1 | 0.681 | 0.824 | 0.392 | 1.0 | 1.0 |
| US OSHRC, Employee Guide to Review Commission Procedures | Q3 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| US NRC, Decommissioning Process | Q3 | 0.0 | 0.478 | 0.486 | 0.486 | 0.486 |
| UK Regulatory Policy Committee, SaMBA case histories | Q2 | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| US Federal Reserve and OCC, SR 11-7 attachment, Supervisory Guidance on Model Risk Management | A.2 | 0.0 | 1.0 | 0.0 | 0.604 | 0.604 |
| US Federal Reserve and OCC, SR 11-7 attachment, Supervisory Guidance on Model Risk Management | A.4 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| US VA, Choosing a Decision Review Option | G.1 | 0.655 | 0.655 | 0.673 | 1.0 | 1.0 |
| US VA, Choosing a Decision Review Option | Q3 | 1.0 | 1.0 | 0.0 | 0.0 | 1.0 |
| England Department for Education, Advice for parents and guardians on school admission appeals | Q1 | 0.0 | 1.0 | 0.0 | 0.0 | 0.0 |
| England Department for Education, Advice for parents and guardians on school admission appeals | A.1 | 0.663 | 0.663 | 0.0 | 0.0 | 0.529 |
| England Department for Education, Advice for parents and guardians on school admission appeals | G.1 | 0.0 | 1.0 | 0.0 | 0.0 | 0.0 |
| HM Courts & Tribunals Service, Making a claim to an employment tribunal, T420 | Q1 | 0.0 | 0.0 | 0.184 | 0.809 | 1.0 |
| US FAA, AC 25.1329-1C, Approval of Flight Guidance Systems | A.2 | 0.0 | 0.355 | 0.0 | 0.0 | 0.0 |
| US FAA, AC 25.1329-1C, Approval of Flight Guidance Systems | A.3 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 |
| Cannock Chase District Council, Section 33 Procurement Regulations | Q2 | 0.302 | 0.693 | 0.351 | 1.0 | 1.0 |
| Cannock Chase District Council, Section 33 Procurement Regulations | A.3 | 0.0 | 0.0 | 0.4 | 0.4 | 1.0 |
| NOAA National Weather Service, NWSI 10-1601 Verification | A.4 | 0.564 | 0.564 | 0.0 | 1.0 | 1.0 |
| UK Department for Work and Pensions, DMG Chapter 01 Principles of Decision Making and Evidence | A.1 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| UK Department for Work and Pensions, DMG Chapter 01 Principles of Decision Making and Evidence | Q3 | 1.0 | 1.0 | 0.281 | 0.281 | 0.992 |
