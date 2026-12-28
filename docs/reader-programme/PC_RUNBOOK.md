# PC runbook: measure the real local reader

**Historical since 28 December 2026.** This runbook covers the retired Qwen 27B and
llama.cpp setup. For current commands use the [setup guide](../LOCAL_SETUP.md), and
for the current job see [PC_TASK.md](PC_TASK.md).

Run this on the PC that has the local model. The cloud sandbox cannot reach
model hosts. Each step writes only under the ignored `.local-evidence/`
folder. Record the printed results in [PROGRESS.md](PROGRESS.md) and commit
nothing from `.local-evidence/`.

Packets D and E are development material. These runs measure fit on known
passages, not held-out accuracy.

The pass marks are in `pass-marks.json` (decision D1, adopted 5 December 2026).

Check the local server before generating any predictions. Both requests stay on the PC.

```powershell
Invoke-RestMethod http://127.0.0.1:8080/health
(Invoke-RestMethod http://127.0.0.1:8080/v1/models).data | Select-Object id
```

For the pinned workstation run, confirm that `qwen3.8-27b-q8_0-plain` is listed.
The [local setup guide](../LOCAL_SETUP.md#other-local-model-servers-saved-readings-and-replay) gives the expected GGUF hash and explains how the reader verifies it.

## 1. Recover the exact passages (packet D, then the same for E)

```powershell
$repo = (git rev-parse --show-toplevel)
$d = Join-Path $repo '.local-evidence/bench/llama-cpp/d'
$packet = 'docs/research/operative-proficiency-20261129/packet-d'
py -3 -B -X utf8 "$packet/retrieve.py" --output "$d/observed"
py -3 -B -X utf8 "$packet/materialize_inputs.py" --snapshots "$d/observed" --output "$d/inputs.jsonl"
```

For packet E, use `packet-e` and `.local-evidence/bench/llama-cpp/e`. A source that
cannot be retrieved, or whose hash does not match, stops the run. Never
substitute text.

## 2. Convert the labels into a sealed evaluation packet

```powershell
py -3 -B -X utf8 scripts/laif_reader_eval_import.py packet "$packet/packet.json" "$d/eval-packet.json" --annotator packet-d-evaluator --title "Packet D development" --pass-marks docs/reader-programme/pass-marks.json
```

The command prints the packet digest. Use it as `$digest` below.

## 3. Run the reader and score it

```powershell
py -3 -B -X utf8 scripts/laif_reader_benchmark.py "$d/eval-packet.json" "$d/inputs.jsonl" --expect-packet-sha256 $digest --records "$d/records.jsonl" --predictions "$d/pred-standard.jsonl" --result "$d/result-standard.json"
```

- Add `--reading-profile scope-focused` (with new output names) to compare
  the alternative prompt.
- To test an already served laptop-sized model (P5), use its exact listed
  ID, its weights pin and a separate output directory.
- `--backend replay --records "$d/records.jsonl"` rebuilds identical
  predictions with no model. Use it to check a reported run.

## 4. Record

In the PROGRESS.md handoff log, record:

- the printed metrics;
- the served model ID, verified weights hash, llama-server build and context per slot;
- the revision;
- the pass/fail lines.

If you want the results published, commit only the result JSON. It holds
hashes and decisions, not passage text.
