# Trace a PC reading to a Word document or PDF

Use this workflow to find the paragraph, table cell or physical PDF page behind a quotation. You need a local original. Word body extraction works with Python's standard library. PDF extraction uses a locally installed pypdf or PyPDF2. No model is needed to prepare, verify or reopen the material.

## Prepare the source

From the repository root in PowerShell, set the paths for your file. Choose a new packet folder. Keep private sources and records under an ignored local folder.

```powershell
$original = '.local-evidence\policy.docx'
$packet = '.local-evidence\policy-reading-source'
py -3 -X utf8 scripts/laif_prepare_reading_source.py prepare $original $packet
py -3 -X utf8 scripts/laif_prepare_reading_source.py verify $original $packet
```

Open `source.txt` beside the original. Check tables, qualifications, page breaks and any units listed without extractable text. The location file records the original file hash, extracted text hash, method, extraction limits and exact character range of each unit. A different extraction library version requires a new packet. A packet with a missing or altered file fails verification.

Word paragraphs and table cells follow their stored order. Word pagination, notes, headers, automatic list markers and embedded material require inspection in Word. PDF pages use physical file order from page 1. A PDF may store text in a different order from what you see. A page with no extractable text may still contain important material. The tool performs no OCR. Use the original when deciding how a passage should be read.

## Read one LAIF component and inspect its quotations

Supply the exact tag of a model already installed on your local PC in `$model`. This example asks whether the source provides for revising or withdrawing decisions.

```powershell
$scan = '.local-evidence\policy-revision-scan.json'
py -3 -X utf8 scripts/laif_scan_local_readings.py "$packet\source.txt" --component Q3.0 --model $model --output $scan
py -3 -X utf8 scripts/laif_prepare_reading_source.py review $original $packet $scan
```

Add `--window 1` to the review command to see the full text of the first reading window. Review verifies the saved scan offline and maps its quotations and unread ranges back to the original. These locations help inspect what the reader saw. Its interpretation still needs review.

For the regular evidence dossier, run `py -3 -X utf8 scripts/laif_start.py $original --task evidence`. The document processor also accepts `--extractor word-body` explicitly. It reports extraction warnings alongside its results.
