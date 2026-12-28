# Does compact CPU inference distinguish the right operation?

28 December 2026, Canberra · H3 development probe · base 6644d9b · English only

**Keep the inference model outside the application.** It confused the person giving
reasons with the person entitled to reasons and a recommendation with power to
overturn a decision. In both tests it gave both versions the same firm positive
answer. The existing retrieval model remains a search aid.

## Results

Both systems read the same slices for each comparison. The inference model
tested provision and exclusion independently. A diagnostic called a side present
when any slice gave that side more than half the softmax mass for entailment.
Both sides meant mixed and neither meant unresolved. This is an uncalibrated
probe with no threshold search. The retrieval model has no such decision rule.

| Reading | Correct labels | Wrong firm / firm | Mixed correct | Contrary correct | Fixed / lost vs archived |
| --- | ---: | ---: | ---: | ---: | ---: |
| Archived default | 227/248 | 15/185 | 29/32 | 13/16 | — |
| CPU inference, overlapping windows | 90/248 | 11/44 | 1/32 | 0/16 | 7 / 144 |
| CPU inference, sentence slices | 125/248 | 34/111 | 6/32 | 3/16 | 9 / 111 |

The follow-up sentence split recovered some signal but also created many more
opportunities for a spurious high score. The first run missed 104 of 136
explicit provisions by leaving them unresolved. The second still left 64
unresolved. Neither configuration meets the 2% wrong firm limit. Firm counts
exclude unresolved and review. The archived reader has one review.

### Ranking separately from decisions

AUC is the fraction of positive–negative comparisons ordered correctly, with half
credit for ties. Positive means the side occurs, including mixed cases. AP is
average precision. The prevalence baselines for provision and exclusion are
168/248 and 48/248. Scores compare passage–component rows. There is no test of
quotation completeness or localization here.

| Model and input | Provision AUC / AP | Exclusion AUC / AP | Same criterion AUC, provision / exclusion | Same text AUC, provision / exclusion |
| --- | ---: | ---: | ---: | ---: |
| Retrieval, windows | .638 / .785 | .637 / .291 | .673 / .550 | .649 / .648 |
| Inference, windows | .696 / .802 | .649 / .316 | .671 / .697 | .748 / .592 |
| Retrieval, sentences | .635 / .762 | .628 / .323 | .703 / .584 | .573 / .592 |
| Inference, sentences | .744 / .841 | .706 / .396 | .711 / .686 | .771 / .648 |

Holding the criterion constant compares different passages on one question
(799 provision pairs and 478 exclusion pairs). Holding the text constant
compares different questions on one passage (131 and 71 pairs). These measures
weight each eligible pair equally. The apparent advantage for provision on
sentence slices shrinks to .008 when comparing passages for the same question.

The paired 95% bootstrap intervals for the overall AUC difference
(inference minus retrieval) are −.027 to .146 for provision and −.090 to .121
for exclusion on windows. On sentences they are .027 to .191 and −.018 to .172.
The bootstrap resamples 114 distinct text hashes with all their questions,
2,000 times using seed 20261228. Shared documents can still cause dependence.
These exploratory intervals carry no multiple-testing correction.

### Constructed contrasts

The eight original pairs in [benchmark.py](benchmark.py) change who acts,
what authority they have, whether an operation is mandatory or prohibited,
or whether an exception is added. A ranking win requires every changed side
to move in the right direction, even if no threshold is crossed. Retrieval won
4/8 and inference 5/8 in both segmentations. The inference decisions were both
correct for just 1/8 pairs in each run, the conveyor stop. Even for the
sentence run, both mixed examples lost the exclusion. These are checks on
specific capabilities, separate from the disclosed rows.

## Method and provenance

All 248 source hashes matched the [disclosed rows](../swift-paired-20261228/scores.csv)
from r3, r4, r5 and r9. Each of the 24 component contracts in
[linked_scope](../../../scripts/laif_linked_operations.py) was reduced to two
short propositions before measurement. They simplify the contracts and can
miss alternatives. No model fitting, prompt search, GPU, hosted inference,
sealed labels or new packet was used. These are familiar development data.
The first model run preceded the shared protocol commit d0877ee. The
sentence split was exploratory after seeing that run.

* [Retrieval model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41)
  used mean pooled cosine similarity. This tests the Site model on the same
  propositions and text as the inference model. The Site's own query wording,
  ranking logic and browser runtime were outside the experiment.
* [Inference model](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768/tree/b95119ce93d3e065de6214e38cd4a97b0f2f2c6d)
  used source first and proposition second. The [model card](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768)
  describes SNLI and MultiNLI training. The [configuration](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768/blob/b95119ce93d3e065de6214e38cd4a97b0f2f2c6d/config.json)
  assigns entailment index 1. Contradiction of one proposition never proves the other.
* Each model used its Apache-2.0 AVX2 unsigned 8-bit ONNX file and tokenizer.
  The script checks SHA-256 before loading. The 82,823,063-byte inference file
  was checked against its upstream digest. No model or source text is included.
* The initial 652 windows use the earlier of both tokenizers' 224-token limits,
  advancing by at most 184 tokens. The 2,383 follow-up slices split on
  whitespace after sentence punctuation with the same long-slice fallback.
  Neither tokenizer truncated inputs. The largest pair used 241 tokens and the
  longest retrieval input used 226. Both methods retain the maximum score
  per direction across slices. Slicing can separate qualifications.
* Windows took 1.179 seconds for 289 retrieval calls and 16.980 seconds for
  1,336 inference calls. Sentence slices took 1.358 and 21.676 seconds for 815
  and 4,750 calls. One Windows CPU timing each on four inference threads includes
  both constructed and disclosed cases, in-memory cache hits and tokenization
  for inference. It excludes loading and initial segmentation. All calls returned
  finite scores. Repeat execution reproduced both CSVs byte for byte.
These figures do not predict browser speed.

## Transfer follow-up

With the unchanged probes and thresholds, the [two additional samples](../provision-study-20261228/SOURCES.md)
yielded 8/24 correct labels using overlapping slices (1 wrong of 5 firm)
and 10/24 on sentences (8 wrong of 15 firm). Neither recovered any of the
five mixed readings. For this exploratory follow-up the references had
already been opened for the retrieval study. This is not an independent
qualification. Apply the same segment and evaluate functions to the two
inputs.jsonl files with each row's component and text. Use the supplied
reference labels only for comparison after prediction.

## Reproduction

With NumPy 2.4.6, run from this directory to verify the
[window](raw.metrics.json) and [sentence](sentence.metrics.json) scores from
the text-free [window CSV](raw.csv) and [sentence CSV](sentence.csv).
Elapsed time, window counts and model call counts are recorded metadata.

~~~powershell
python -B summarize.py --check
~~~

For fresh model execution use Python 3.11.9 with ONNX Runtime CPU 1.23.2
and tokenizers 0.22.1. Point each model directory at tokenizer.json and its
pinned onnx/model_quint8_avx2.onnx, placing both files directly inside each
directory. Name the retrieval file model.onnx and keep the inference file
model_quint8_avx2.onnx. The paired directory must hold the original private
working files grouped by round and record ID. Use an ignored LAIF scratch
directory for output.

~~~powershell
python -B benchmark.py --paired $paired --search $search --nli $nli --output "$scratch\windows.json"
python -B benchmark.py --paired $paired --search $search --nli $nli --sentences --output "$scratch\sentences.json"
python -B summarize.py "$scratch\windows.json"
python -B summarize.py "$scratch\sentences.json"
~~~