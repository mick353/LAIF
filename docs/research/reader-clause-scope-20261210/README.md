# Can the reader distinguish two decisions in one clause?

This workstation study compares the existing one-call `operative-evidence`
benchmark with `clause-scope`. The new profile asks for the actor, action and
object, scope, effect and a verbatim quotation. Software checks each quotation
used for an affirmative or negative finding within the selected segment.
Entries marked as adjacent actions remain model annotations. The reader
accepts opposite readings within a single
sentence when their quotations occupy disjoint spans. An untraceable,
ambiguous or overlapping operative quotation sends the row to review.
Exact text matching verifies the quotation's location. The model supplies the
interpretation of the actor, scope and effect.

## Design

The implementation and all 24 original passages, expected labels and
reference snippets were committed at `5683a4e` before model execution.
Twelve pairs in six components vary the recipient, object, condition,
timing or effect of a provision. For example, changing the decision itself
and changing the envelope containing it are different actions. Complete-pair
accuracy counts a pair only when both labels are correct. The same developer
authored the examples, reference readings and profile. This is a diagnostic
of specific capabilities, with no independent annotation or population
sampling. The prior disclosed errors influenced the design.

A separate benchmark correction maps offsets in a trimmed, LF-normalised
extraction back to the original Windows or Unicode text, including repeated
phrases. A mismatched extraction digest fails verification. All 113 passages
in this comparison were already normalised, so this correction had no
effect on their scores.

The other three evaluations use the existing disclosed round 1, D and E
packets, scored separately with the established D1 marks. Both profiles use
the current runtime for the primary comparison. The earlier one-call results
from the [8 December study](../reader-selection-20261208/README.md) provide a
separate repeatability check. Round 2 stayed sealed.

The workstation used Ollama 0.40.21 and the existing `qwen3.8:27b-q8_0`
(digest `8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039`,
8192-token context, seed 42, temperature 0). The December 8 baseline used
Ollama 0.40.19. Exact quote rate measures source characters.
Grounded stated recall additionally requires the correct label and coverage
of the reference evidence. Shorter quotations can lose this coverage even
when they pass character matching.

## Findings and decision

| Material | Correct labels, prior → clause | Wrong firm answers, prior → clause | Stated answers with reference evidence, prior → clause |
|---|---:|---:|---:|
| Authored pairs | 20/24 → 20/24 | 3/19 → 3/20 | 16/18 → 17/18 |
| Disclosed round 1 | 51/60 → 48/60 | 7/44 → 9/45 | 35/42 → 28/42 |
| D | 16/18 → 16/18 | 1/11 → 1/11 | 10/12 → 8/12 |
| E | 11/11 → 11/11 | 0/7 → 0/7 | 7/7 → 6/7 |

Both readers got both sides right in eight of twelve authored pairs.
Clause-level selection recovered both mixed provisions within a sentence
(P05b and P06b). It introduced a finding about changing a decision when the
board could only replace its envelope (P02b) and missed an express
withholding of reasons (P10b). Both readers confused the format used to
record decisions with the standard used to make them (P03b). Both treated
an employee's retirement as a system retirement (P07b).

On round 1, ten labels changed. Three became correct, six previously correct
labels became incorrect, and one incorrect label changed to another incorrect
label. Both readers still agreed on four incorrect answers among 37 shared
firm calls. All 72 clause-reader quotations matched source characters, yet
only 28 of 42 stated reference answers had both the correct label and reference
evidence coverage. The quotation check sent H019 to review. The clause reader
generated 9,149 output tokens on round 1 versus 2,896 for the earlier reader.
These are model token counts; wall-clock throughput was not benchmarked.

The earlier reader reproduced all 89 of its December 8 labels on the newer
runtime. All eight current prediction files (226 live readings) replayed
byte for byte offline. Each profile met all D1 criteria only on packet E.
The study supports retaining clause-level citation as an engineering
capability. It gives no basis for promoting this reader to the site, relaxing
D1, or opening round 2. The next research question is whether evidence for
the actor, verb and affected object can include the controlling context
without treating a nearby noun or action as the requested function.

The [machine-readable comparison](comparison.json) records the denominators,
intervals, packet and prediction hashes, disagreements, holds and unavailable
rows. Source records for the published-document packets remain local.

## Reproduction

Materialize the authored passages in a new directory and calculate the packet
hash before calling the ordinary local benchmark. For example, from the repo
root in PowerShell, with an existing writable local evidence parent:

```powershell
$study = 'docs/research/reader-clause-scope-20261210'
$run = '.local-evidence/clause-scope-example'
py -3.11 -B "$study/materialize.py" $run
$digest = (Get-FileHash "$run/packet.json").Hash.ToLowerInvariant()
$env:TMP = $env:TEMP = (Resolve-Path $run).Path
$readerArgs = @("$run/packet.json", "$run/texts.jsonl", '--expect-packet-sha256', $digest,
  '--reading-profile', 'clause-scope', '--model', 'qwen3.8:27b-q8_0', '--records', "$run/records.jsonl")
py -3.11 -B scripts/laif_reader_benchmark.py @readerArgs --predictions "$run/live.jsonl" --result "$run/live.json"
py -3.11 -B scripts/laif_reader_benchmark.py @readerArgs --backend replay --predictions "$run/replay.jsonl" --result "$run/replay.json"
```

The recorded PC runs are under `.local-evidence/reader-clause-scope-20261210`.
To reproduce the public numerical comparison from those files and the prior
receipts, run `compare.py` with that directory and
`.local-evidence/reader-selection-20261208` as its two arguments. It verifies
the new live/replay prediction bytes and the packet and row identities.
