# Inspect the wording of a provision

Use a local source file and fresh output paths. From the repository root run

~~~powershell
python -m scripts.laif_provision_review source.txt --html review.html
python -m scripts.laif_provision_review source.txt --write review.json
python -m scripts.laif_provision_review source.txt --verify review.json
~~~

Plain review uses the built-in text reader, pypdf for PDF files and the
ordered body and table reader for Word .docx files. A Word export includes
its layout limitations. Unread PDF pages and additional Word omissions
block export. A successful read cannot guarantee a correct text layer or
recover visual layout. The Site and PC require identical extracted text
for the same map. Receipt replay keeps the original reader's extraction.

Open the HTML file locally. Follow parent links to the introduction of a list
and check every qualification. Find the named party, in what capacity it acts,
what is required, who is affected and what happens if the requirement is not
met. A candidate subject can be a recipient in passive wording. A phrase
starting with “for” may describe a purpose. Check the original document,
including any missing referenced sections, tables and scanned pages.

To include existing Swift selections, add `--receipt reading.json` and,
when stored separately, `--archive calls.jsonl` to the same command.
Only the checked linked-operations protocol is supported. Windows are replayed
against the source and archive without loading weights. Follow the numbered
links from model citations to surrounding passages. The source order and
candidate roles are independent of the selected component.

The plain JSON format `laif.provision-review.v1` identifies the extracted text
by SHA-256. It uses half-open Unicode code point offsets, including line breaks.
It can be reconstructed from the same text across the Site and PC. Different
extraction or changed text prevents exact replay. This check does not establish
identity of the original file bytes. Receipt mode adds the source file digest.
Keep exports private. They include the document wording.

The map stops at 30,000 structural blocks or 40,000 passage units and flags
partial maps. Links can be incomplete, especially where layout was lost in
extraction. English grammar is approximate. No model, account or network
is needed for plain text. No changes to existing reviews, grades or decisions.
Rollback by closing the optional review and using the original assessment.
[Measured limitations](../research/provision-study-20261228/README.md).
