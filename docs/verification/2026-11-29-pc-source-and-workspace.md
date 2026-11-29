# PC document recovery and private Workspace acceptance

## Reading Word documents and PDF pages

The normal PC installation failed to read the repository's own `LAIF_v1.2.docx`. The optional Word libraries were absent and the last attempted reader treated the binary file as UTF-8. The shipped fix adds a standard-library Word body reader while preserving existing installed backends' priority. It also handles PDF pages without content streams and reopens research dossiers saved by the installed PyPDF2 backend. [Processing PR #172](https://github.com/mick353/LAIF/pull/172)

The ordinary two-file batch processed the original LAIF Word document and the FCA November 2023 complaints scheme PDF, with two successes and zero skips or failures. Both research dossiers reopened against their original file and method. Each contained eight candidate evidence passages. [FCA original](https://www.fca.org.uk/publication/corporate/complaints-scheme-november-2023.pdf)

| Original | Original bytes SHA-256 | Located units | Extracted characters |
|---|---|---|---:|
| LAIF v1.2 Word document | `53e4cb0b14261f8e7385767a938a8aa47639ac3b63a65a3988af3ac5f17aecb8` | 281 of 402 stored body units contained text | 98,917 |
| FCA PDF | `b349168906af0f645e2de8d45275742f2b67bac414fa8ee4134fcd58d0678066` | Text on all 44 physical pages | 70,906 |

The source packets reverified against both originals from released main. The Word output and the existing canonical text export have 14,213 whitespace-delimited tokens aligned in sequence, out of 14,219 and 14,246 tokens respectively. Table separators and spacing account for observed differences. The comparison preserves both source identities. Headers, notes, images, automatic list numbering, rendered column order and legal meaning require separate inspection. [Operator guide](../product/READING_SOURCES.md)

The release tree `8a726bb40883716f89df91ddb1078eb33d4bb46f` was identical to the tested tree, commit `9f478b788015efe1dc552e373eba7630a1fd33c1`. The focused processing suite passed 185 tests. The integrated full local Windows check ran 752 tests, with 750 passes and two symlink skips. The real-world reports regenerated identically twice. Only the toolchain fingerprint changed in the committed real-world JSON. The local receipts are in `.local-evidence/reader-delivery-20261129/native-documents/`.

## Long local scans

On Windows, a scan was terminated during its second model request. A competing process was rejected before inference. On restart, the first committed window was reused and the interrupted window was requested again. In a 120-window fixture the recovery reused 69 complete windows and retried 11 failed and 40 deferred ones. The resulting readings and quotations matched a complete clean run. A second restart invoked zero generations. Reconstruction from a genuine earlier ACT Ombudsman scan also recovered all four windows and their three quotations. The archived replay used local metadata fixtures and the earlier saved interpretations. [Recovery PR #171](https://github.com/mick353/LAIF/pull/171)

The release `d4cecb6e94a4a32c611a36b14f2676ceaf27136c` matched the candidate tree. Its full local check ran 745 tests with 743 passes and two Windows symlink skips. The capture script, process receipt, archived scans and stress results are in `.local-evidence/scan-recovery-20261129/`.

## Live private Workspace v39

Sites reported successful deployment at 19:56:51 Canberra on 29 November. The source revision was `43b0da45c8996e60347a835375300516fcb35f82`, deployment `appgdep_6b0be8c30c3c8191b20cfdae26f1366b`. The existing site remained owner-private. The hosted assessment engine stayed pinned to `cbf6e5d3b6fe5c7e4cd5dd85f18111dd86e507ca`. The site checks saved PC readings locally in the browser tab. Model inference runs on the PC. [Research Workspace](https://laif-research-workspace.mick353.chatgpt.site)

The signed-in production journey opened Reports & export, loaded an original ACT Ombudsman article and its PC reading, showed four of four windows, located a quotation on line 5 and displayed the last window's notification-versus-reasons caution beside lines 47–60. Replacing the source with another file immediately removed the earlier findings. Keyboard verification, filtering, expanding context and clearing the files worked. At a 320 CSS-pixel viewport, measured client width and scroll width were both 305 pixels with the source and hashes expanded.

Both DTA reports downloaded. The automatic report reproduced the source bytes and rendered report, 14 quote spans, 14 receipt files, 19 artifacts and 24 bundle entries. The retained author report passed its applicable header and four entry checks. The checked case downloaded both without its original (four entries) and with its original (five entries). The latter reproduced the full checked case in the PC CLI. No genuine record was modified.

The release also passed 18 Site test scripts, TypeScript, a production build, the pinned assessment runtime and report rendering. Three existing scans and a passage from each replayed under the browser's Python runtime. The local receipts are in `.local-evidence/workspace-pc-reading-20261129/`.

The production outage/retry and same-record conflict journeys were previously exercised and restored on v22/v24. This v39 release ran the persistence regressions. Physical phone, measured desktop zoom, screen-reader operation and first use by an intended user remain open. Browser zoom key attempts produced no measured width or device-pixel-ratio change. [Updated issue #110](https://github.com/mick353/LAIF/issues/110#issuecomment-7253543702)

## Research dossiers that need source review

The dossier now explains why quotations were withheld, shows counts at each review stage and gives a local command to inspect selected lines. The command verifies the original bytes, recorded extractor and saved evidence locations. It reopened earlier reports and ordinary runs on an ACT Ombudsman article, the NHS DTAC Word form and the Australian Government AI policy PDF. The automatic criterion decisions, quotes and status matched in six before-and-after comparisons. [Dossier guidance PR #174](https://github.com/mick353/LAIF/pull/174)

GitHub main and the PC received commit `4c7a06dc8d1f6feb9a30b0abeeca50c24d588e28`, tree `93db82c330d9dd53c08714a8d2b992f27f114ff0`. The exact tree passed 757 of 759 tests with two Windows symlink skips and repeatable report regeneration.

## Optional analytical proposal

The evidence-first PC candidate covers four analytical questions. Its exact integrated build `d6baead62db5f3929e8306964fcad2fc030d5c22` passed 765 of 767 tests, with two Windows symlink skips. The twelve-passage study records a false decision-revision finding, a missed exception to a reasons duty, and one changed actor attribution in a repeat run. Its full FCA scan remained incomplete. Semantic review is open. The separate browser compatibility implementation passed local legacy and candidate receipt tests. [Draft #175](https://github.com/mick353/LAIF/pull/175) · [Sealed study](../research/operative-proficiency-20261129/source-reading-challenge/REPORT.md)

## Private Workspace v40

Deployment completed at 20:43:41 Canberra. Source `ee469dbc8cddfede029e97dbe264f4c495e5fee1`, deployment `appgdep_6b0bf3bc7e7c8191bcd8a4fbd4df6220`, archive SHA-256 `49dff06d858ead1bd7f6eb4b2beaeefe0e80108b67b83143f321017fd4733cc40`. The audience remains one owner with zero external visitors.

The browser explains how to select the PC's exact extracted text for Word/PDF and links to original-file verification. In a signed-in session, the genuine FCA scan displayed 10 of 16 completed windows and four groups of unread lines. Enter on the first unread range selected the failed window, moved focus to its heading and opened context. The open context fit a 320 CSS-pixel viewport with client and scroll widths of 305 pixels. Clearing files disabled verification and removed the reading. TypeScript, eighteen Site test scripts and the production build passed. The v39 report and case download byte checks used the previous UI release. The v40 source diff was limited to the PC-reading component and its CSS, and the same bundle regressions passed. [Open the private reader](https://laif-research-workspace.mick353.chatgpt.site/#pc-reading)
