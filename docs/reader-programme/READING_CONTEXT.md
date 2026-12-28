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
