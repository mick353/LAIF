# Current PC work for the local evidence reader

## Current request, 28 December 2026

No run is pending. The next PC job is to compare the reader in draft
[#248](https://github.com/mick353/LAIF/pull/248) with the current default on Swift
over the same disclosed rounds, using the method in the
[Swift study](../research/swift-honesty-20261228/README.md). Do not open labels for
any unscored round. Update [PROGRESS.md](PROGRESS.md) when it starts and finishes.

The workstation now uses Swift Qwen4 35B, which LAIF starts and stops itself. See
the [setup guide](../LOCAL_SETUP.md). The sections below describe the retired 27B
setup and are kept as a record. Do not run them as current instructions.

## Runtime migration

The workstation runs the Qwen 27B reader through the local llama.cpp router. The plain preset reproduced all eleven archived decisions, evidence lists and source locations in the paired acceptance comparison. Its installed model ID is `qwen3.8-27b-q8_0-plain`. Both workstation aliases use the verified text weights. The default selects the verified plain preset. To request the faster shared preset explicitly, use `--model qwen3.8-27b-q8_0`. See the [measured results and limitations](LLAMA_CPP_ACCEPTANCE.md).

From the checkout, run the comparison with a fresh output directory. Omit `--live` to verify the original four file hashes and replay the eleven archived predictions offline. The live run checks port 11434 before and after generation and writes a source-free `summary.json` alongside the private records.

```powershell
py -3.11 -B -X utf8 docs/reader-programme/check_runtime_migration.py 'Z:\LAIF\.local-evidence\bench\e' 'Z:\LAIF\.local-evidence\llama-migration-e-live' --live
```

## How the migration affects the frozen studies

Round 1 already ran once on 6 December 2026. The recorded checkout and runtime passed the freeze check at the time, all three readers missed the acceptance marks, and both model prediction files replayed byte for byte. The original [result](../research/heldout-round-1-results/README.md) and [freeze](../research/heldout-round-1-freeze/FREEZE.md) remain the record. The original [PC instructions at main revision 819009b](https://github.com/mick353/LAIF/blob/819009ba1d08aa57b32ded0009d4bbbadc8b9a3f/docs/reader-programme/PC_TASK.md) preserve the historical procedure.

A repeat of the historical freeze check on main `819009b` found the expected model manifest digest and matching sealed round-1 packet. The installed Ollama version was 0.40.21 versus 0.40.19 in the freeze. Three reader files also differed from code revision `1ca5724d5672`: the single-passage reader, backend and benchmark. Changing the serving runtime introduces another difference even when the underlying GGUF bytes match.

Mick approved retaining the published result and recording the paired runtime comparison as development evidence. The next freeze must be prospective. Once a reader meets the registered criteria separately on round 1, D and E, pin its code, prompt, schema, server build, model ID, verified text weights, chat template, effective preset, context and generation settings before scoring round 2. The second round’s adjudicated labels stay sealed until then. See the [programme tracker](PROGRESS.md).
