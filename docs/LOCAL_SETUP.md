# Local repository setup and Python guide

This guide is for people who clone LAIF and run it on their own computer. For the browser workspace, use [Getting started on the Site](GETTING_STARTED.md). None of these commands is required for Site use.

## Before you start

Install Git and Python 3, then open a terminal:

```bash
git clone https://github.com/mick353/LAIF.git
cd LAIF
```

The local toolkit supports specialist and batch work. Keep private inputs and
outputs out of public GitHub. Site and local records do not automatically synchronise.

The Site has its own source catalogue, pinned assessment runtime and live
acceptance checks. Browser save, reload, PDF, phone and accessibility checks
remain in the [product and Site readiness programme](product/PRODUCT_READINESS_2026-11.md).
A local report is not a live Site result.

## Guided local start

From the repository root, run `python3 scripts/laif_start.py` (or
`py -3 -X utf8 scripts/laif_start.py` on Windows). The guide starts with the
synthetic policy when no source is supplied. Choose **evidence** to inspect
source passages and open questions, or **internal** for an interpretive
diagnostic that needs expert review. It displays the source hash, extractor,
character count, extraction confidence, warnings and a short opening passage
before asking whether to save a report.

```bash
python3 scripts/laif_start.py --inspect-only
python3 scripts/laif_start.py /path/to/authorised-policy.md --task evidence --scope unknown
python3 scripts/laif_start.py /path/to/authorised-policy.md --task evidence --review-now
python3 scripts/laif_start.py /path/to/authorised-policy.md --task internal
```

The guide prints the first report to open and the next review action. It saves
each task in its own ignored folder under `laif_outputs/guided/`. If the chosen
output folder contains any files or subfolders, choose a new `--output-dir`:
the guide stops before replacing even a partial earlier run. For a
non-interactive first run, add `--yes` after reviewing the chosen source and
task. `--hide-excerpt` keeps the opening passage out of terminal output.

Read a saved evidence run in this order: **source and extraction status**,
**exact candidate passages**, **provisional eight-criterion documentary
judgments**, **your passage dispositions**, then **remaining evidence and
next action**. The rules assess explicit wording only. `NOT_ESTABLISHED` means
the scan did not find enough explicit wording for that check; it does not prove
that a safeguard is absent or a law was breached. A positive label does not
show the described control is operating. The candidate review records whether
a passage is useful, irrelevant, needs evidence or is outside scope; it does
not fill the separate attributed substantive criterion review.

Supported types are `.txt`, `.md`, `.markdown`, `.docx` and `.pdf`. Word and PDF
need the optional local packages described below. Image-only PDFs need a
separate authorised OCR process. The preview does not establish authoritative
origin, complete coverage or legal applicability; inspect the original source.
The direct commands below remain available for detailed options and review
import.

After saving an evidence report, the interactive guide offers to review its
candidate passages immediately. `--review-now` enters that review directly
after report generation; `--analyst "Your name or ID"` supplies the required
self-reported attribution. Each explicit decision and note is saved as it is
made. The guide prints an exact resume command using the new Evidence JSON and
the original source. Run that command to continue; running the guide again
against the same output folder stops to protect all generated and authored
files. `--yes` skips the report-save prompt but enters review only when
`--review-now` is also supplied. Use `--analyst` only when review will start;
the guide rejects an attribution that would otherwise be ignored. If input
ends at the review offer after report generation, the report remains saved and
the printed resume command starts review later. If input ends during review,
only completed passage decisions remain saved; resume from the same dossier
without rerunning the guide into its nonempty output folder.

### Ask for a local second reading of one passage

Choose a particular question and a short passage when the automatic report misses an apparent duty, denial or exception. For example, `A.1.0` asks whether the text explains a decision, `A.1.2` asks whether affected people can obtain an explanation, and `Q3.0` asks whether the decision can actually be revised or withdrawn. The last component digit is zero-based. The full set of 24 component names is available with `--list-components` in the review command below.

The local reader uses llama.cpp's `llama-server` on this PC. Check that the server is ready and lists the intended model before opening your document.

```powershell
Invoke-RestMethod http://127.0.0.1:8080/health
(Invoke-RestMethod http://127.0.0.1:8080/v1/models).data | Select-Object id
```

The default workstation model is `qwen4-35b-a3b-laif-isolated` with low thinking, served by the local LAIF router on port 8080. An explicit `--local-effort` overrides that setting. To choose another installed model, use `--model` followed by its exact listed ID. The Ollama route requires an explicit model. The reader sends the passage over loopback. Choose a UTF-8 text or Markdown passage of up to 4,600 UTF-8 bytes. Line numbers start at one. Include the participants, governing rule and exceptions.

```powershell
py -3 -X utf8 scripts/laif_review_local_reading.py --list-components
py -3 -X utf8 scripts/laif_local_read.py policy.txt --start-line 8 --end-line 14 --component Q3.0 --output reading.json
py -3 -X utf8 scripts/laif_review_local_reading.py reading.json policy.txt
```

