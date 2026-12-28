# Will semantic ranking recover more of a provision?

28 December 2026 · CPU development experiment on d5778fa · [Protocol](PROTOCOL.md)

**Keep the existing structural queue as the default.** Semantic ordering alone
brought all required material into the first three positions on eight passages,
versus five with the structural queue. It still found fewer individual spans.
Combining the two rankings did not improve span recovery at either budget.

The [two disclosed transfer samples](../provision-study-20261228/SOURCES.md)
cover 24 English excerpts, 12 publishers, 156 source units and 75 required
spans. A separate AI session had marked these references. They have already
informed development. No human agreement or independent qualification is claimed.
These measures are about locating wording, including contextual evidence in
unresolved cases. No answer is predicted.

## Paired observations

| Order | Required spans in first three | Rows complete in first three | Spans with linked context | Complete rows with context | Characters with context | Spans at shared budget |
|---|---:|---:|---:|---:|---:|---:|
| Source order | 37 | 3 | 48 | 8 | 12,575 | 24 |
| Question terms | 13 | 3 | 24 | 6 | 6,289 | 28 |
| Terms with grammar fallback | 42 | 5 | 64 | 15 | 16,628 | 26 |
| Semantic | 38 | 8 | 62 | 14 | 16,404 | 24 |
| Reciprocal rank fusion | 41 | 6 | 62 | 14 | 16,116 | 25 |

* The shared budget is 9,913 characters total, rounding half of each excerpt up.
  On **18 of 24** rows, the required non-whitespace characters alone exceed that
  budget. Only six can possibly be complete at that size. Each method other than
  source order reached two complete rows. In the budget control only, unranked
  units follow in source order and the last displayed unit may be clipped.
* At three suggestions with linked context, semantic order covered 30/36
  required spans on [sample one](transfer.csv) against 34/36 with grammar
  fallback. On [sample two](transfer2.csv), it reached 32/39 versus 30/39.
  It gained one span on X04, X07 and X08, and lost one on T01, T07, T10, T12
  and X11. Gains and losses here compare **counts** per row. Equal counts
  can involve different spans.
* At that same setting, fusion gained a span on X04 and lost one on T07,
  X09 and X11. Aggregated within publisher, one publisher gained required
  text, eight tied and three lost. At the shared budget, one gained, nine
  tied and two lost. These few clusters support only exploratory comparisons.
* The excerpts contain 19,814 characters. Showing context for three suggestions
  often reveals most of a short passage. Reranking alone cannot substitute for
  verifying the relation between the selected words and a specific question.

Run `python -B docs/research/semantic-candidates-28b/summarize.py` to reconstruct
paired totals from the tables. Outputs include non-whitespace reference overlap,
visible characters, coverage, omissions and ranking sizes.

## Local use

From the repository root, provide Python 3.11.9, NumPy 2.4.6, ONNX Runtime CPU
1.23.2 and tokenizers 0.22.1 to reproduce this configuration. No optional
libraries load during ordinary assessment. Supply the same
[Apache-2.0 MiniLM assets](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41)
as the Site's public/semantic directory. The tokenizer.json and model.onnx
files are pinned by digest. The latter is the unsigned 8-bit AVX2 model
from onnx/model_quint8_avx2.onnx. The CLI does not fetch any assets.

Each UTF-8 JSONL input record needs id, component and text. Supply an optional
input_sha256 of the extracted text. Each id/component pair must be unique.
Keep consecutive questions together to reuse encoded units for the same text.
The output has source, question, model and packet hashes, the count of units,
any unencodable unit IDs and four ordered lists of zero-based unit IDs.
The semantic and fusion lists cover the entire map. Terms and structural
lists can be empty. Truncated maps or failed inference stop the batch.

~~~powershell
python -B -m scripts.laif_semantic_candidates "$sample/inputs.jsonl" --assets $assets --output "$scratch/ranked.jsonl"
$hash = (Get-FileHash -LiteralPath "$scratch/ranked.jsonl").Hash
~~~

Lock the ranking hash independently before consulting any new reference.
The separate measurement step expects the private references.jsonl and
sources.json under the sample's private directory. Use the previously
locked hash in place of $hash, and a fresh output path.

~~~powershell
python -B docs/research/semantic-candidates-28b/measure.py $sample "$scratch/ranked.jsonl" --expected $hash --csv "$scratch/measures.csv"
python -B docs/research/semantic-candidates-28b/summarize.py "$scratch/measures.csv"
~~~

The binding check rebuilds the exact provision map and verifies the order
derived from the declared semantic IDs. Only running the model again checks
the cosine order itself. Both rankings and both score tables reproduced
byte for byte on this PC. Ranking SHA-256 values in sample order

* `a78db7a1f7bf2b8e0f11f0548e43bb0263666f284f30e655c5ad7e2301055052`
* `32138530a4609620c03a3b8fca66701a2841e9cc12c75ce8f4cf0d16fe973dda`

The encoder uses independent, unpadded chunks and mean pooling. It shares
query wording and model bytes with the Site. The Site uses different search
windows. A local scale check ranked all 4,168 units of the 599,197-character
retained EU Markdown including its final newline for each of 24 questions.
One Windows run took 11.27 seconds across those rankings with repeated
embeddings cached, excluding model loading, file I/O and reconstruction
checks. This timing says nothing about browser performance.

## Separate fresh transfer sample

[Sixteen passages](fresh.csv), six publishers and 26 required spans including
one context anchor. See [source screening and limits](../proof-28b/README.md).
With links, structural retrieval reached 22 spans and 12 complete rows,
semantic 20 and 10, fusion 21 and 11. At 8,649 displayed characters each,
the three reached 16, 17 and 17 spans, all with eight complete rows. These
results do not support replacing the existing queue. The fresh ranking
was locked before checking the references. Replay from this directory.

~~~powershell
$d = 'Z:\LAIF\.local-evidence\reasoning-28b'
python measure.py "$d\fresh" "$d\fresh-rank.jsonl" --expected ce8292de9e0c1f2b72f004b0d067d1ddc68406b15475516fb5f3ad1bd6628828 --csv "$out\fresh.csv"
python summarize.py "$out\fresh.csv"
~~~
