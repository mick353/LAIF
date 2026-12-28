# Inspect an existing Swift reading offline

Use this when you need to see the wording behind a proposed finding. This view does not run a model or change a saved reading. It needs a UTF-8 source and a checked-linked-operations receipt from the same revision. A summary or a prediction alone cannot be replayed.

From the repository root in PowerShell, supply your own paths. Choose a new output name.

```powershell
python -B -m scripts.laif_reading_context source.txt reading.json --output review.html
```

For a receipt that stores model calls separately, add `--records calls.jsonl`. Use exactly one archive. Combined windows require their shared archive. Keep the HTML private with its source. It contains the quoted text and the whole selected passage, including material around each quotation.

## What to inspect

1. Read the function at the top. Who has to act, and for whom?
2. Compare the highlighted operation with the rest of its clause. A restored passage includes words cut off by an earlier attempt to expand the quotation.
3. Read the linked context, including any exceptions. Ambiguous links appear separately. The reader may identify the wrong actor or overlook a condition.
4. Open the full selection at the end of each window. Check earlier and later provisions outside that selection in the original source. Windows can overlap. Multiple mentions can concern one obligation.

The view checks the recorded responses against their seals and reproduces the reading from the supplied source. A seal cannot establish publisher identity. If verification fails, keep the original files and use their matching source and code revision. Never edit a saved answer to make it replay.

## Scope and rollback

This optional view adds no verdict and does not change production labels, prompts, published reports or the official benchmark. Existing receipts remain usable without it. To revert, stop generating the additional HTML and use the original JSON. Older replay code rejects repeated requests even when they are identical. Keep the original archive intact.

See the [Swift comparison](../research/swift-paired-20261228/README.md) for known limitations.

## Optional surrounding wording

Use **Read the surrounding wording** to see the beginning or end of a clause that extends beyond a highlight or linked passage. Text outside the selection stays out of the export. LAIF uses the same structural boundaries as the browser's question search. A block may be shorter or longer than a grammatical sentence. Very long split blocks are left alone. The whole selection remains available below.

This control never changes a proposed outcome or adds to the reader's witnesses. A neighbouring restriction could concern another actor. Check the source before relying on it.

### What was visible on the development set?

Across 248 saved readings, 184 had decisive reference labels. We measured how often the right label was accompanied by enough visible material to cover the marked spans in each direction. The full-selection fallback and ambiguous links are excluded. The calculation groups overlapping intervals and single whitespace wraps. Character counts are unique per direction, including incorrect calls.

| Material | Complete against the primary reference | Characters |
|---|---:|---:|
| Original witnesses | 78 | 85,066 |
| Join adjacent selected quotations only | 85 | 85,159 |
| Preserve full operative anchors | 85 | 85,656 |
| Include unambiguously linked context | 88 | 92,598 |
| Include the surrounding blocks available on demand | 115 | 110,236 |

Seven of the 37 additional rows reflect whitespace between already selected quotations. Another three used linked passages and 27 needed surrounding characters. Against adjudicated alternatives where available, the counts at the beginning and end are 113 and 143. These are visibility checks on known material. The official benchmark still scores only the original witnesses. No wrong firm call was fixed by expanding a block.

To reproduce the counts privately, run `python -B docs/research/swift-paired-20261228/visibility.py .local-evidence` with the preserved paired responses and replayed traces.