To open the reading alongside an existing research assessment, add `--dossier YOUR_RUN.research_data.json` to the last command. The review command rechecks both document hashes and each quotation against the original source. It shows the dossier's whole-criterion result and the second reader's passage-specific opinion. It withholds the opinion when the dossier's quotation gate is closed. Reviewing a saved reading works offline without a running model.

If the selected text is a list item or incorporates another provision, the
experimental PC option `--reading-profile operative-evidence` reads the item
with its governing introduction and verified references in the same document.
Give it the original file and the line range you want to investigate. A file
containing only the copied excerpt can leave the reader without that context.

```powershell
py -3 -X utf8 scripts/laif_local_read.py policy.md --start-line 12 --end-line 12 --component Q3.0 --model YOUR_INSTALLED_TAG --reading-profile operative-evidence --records calls.jsonl --output passage.json
py -3 -X utf8 scripts/laif_review_local_reading.py passage.json policy.md
```

The review shows the original governing words, the incorporated provisions
and their line numbers. Check that the actor, recipient and object in those
lines match the finding. A missing, ambiguous or oversized reference can
produce `REVIEW` and identify the source that needs checking. External
documents require separate inspection. Use `--selection-only` to compare
the reading of the excerpt alone. This option is under development and its
firm answers still require checking.

When a passage incorporates wording from “this section”, the offline review
can show the enclosing section, its extracted line range and related text.
A long section opens by line range. If the source outline gives no clear
section boundary, or the wording depends on “the preceding subsection” or
“that paragraph”, the review identifies the reference for you to check in the
original. This context accompanies the saved opinion for your review.

For a printed citation such as `§ 12.8(a)(1)`, the review gives its exact
character range and lists matching section-heading lines in the current file.
Check the instrument, edition and subsection at that location. Multiple
matches are flagged. A missing heading can mean the extract lost its outline
or that the provision belongs to a separate publication.

An express protection, an express denial, both directions, and unresolved wording are distinct outcomes. A missing, changed or ambiguous quotation rejects the proposed reading. Even an exact quotation can support the wrong interpretation. Read the surrounding clauses and compare the named actor, recipient, action and exceptions before using the opinion. The model explanation is provisional. Scores, authored reviews and Site records are separate. The packet tests reported for this feature cover selected subjects only.

The JSON records the original and extracted source hashes, passage and quotation offsets, model digest, prompt and request hashes, runtime and generation options. New output needs a new filename. Use `--base-url` for a different loopback endpoint. The server operator sets the context capacity and hardware offload when starting llama-server. The method sends the selected passage to the local runtime, so local disk and server logging settings apply.

When a selected list item depends on an earlier introduction, the offline
review shows the original introduction and its line number. It also shows
uniquely identifiable references such as “section 4(2) of this act” and flags
missing or ambiguous internal targets. These lines help you check the actor,
power and exceptions. The opinion comes from the passage originally submitted.
External instruments and unmarked structure require a separate source check.

#### Other local model servers, saved readings and replay

The default endpoint is `http://127.0.0.1:8080/v1`. The workstation model has a pinned SHA-256 for its text weights:
`2bb22714289826d7b9e0ba376c3ce47d08bce39abe598745857c44d88c09bdbf`.
LAIF obtains the selected model's GGUF path from the server, hashes the local
file and compares it with the pin. A missing path, mismatched hash or
insufficient context stops a pinned run. The historical Ollama manifest
digest identifies a different object. Use the GGUF hash with
`--weights-sha256` for another pinned model. An unpinned model name alone
gives weaker evidence of identity. The saved reading identifies its basis.

The workstation reader runs with thinking off by default. Use `--local-effort on`
to request Qwen's thinking mode. A named level (`low`, `medium` or `high`)
requires explicit support from the loaded model's template. Recheck any
comparison that changes this setting or the available context.

Add `--records readings.jsonl` to save every model answer as a sealed record.
`--backend replay --records readings.jsonl` rebuilds the same reading from those
records with no model and no network. It is refused if a record was edited or
the request differs in any way. The output's `method` block names the backend
and how the model identity was established.

The standard reader is the default. An opt-in `--reading-profile directed` applies a fixed order of checks: express denial first, then grant, then mixed only for the same object, then unresolved. It was written after the first real-model benchmark, in which the standard reader missed plain refusals and powers. It remains under evaluation. Both commands accept `--reading-profile scope-focused` for an alternate reading that gives more detailed instructions on explanations, access to reasons and revision powers. On an eleven-passage test, the extra instructions corrected one case and lost two previously correct judgments. Select the profile deliberately, and check its quoted evidence. Both use the same local model and source safeguards.

