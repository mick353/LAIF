# Current PC work for the local evidence reader

## Runtime migration

The workstation's model server is llama.cpp. Check the health endpoint and the exact model ID as described in the [local setup guide](../LOCAL_SETUP.md#ask-for-a-local-second-reading-of-one-passage). Keep new evidence under `.local-evidence/` in the LAIF checkout.

For acceptance, use the same installed Qwen 27B text weights as the original workstation. With the former service stopped and port 11434 closed, run the full local gate, make a real local reading with sealed records, then replay it offline. Compare a small set of exact historical requests at the same seed and temperature. Record the runtime build, file hash, context, settings, labels, quotations, and whether raw answers match. A changed opinion or quotation belongs in the comparison even when the JSON validates. Use the [development benchmark runbook](PC_RUNBOOK.md) for a separate accuracy study.

From the checkout, run the comparison with a fresh output directory. Omit `--live` to verify the original four file hashes and replay the eleven archived predictions offline. The live run checks port 11434 before and after generation and writes a source-free `summary.json` alongside the private records.

```powershell
py -3.11 -B -X utf8 docs/reader-programme/check_runtime_migration.py 'Z:\LAIF\.local-evidence\bench\e' 'Z:\LAIF\.local-evidence\llama-migration-e-live' --live
```

## How the migration affects the frozen studies

Round 1 already ran once on 6 December 2026. The recorded checkout and runtime passed the freeze check at the time, all three readers missed the acceptance marks, and both model prediction files replayed byte for byte. The original [result](../research/heldout-round-1-results/README.md) and [freeze](../research/heldout-round-1-freeze/FREEZE.md) remain the record. The original [PC instructions at main revision 819009b](https://github.com/mick353/LAIF/blob/819009ba1d08aa57b32ded0009d4bbbadc8b9a3f/docs/reader-programme/PC_TASK.md) preserve the historical procedure.

A repeat of the historical freeze check on main `819009b` found the expected model manifest digest and matching sealed round-1 packet. The installed Ollama version was 0.40.21 versus 0.40.19 in the freeze. Three reader files also differed from code revision `1ca5724d5672`: the single-passage reader, backend and benchmark. Changing the serving runtime introduces another difference even when the underlying GGUF bytes match.

The owner has three options:

1. Close with the published round-1 result and retain its sealed data for offline replay. The original scoring was completed.
2. Record a paired rerun as a documented development comparison. Identify both runtimes, settings and outcomes. Retain the original freeze and score.
3. When one reader meets the registered criteria separately on round 1, D and E, approve a **new prospective llama.cpp freeze** before the untouched round 2 is scored. Pin the reader revision, prompt, schema, server build, model ID, verified GGUF hash and generation configuration, including context and reasoning settings.

**Recommendation:** retain the round-1 result, use paired runtime reads to measure the migration, and use option 3 for the next qualifying reader. Round 2 has been adjudicated. Its labels stay closed to reader builders until scoring. Follow the [programme tracker](PROGRESS.md) for the development evidence and next decision.
