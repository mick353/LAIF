# Comparing retrieval on complete provision maps

28 December 2026. Filed before measuring these rankings. Both prior transfer
samples have already been disclosed. This is an offline CPU development study
of finding text. No decisions, polarity or credit are assigned.

* Reuse the existing 24 question phrases and the exact Site MiniLM assets.
  Score every mapped unit independently, including the tail of a document.
  For units over 254 wordpieces, use the maximum cosine over overlapping
  windows. Use 192-token strides. No threshold and no training.
* Compare existing term matches, existing term matches with grammar fallback,
  semantic order, and reciprocal rank fusion of semantic order with the
  fallback queue. Use 1 / (60 + one-based rank) for each list that includes
  a unit, break ties by source order. Add an unranked source order control.
* Measure mandatory spans and all-required rows reached by three suggestions,
  then separately include their ordinary linked context. Count unique code
  points shown. A span needs every non-whitespace character. Separately use
  the same number of characters for each order, half the text rounded up,
  skipping boundaries outside units. Complete sparse rankings in source order
  and cut the last unit for this volume control only. Measure the fraction of
  characters lying in required spans. The volume control cannot prove evidence
  quality or practical usefulness.
* For a fresh sample, run the same frozen retrieval without access to answers,
  lock outputs before scoring, and report within-publisher paired results,
  including lost passages. Prefer fusion only if it improves on both individual
  orders at the shared budget and at three suggestions. No default changes
  based on development scores.