`--reading-profile checked-verified-provisions` searches for both operative directions in a passage and verifies separately numbered exceptions against the same function. It is available for local passage reads, scans and document runs. The receipt seals the model calls for offline verification. Treat its readings as provisional and inspect their quotations and conditions. See the [35B diagnostic and its limitations](reader-programme/QWEN4_REPLACEMENT.md#same-model-verification-diagnostic).

For experimental local use, add `--reading-profile checked-rule-branches` to a passage, scan or document run with the local server. The standard profile remains the default. Use a new reading folder for each protocol or code revision. Keep existing receipts and their original checkout for replay. Several model calls can be needed per window.

In a scan review, read the quoted operation with its linked conditions and scope. The bracketed character range identifies the operation in the extracted text, starting at zero and ending just before the second number. A review flag means the reading needs a decision. A completed document scan measures how much text the reader processed. Check the original provisions before relying on its interpretation.

#### Use the 35B model on one passage

The optional `sentences` profile asks which numbered passages grant the selected protection and which expressly rule it out. LAIF copies the cited text from the source and records its line and character offsets. Use an existing UTF-8 source file and a new output directory. This example selects lines 8 through 14.

```powershell
$run = New-Item -ItemType Directory -ErrorAction Stop -Path (Join-Path 'Z:\LAIF\.local-evidence' ('passage-35b-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')))
py -3.11 -B -X utf8 scripts/laif_local_read.py policy.txt --start-line 8 --end-line 14 --component Q3.0 --reading-profile sentences --model qwen4-35b-a3b --weights-sha256 daea797ee6a0390bb39e5326cc8655400d2adaff038a9ef663991723546af1f5 --records "$run/answers.jsonl" --output "$run/reading.json"
(Get-Content "$run/reading.json" -Raw -Encoding utf8 | ConvertFrom-Json).reading
```

The receipt gives a provisional label, both explanations and the selected quotations. A `REVIEW` label includes the reason the selection requires a person to check it. To verify a numbered reading offline, replay both saved answers with the same original file, component and line range:

```powershell
py -3.11 -B -X utf8 scripts/laif_local_read.py policy.txt --start-line 8 --end-line 14 --component Q3.0 --reading-profile sentences --backend replay --records "$run/answers.jsonl" --output "$run/replay.json"
```

### Scan a whole document for one question

New scans can read a document stored as one long paragraph or one flattened
line. The scanner divides long lines at sentence endings or spaces within
the model's input budget. It retains the original character positions for
every piece. It flags damaged text and uninterrupted tokens too large for
one window. The offline review lists the exact unread ranges and can show
each piece alongside its original line number. Check adjacent pieces when
an exception or condition could qualify a finding. A saved plan retains its
original windowing rules. Use `--whole-lines` for a new scan that needs the
older layout.

The local scanner starts at the first extracted line and works through the document in order. Choose a component from the list above. Each reading names its line range and retrieves evidence quoted directly from that window. Where space permits, neighbouring windows share one line of context. A long-range exception or an authority defined elsewhere may fall outside an individual window.

    py -3 -X utf8 scripts/laif_scan_local_readings.py policy.md --component Q3.0 --output scan.json
    py -3 -X utf8 scripts/laif_review_local_scan.py scan.json policy.md
    py -3 -X utf8 scripts/laif_review_local_scan.py scan.json policy.md --window 2

Both offline review commands may show a specific question beside a verified quotation. For example, they ask who can actually change a completed decision when the quotation describes filing a request, or what is being withheld when a quotation cited as an exception to giving reasons only names confidential material. The questions do not affirm or withdraw the saved reading. Read the surrounding source even when no question appears.

The offline command shows coverage, proposed readings, and precise evidence locations. Use a window number to inspect the surrounding source. Check especially whether someone can reverse a decision themselves, or can only ask another body to reconsider, and whether the person affected is promised reasons or simply notice of a result.

An uninterrupted scan processes every suitable window. For a short trial, use `--max-windows 2`. The JSON explicitly identifies deferred or unread ranges. A line longer than the byte budget stays intact and is marked for review. A failed model call leaves a record for its window and the scan continues. No overall document score is inferred from window labels. Exit code 0 means all planned windows returned grounded readings, 1 means a partial or withheld report was saved, and 2 means the command could not accept the request or publish the file. Use a new output path for another run.

The scan accepts the same `--backend server --base-url ...`, `--weights-sha256` and `--records` options as the single-passage reader. A scan saved with `--records` can be rebuilt with `--backend replay --records FILE` and no model. The offline scan review checks backend readings in the same way.

### Turn a finished scan into a coverage record

```powershell
py -3 -X utf8 scripts/laif_coverage_record.py scan.json policy.txt --markdown
```

The command first re-verifies the scan against the original file, offline.
It then reports how much of the text was read, what each window concluded and
why, the verified quotations, and one provisional outcome:

- `STATED` or `EXPRESSLY_WITHHELD`: verified quotations point one way.
- `QUALIFIED_NEEDS_REVIEW`: verified quotations point both ways.
- `NOT_STATED_IN_DOCUMENT`: the whole text was read and nothing stated or
  withheld the component.
- `INCOMPLETE`: some text was not read, so "not stated" cannot be concluded.

"Not stated" describes this document's text only. It is not a finding that a
protection is absent in practice, nor a breach. The outcome is a rule over
model readings, kept separate from LAIF scores and authored reasoning.

To see all 24 questions for one document, scan each component you need, then
run the following:

```powershell
py -3 -X utf8 scripts/laif_coverage_summary.py policy.txt scan-A.1.0.json scan-A.1.2.json --markdown
```

Every scan is re-verified. A component with no scan is shown as `NOT_SCANNED`,
never as answered.

### Continue an interrupted or partial scan

For a long run, add a checkpoint when you start. Each grounded window is committed to local storage as soon as it completes.

    py -3 -X utf8 scripts/laif_scan_local_readings.py policy.md --component Q3.0 --checkpoint policy-progress.sqlite --output scan.json

After the process stops unexpectedly, rerun the same command. If it already published a partial result, choose a new output filename to preserve the earlier report. The scanner verifies source bytes, extraction, window plan, reader code, prompt, model digest, runtime version and generation settings before it reuses work. A call interrupted before its receipt was committed runs again. Only one process can use the same checkpoint at a time. The operating system releases that lock when the process exits.

A saved partial JSON report also works as a starting point. This command continues a previous two-window trial.

    py -3 -X utf8 scripts/laif_scan_local_readings.py policy.md --component Q3.0 --resume-from trial.json --checkpoint policy-progress.sqlite --output completed.json

Use the same source, component, window size, model, reading profile and GPU settings. Omit the earlier `--max-windows` cap, or raise it. The cap counts eligible windows in the whole scan, including reused ones. A previous wrapper version can supply a receipt when its source, plan, reader, settings and reconstructed model request all verify. The previous report stays intact. Failed windows are attempted again. Saved whole-line plans continue to identify long lines they withheld. New scans identify the exact character ranges that remain unread.

The terminal shows window and line progress, including reused readings. Pass `--progress` to show progress for an ordinary scan in a non-interactive terminal. Recovery reports include the IDs reused from each source and those requested in this run. If an individual stored receipt is damaged, its original bytes stay in the checkpoint and LAIF requests that window again. A different source or method requires its own checkpoint. Keep checkpoints with the private source evidence because they contain the model's quoted passages and explanations. The final JSON works independently of the checkpoint.

### Resume a source-bound evidence review

After an **evidence** run, use the printed Evidence JSON path and the same
original source to review candidate passages one at a time:

```bash
python3 scripts/laif_review_session.py /path/to/run.research_data.json /path/to/authorised-policy.md --analyst "Your name or ID"
```

Each explicit passage decision needs a note and is saved immediately beside
the dossier as `*.candidate_review.json`. Repeating the command resumes at
unreviewed passages. Each prompt shows passage progress and the extracted-text
line so you can find its context. Invalid choices and empty notes keep you on
the same passage; use `s` to skip or `q` to stop. Skipping a previously saved
decision during `--revisit` preserves it. No review file is created until the
first decision and note are saved. `--summary` shows decisions without prompting;
`--revisit` allows corrections, and `--summary --export /path/to/new-review.md`
creates a labelled reading copy. Use `py -3 -X utf8` instead of `python3` on
Windows. Keep private review files outside the public repository or in the
ignored output folder. A source, extraction, evidence inventory or method
change stops resume until a new dossier is generated and decisions are checked
again. This triage does not fill the separate substantive analyst template or
decide any LAIF criterion.

**For scholarly, regulator-facing or external AI-safety discussion**, start
with the [research-neutral evidence review](research/SCHOLARLY_REPORTING.md).
It preserves quotations, provenance and uncertainty without presenting LAIF's
internal scores as objective compliance or safety verdicts:

~~~bash
python3 scripts/laif_research_report.py docs/examples/vendor-policy.md --scope excerpt --preview
~~~

This previews the conservative report without writing files. Omit `--preview`
to save a source-hashed report, evidence JSON and human-review template.
The conventional document-processing path below is a more interpretive
**internal diagnostic** workflow requiring expert review before public use.

## 1. Run the included example

If you cloned the repository in **Before you start**, skip the first two
commands below and run the document processor from that existing checkout.

Install Git and Python 3. The project targets Python 3.10; the published independent verification used Python 3.12 on Linux. No model API key or third-party package is needed for the built-in text extractor.

```bash
git clone https://github.com/mick353/LAIF.git
cd LAIF
python3 scripts/laif_process_document.py docs/examples/vendor-policy.md --extractor builtin
```

On Windows, replace `python3` with your installed Python launcher. Use `py -3 -X utf8` for commands that print Unicode validation results. The Python 3.11 Windows text example and evidence checks are covered by the [focused execution record](verification/2026-10-23/windows-example.md); the [30 October full local Windows gate](verification/2026-10-30/WINDOWS_RELEASE_VERIFICATION.md) was separately recorded on Python 3.13.16.

## 2. Read the right output first

Start with `laif_outputs/vendor-policy.institutional_report.md`.

| Output | Use it for |
|---|---|
| `vendor-policy.institutional_report.md` | Executive finding, quoted evidence, strengths, gaps and practical next steps |
| `vendor-policy.technical_appendix.md` | Technical scoring and interpretation detail |
| `vendor-policy.laif.md` and `.laif.json` | External review copy and machine-readable assessment data |
| `analyst/vendor-policy/quote_bank.md` | Check quotations against the input |
| `analyst/vendor-policy/governance_gap_register.json` | Review unverified control questions and retrieved counterevidence |
| `analyst/vendor-policy/control_recommendations.json` | Turn gaps into proposed controls for human review |
| `analyst/vendor-policy/AI_ANALYST_PROMPT.md` | Instructions for further analysis with an assistant of your choice |

The sample is deliberately incomplete. It is not a benchmark or a recommended policy template. [Inspect the committed example and actual output](examples/README.md).

## 3. Review your own document

```bash
python3 scripts/laif_process_document.py /path/to/your-policy.md --extractor builtin
```

Use `.txt`, `.md` or `.markdown` for the dependency-free path. Keep private inputs and generated outputs outside the public repository or in the ignored `laif_outputs/` directory. Never add confidential material to a public commit.

To select a sector and a separate output directory:

```bash
python3 scripts/laif_process_document.py /path/to/your-policy.md --extractor builtin --sector government_service_delivery --output-dir /path/to/private-results
```

Use `--no-write --print-report` to print without writing report or index files. Run `python3 scripts/laif_process_document.py --help` for all options.

The report separates source-backed prose from structured questionnaire/framework
rows. A blank choice such as “Provided / Not provided” is not a supplier answer.
The analyst bundle retains bounded witnesses from different parts of the source,
exact locations, retrieved counts and limits. These are retrieval diagnostics;
they do not establish complete coverage or legal force. Known repository sources
also show their recorded version, verification status and provenance limitations.

To add a substantive analyst assessment, generate a source-locked review template
with the [scholarly workflow](research/SCHOLARLY_REPORTING.md), complete the
findings, then import that file:

```bash
python3 scripts/laif_process_document.py /path/to/your-policy.md --extractor builtin --review-file /path/to/completed-review.json --output-dir /path/to/private-results
```

Imported findings retain the author's claims, alternatives, limits and criterion
mapping. Unmapped criteria stay unassessed. Changes to the source or toolchain
require a fresh template and rechecked findings. The software checks evidence
identity; a qualified reader must check whether the interpretation follows.

The [whole-source verification record](verification/2026-11-07-real-source-assurance/README.md)
covers all seven retained documents. These are curated development cases, not
independent assessment-accuracy evidence.

## Word and PDF

For `.docx` and PDF files, choose an installed optional extractor. For example, in your own virtual environment:

```bash
python3 -m venv .venv
# Activate the environment using the command appropriate to your operating system.
python -m pip install python-docx "pypdf[crypto]"
python scripts/laif_process_document.py /path/to/policy.docx --extractor python-docx
python scripts/laif_process_document.py /path/to/policy.pdf --extractor pypdf
```

These packages are optional and installation needs network access. Text extraction runs locally. The runner does not silently perform OCR: image-only PDFs need a separate authorised extraction process. Always inspect extracted text and warnings before relying on the assessment. Docling and MarkItDown are additional optional adapters; they were not available for real-document testing in the published verification.

## Trace a passage to its heading and list introduction

Run the local structure reader when a quotation starts in the middle of a list or a finding depends on an exception. It reads UTF-8 TXT or Markdown, native Word body text or a text-bearing PDF. On Windows, for example:

```powershell
py -3 -X utf8 scripts/laif_reading_structure.py LAIF_v1.2.docx
```

The JSON lists each visible line, its Word paragraph or PDF page when available, and the character offsets that reopen its text. `parent` points to the enclosing heading or item. `lead_in` points to the introduction of a list when its wording and layout identify one. Both pointers use the starting offset of the referenced line. Repeated headings have separate offsets.

To open one quotation, copy its start and extracted-text digest from the same reading. This example selects the first line of the local Word original:

```powershell
$reading = py -3 -X utf8 scripts/laif_reading_structure.py LAIF_v1.2.docx | ConvertFrom-Json
py -3 -X utf8 scripts/laif_reading_structure.py LAIF_v1.2.docx --at $reading.nodes[0].start --expect-text-sha256 $reading.extracted_text_sha256
```

The lookup shows the enclosing lines in order, then the selected line and its immediate neighbours. A changed digest or an offset in whitespace produces an error. Use the digest of the extracted reading text, since different extractors can order the same file differently. Word outline levels come from paragraph settings and linked styles. PDF locations identify physical pages. Automatic Word numbering, visual PDF headings and unmarked clause captions can be missed.

The reader marks explicit quoted definitions, references and words such as “unless”. A reference may have several matching heading labels, or none. Read the provision and referenced document to determine who acts and how any exception applies. This local command produces a structure record and leaves assessment judgments to the assessment workflow.

### Open the quotations behind a saved component

A PC assessment stores the exact passages its rules used. Give the reader the original file and its `.laif.json` report to see one component in plain English. For example, after processing `policy.md` into the `review` folder:

```powershell
py -3 -X utf8 scripts/laif_reading_structure.py policy.md --assessment review/policy.laif.json --component Q3.0
```

`Q3.0` concerns changing an earlier decision. Use `A.1.0` for explanations of a decision or output. The reader prints each saved quotation with its enclosing text and neighbouring lines. Look for the person who holds the power, the action they may take and any exception. A report can quote an exact sentence and still draw the wrong conclusion from it.

The command verifies the original bytes, the assessed reading text, and every selected quotation's wording, line, offsets and digest before displaying any passages. When the source was held for verification, the output identifies the passages as leads for checking the original. An empty list means the component has no saved quotations. Add `--json` for a machine-readable record with source, assessment and method identities. For PDFs, the reader can recover physical page numbers when the two extracts differ only in whitespace at page breaks. Other exact replays use extracted line numbers if native locations cannot be verified. If the assessed text cannot be reproduced, the command reports the mismatch.

## Read an entire document using the local model

The experimental whole-document reader accepts TXT, Markdown, native Word DOCX and text-bearing PDF. It examines every bounded, readable passage for each requested component. It does not use the automatic assessment's vocabulary to decide which passages get examined. The default is all 24 components. Start by seeing how many model calls the document will require:

```powershell
py -3 -X utf8 scripts/laif_read_document.py plan policy.docx
py -3 -X utf8 scripts/laif_read_document.py run policy.docx .local-evidence/policy-reading
py -3 -X utf8 scripts/laif_read_document.py replay policy.docx .local-evidence/policy-reading
```

The `plan` and `replay` commands work offline. For `run`, the PC's llama-server must be serving the requested model. Optional repeated `--component` values restrict the requested questions. For example, `--component A.1.0 --component Q3.0` asks about explanations and decision revision. Repeating the same run continues from the verified checkpoints. A change of source, model digest, options or requested components requires a new folder.

If a model answer has untraceable quotations or claims both directions while
quoting only one, the document command preserves the rejected attempt. It
tries smaller passages only within the affected range. If a smaller passage
also fails the evidence check, it can be subdivided once more. Both retries
use the same model and evidence checks. Verified passages elsewhere keep
their original readings. The result links to the archived attempts and
reports any ranges still unread.
Running the same command again retries missing smaller passages and reuses
both the original accepted readings and the completed smaller passages. A
completed recovery establishes which text was read and which quotes were
verified. The conclusions still need a substantive check.

If quotation failures persist, you can repeat the run in a **new folder** with
a different `--window-bytes` budget. Replay each folder against the original
document to compare coverage and inspect its readings. Each folder records a
separate run with its own passage boundaries.

The reading folder contains exact per-component records and a summary identified by its SHA-256. The output distinguishes unread windows, questions outside the selected scope and completed passage readings. Quotations reopen at their extracted offsets and link to original Word paragraphs or physical PDF pages and enclosing headings or list introductions when available. Original units without extractable text are listed. New runs divide long lines at source boundaries. An uninterrupted span larger than the model budget remains visible as unread. A provision may be qualified by a distant exception or definition beyond its window. The tool reports what it read and leaves interpretation of that wider context to review. Use the separate assessment workflow for the established scoring method.

### Ask the model to interpret the document and challenge its answer

Use **consult** for a documentary opinion that brings different sections together. It uses the model served by llama-server on this PC. The first reading explains the component in the source's own terms. A second call to the same model tries to disprove the answer using the source. Both explanations and their verified quotations appear together. Run all 24 questions, or select a smaller scope with repeated `--component` options.

```powershell
py -3 -X utf8 scripts/laif_read_document.py consult policy.docx .local-evidence/policy-consult
py -3 -X utf8 scripts/laif_read_document.py consult-replay policy.docx .local-evidence/policy-consult
```

Add `--json` for structured output. Repeating the original command reuses accepted calls and retries unfinished work. Offline replay needs the original file and the saved local folder. The folder contains the document passages sent to the model and its responses. Keep it with the private source.

The consultation needs capacity for its configured context (16,384 tokens).
Use a new evidence folder after switching runtimes. The saved requests, model
identity and outputs belong to the original run. `consult-replay` can reopen
historical sessions offline using the original document and records.

Add `--report-dir <new-folder>` to either consultation command to save the readable report, the structured reading and the exact extracted text. The completed export includes `export.json`, which lists the hashes and reading status. A report can preserve unresolved or incomplete results. The original file and the saved model records are still needed to replay the reading.

The model receives the whole extracted text when it fits. For a longer document it reads every block for each question, selects verbatim anchors including possible exceptions, then considers their surrounding passages together. Even an unbroken paragraph is split when needed. The final record shows the exact ranges considered together and identifies excessive evidence, missing readings and disagreements. If a quoted phrase cannot be located uniquely, the model can make one fresh selection from numbered source units. The program inserts the exact selected text and retains the rejected attempt. A model can select the wrong unit, overlook an important provision or make the same interpretation error twice. An unresolved question or empty selection warrants checking the original. A file supplied separately or an unextractable page requires separate review. This experimental PC command produces documentary opinions alongside the established assessment.

### Compare blind readings and check the cited evidence

Add `--method evidence-audit` to **consult** for two readings that do not see each other's answers. Both use the installed local model. Each cites numbered source units separately for a rule that supplies the control and a provision that expressly withholds it. The program derives the label from those directions. A different answer between readings is visible in the report. When both readers reach the same firm label, the model checks the proposal against its cited text and surrounding source. A material gap in that check withholds the provisional finding.

```powershell
py -3 -X utf8 scripts/laif_read_document.py consult policy.docx .local-evidence/policy-audit --method evidence-audit
py -3 -X utf8 scripts/laif_read_document.py consult-replay policy.docx .local-evidence/policy-audit
```

Use `--method evidence-audit-v2` to check whether matching labels refer to the same actor, power and conditions, and keep whole extracted lines around selected evidence in longer documents. If the required lines exceed the reading budget, LAIF reports incomplete coverage. The cited text can contain both a rule and its express exception. The check must support each direction.

The `evidence-audit-v3` option adds a shorter final evidence check that only asks about directions the proposal actually asserts.

Use a new evidence folder for each method. Replay uses the method recorded in that folder. The second pass uses the same model in a separate call, so the two can share the same blind spots. The report shows the readings, quotations and evidence check, including findings whose citations do not support their full scope. When reading an extract, provide any external clauses or evidence needed to interpret it.

### Check whether a provision applies to the control

```powershell
py -3 -X utf8 scripts/laif_read_document.py consult policy.docx .local-evidence/policy-claims --method claim-scope
py -3 -X utf8 scripts/laif_read_document.py consult-replay policy.docx .local-evidence/policy-claims
```

This experiment first extracts the actor, action, object, force and conditions of specific provisions. A second call to the same local model checks each proposition against the original numbered text and the named LAIF component. It can distinguish a rule that establishes the control, an express exception, a different control and context. An overlooked provision that could change the finding is shown for review. An unreadable PDF page withholds a document-level finding. The report displays the proposed propositions, exact citations and the reasons for each classification. Use a new evidence folder so replay can recover the saved method.

Use `--method claim-source-force` to have the checker identify and report the original clause's force when the extraction mistook a duty for a prohibition or another category. This keeps the first reading and its correction visible.

Use `--method claim-source-only` to give the checker the source groups without the initial model’s paraphrases. The human-readable report shows the evidence check and original text. The JSON also retains the initial propositions for audit.

### Read a document in its original language

```powershell
py -3 -X utf8 scripts/laif_read_document.py consult policy.txt .local-evidence/policy-mechanisms --method mechanism-check
py -3 -X utf8 scripts/laif_read_document.py consult-replay policy.txt .local-evidence/policy-mechanisms
```

This experiment reads the source in its original language and explains findings in English. It searches separately for evidence establishing the requested control and an express restriction. A third model call checks whether a proposed restriction actually targets that control. The review shows the original words and locations even when the interpretation is open or withheld. New citation units recognize additional punctuation and numbered headings without transliterating the source. TXT and Markdown input must be UTF-8. Word and PDF depend on the extracted text, and visual ordering or missing scanned text requires review of the original. Working in one language or jurisdiction does not establish accuracy in another.

Use `--method mechanism-bounded` to constrain the model to the citation IDs in each request and check the effect of a proposed restriction separately from whether it concerns the same control. A requirement to satisfy the terms of a permission cannot by itself supply an express denial. The reader verifies the source offsets and reports incomplete results when the response fails validation.

Use `--method linked-evidence` to ask for exact source citations for each part of a composite component and the provision connecting them. A remedy finding, for example, requires evidence of the protection, its failure and the corrective step that follows. The earlier bounded check is used for components without a linked-evidence prompt. These experimental readings describe the supplied source and leave released scoring and the standard workflow as before.

Add `--method linked-evidence-verify` to check a completed chain in a separate call using the same installed model. That check sees the original text and candidate citation IDs, and assesses the object, the connection and what the rule actually establishes. A proposed chain whose verification remains uncertain is referred for review.

The `linked-evidence-trigger` follow-up also asks for exact original trigger and response fragments on the calibration threshold question (A.4.2). An ordinary measurement or comparison cannot supply both parts. A linked proposal without both source fragments remains for review.

Use `--method linked-evidence-indexed` to select numbered original clauses for the trigger and response. The software copies the exact source text. One clause can supply both parts if it contains the actual condition and what that condition activates.

Use `--method linked-evidence-complete` for a bounded second read when a model asserts a link despite missing source evidence. The report keeps the missing roles and any partial evidence available for review. An unresolved partial chain withholds a one-sided conclusion. For irreversible action it tests substantive justification separately from authority, and looks for an express waiver or denial in the opposing direction.

Use `--method linked-evidence-routes` to review an available procedure for requesting a specific remedy after a failure. Eligibility rules and the claim lead-in can establish access to a procedure. The report keeps that scope distinct from an award, and from channels that merely take a complaint.

Use `--method linked-evidence-qualified` to show original eligibility, deadline and exclusion passages alongside a linked remedy finding. Where further material conditions need review, the method withholds the headline. This is a bounded selection of source clauses.

Use `--method linked-evidence-scoped` to withhold a remedy headline when an apparent source exclusion is also identified as operative in the opposing review but the review cannot complete the link. The report marks candidate exclusions as leads until the relation is verified.

For this method's remedy question, the plain-text report uses original quotations and shows the outcome of the evidence checks. Model-generated explanations remain in the structured audit record for troubleshooting. Consult the original quoted conditions for eligibility, deadlines and exclusions.

Use `--method linked-evidence-reconciled` to check whether an apparent exception changes the same remedy. It requires original clauses from both the remedy and the candidate exception for any firm disposition. The exclusion can rely on a failure condition inherited from the remedy rule. If a comparison lacks one of its citations, the reader rechecks it once. The finding stays open for review when the model checks disagree on the effect or cited exclusion.

A check of the exclusion wording distinguishes express denial of relief from a statement about fault or responsibility. A class outside the original protection can be identified from the scope of that protection. Restriction passages and their review status remain visible.

The reader also checks whether the cited action gives a specific corrective outcome or a route to request it. A complaint or oversight procedure whose corrective outcome is unclear stays open for review.

For the remedy question, `--method linked-evidence-recovery` checks inconclusive readings and one-sided findings on longer sources against separate indexes of relief, exclusions and scope. It traces an original remedy back to its triggering failure and can check an alternative once. The report marks material provisions that could not be fully reviewed. A finding applies to the cited reading of the supplied text.

For a large index, the reader can narrow groups of original provisions before the joint check. Each group can retain an exclusion whose related remedy is in a different group. The saved reading preserves the original index and group selections.

The exclusion check distinguishes a rule that makes relief unavailable from a rule that removes an entitlement to a specific remedy. Other remedies or discretionary relief can still be available.

Use the experimental `--method linked-evidence-recovery` with `consult` for a second look at remedy clauses. The reader searches separate source blocks for concrete outcomes, exclusions and the scope of the protection. It can retry with smaller blocks if the initial call exceeds the model's input budget. It checks that an exclusion and an available remedy concern the same relief. For short sources with a verified remedy and a disputed exclusion, it looks again for clauses addressing that specific benefit. An actor's express inability to offer a particular remedy can appear as a source lead when the component reading stays open. A review referral identifies evidence to check and does not amount to a finding.

Add `--report-dir PATH` to export `reading.json`, `source.txt`, a plain-text report and file hashes. In the private Research Workspace, open the PC reading view and select `reading.json` and `source.txt` from the same export. The Workspace checks the exact words and locations against the extracted source. Replay the PC records with `consult-replay` to reproduce the original review using the existing archive.

## Batch processing

For one case spanning supplied policy, contract, procedure, test, incident or
remedy records, use the separate [case-link map](product/CASE_LINKS.md). It pins
each supplied file and shows declared links and missing records. It does not
infer that a control operates or that an unseen document is absent.

The local batch runner processes the pending folder and writes per-document outputs and portfolio summaries. A fresh clone has an empty queue. Add only the documents you intend to process; local queues and outputs are ignored by Git:

```bash
python3 scripts/laif_batch_process_pending.py --help
```

Read its [batch-processing reference](product/REFERENCE.md#batch-processing) before placing documents in the input queue. No GitHub Actions run is required.

## Make the human review count

1. Confirm the document type and sector; automatic classification is heuristic.
2. Check source quotations in context and distinguish an omitted control from one documented elsewhere.
3. Review the proposed controls with the responsible policy, legal, assurance or operational owner.
4. Ask for evidence that controls operate, including permitted-action tests and attempted-bypass tests.
5. Record which findings were accepted, rejected or resolved with additional evidence.

Software tests verify tool behaviour. They do not establish legal compliance or institutional control effectiveness. See [assessment method](product/METHOD.md) and [evidence diagnostic reference](product/REFERENCE.md#evidence-checks).

## Verify the toolkit

```bash
python3 scripts/laif_verify.py
python3 scripts/laif_verify.py --full --base-ref origin/main
```

Use the actual pre-change base SHA when inspecting an already merged change. The [quality guide](product/QUALITY.md) describes verified capabilities and runtime limits.

## Review supplied control evidence

Use the existing optional assurance checker when you have a policy plus evidence
files, declared tests, action receipts or operational-review records. The
[assurance guide](governance/ASSURANCE_CALIBRATION.md) defines the manifest.
The readable reporting follow-up adds:

```bash
python3 -S scripts/laif_assurance.py /path/to/manifest.json --strict-scope --strict-actions --print-report
python3 -S scripts/laif_assurance.py /path/to/manifest.json --strict-scope --strict-actions --markdown-report /path/to/control-review.md
```

Printing a report writes no file. Saving Markdown keeps JSON on stdout. The
report distinguishes policy claims, declared test labels, checked action
receipts and unauthenticated operational-review records. An explicit
`--evidence-root /path/to/evidence` supports a manifest stored elsewhere; all
referenced files must remain inside that root. Readability is not approval of
the control or permission to deploy.

## Authored all-criterion assessment

Generate the scholarly template with --criteria-template, complete the source-linked reasoning, then import with --review-file and --require-complete-review. All eight criteria, Q1a/Q1b, applicability, alternatives and closing evidence are explicit. The gate checks coverage and source identity, not a governance pass. [Workflow and schema](governance/SUBSTANTIVE_REVIEW.md).
