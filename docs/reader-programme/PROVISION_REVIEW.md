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

## Inspect a selection and its dependencies

Use one or two passage numbers from the source order. Include a component
to see the exact question used by the linked reader. No model is started.

~~~powershell
python -m scripts.laif_inspect_chain SOURCE --passages 2 5 --component G.1.0 --write REVIEW.json
python -m scripts.laif_inspect_chain SOURCE --verify REVIEW.json
python -m scripts.laif_inspect_chain SOURCE --receipt READING.json --archive CALLS.jsonl --write HISTORY.json
~~~

To reconstruct a history, repeat the receipt command with --verify in place
of --write. Omit --archive for inline calls. Use new output paths inside
local evidence. Downloads contain the source wording. Only use the identical
extraction when rebuilding a browser selection. The legacy review-map export
keeps its original schema and grammar hints.

Check each proposed action, governing stem and linked list in context.
The role comparison ignores case and repeated whitespace. Multiple actions
leave a passage-level comparison unresolved. Different words may have the
same effect. The same words may refer to different people. Gaps of up to
1,200 characters show exact intervening text, with longer omissions marked.
A gap has no assigned direction. Earlier selections can be rejected claims.
Neither display alters the saved reading or judges the document.

New selection and history downloads use v2. In a description such as
"people subject to wind, rain or hail may apply", the location runs up
to the modal "may". A comma alone cannot close the qualification. This
is a potentially broad source span, so check where the qualification ends.
Existing v1 downloads verify using their original method. They can have
shortened hints and should be reopened from source for a current review.

## Did the quotation leave something out?

Use the original file with either a Site selection download or a PC reading.
The PC can reconstruct the selection and open an offline page without
running a model. Use a new local file for the result.

~~~powershell
python -m scripts.laif_citation_review SOURCE --selection DOWNLOAD.json --html CHECK.html
python -m scripts.laif_citation_review SOURCE --receipt READING.json --archive CALLS.jsonl --html CHECK.html
~~~

For inline calls omit the archive argument. The tool checks the saved record
against the source before writing. Keep the file private. It contains source
text including the full reading window. Character ranges start at one and
include both ends. The digest refers to the entire extracted text.

1. Read the highlighted selection. Check who acts and whose conduct, decision
   or record the action concerns. An official reviewing someone else is
   different from an official under review.
2. Look for wording outside the highlight, particularly list introductions,
   limits on authority and excluded groups. Follow the surrounding passage
   explanations. A grammar hint may belong to an unrelated action.
3. Read both sides separately. Shared wording may be needed on both sides
   or may reflect confusion. Check what changes between the two cases.
4. Inspect the words between selections. Expand earlier proposals to see
   what was set aside. Check the original layout for missing context.

Additional wording is for inspection only. It never changes the citation,
the decision or the assessment. No warning does not ensure completeness.
See the [coverage and error study](../research/authority-30/README.md).
