# PC task: measure the real local model

## Current PC handoff, 10 December 2026

The December 6 assignment below is complete. Its measurements are on main
through [#213](https://github.com/mick353/LAIF/pull/213), and the Windows
test correction merged through [#214](https://github.com/mick353/LAIF/pull/214).
The ongoing reader experiment is [draft #215](https://github.com/mick353/LAIF/pull/215).
Use its latest head and the [programme tracker](PROGRESS.md) to find the last
completed experiment. Reuse its sealed local model records for replay.
The published development criteria still govern a round 2 freeze.

## Completed PC assignment, 6 December 2026

**Reader v2 development evaluation (requested 2026-12-06).** Held-out round 1
is finished; its procedure below is kept as the record of that run. This
request is development fit only. Do not open `docs/research/heldout-round-2/`
labels or texts.

For a Claude Code or Codex session on the owner's PC. Change no code.

1. Branch `claude/reader-v2-dev-pc` from origin/main (worktree under
   `.worktrees/` if the tree is dirty). Use `py -3 -B -X utf8`.
2. Ollama must already be running with `qwen3.8:27b-q8_0` (digest
   `8f5fb6b7…`). Install or download nothing.
3. Run both reader v2 profiles on round 1, packet D and packet E, in this
   order (the first command retrieves the sources; the second reuses them):

   ```powershell
   py -3 -B -X utf8 scripts/laif_reader_dev_eval.py --run-name sentences-qwen27b --retrieve --reading-profile sentences --model qwen3.8:27b-q8_0 --backend ollama
   py -3 -B -X utf8 scripts/laif_reader_dev_eval.py --run-name decomposed-qwen27b --reading-profile decomposed --model qwen3.8:27b-q8_0 --backend ollama
   ```

   `sentences` asks the model two narrow questions per row (which numbered
   segments provide the function, which rule it out) and builds exact
   witnesses from the segment text; `decomposed` asks for quotes. Each command
   retrieves/materializes (a changed source stops that packet; never
   substitute text), seals every answer in
   `.local-evidence/reader-dev/<packet>/<run-name>/records-1.jsonl`, scores each
   packet separately and prints a summary. Expected files per packet
   (`r1`, `d`, `e`) and run name: `pred-1.jsonl`, `records-1.jsonl`,
   `result-1.json`. Rows with reader errors stay and count as unavailable.
   If LM Studio or a llama.cpp server is already serving a smaller model, also
   run `--run-name sentences-small --reading-profile sentences --backend server --base-url <its /v1 url> --model <listed id>`.
   Install nothing.
4. Replay check without the model, for each packet `<p>` and each run `<run>`
   with profile `<profile>`:
   `scripts/laif_reader_dev_eval.py --run-name <run> --packets <p> --reading-profile <profile> --model qwen3.8:27b-q8_0 --backend replay --records .local-evidence/reader-dev/<p>/<run>/records-1.jsonl`
   then compare `pred-1.jsonl` and `pred-2.jsonl` byte for byte.
5. Publish only the `result-1.json` files (no texts, predictions or records)
   in `docs/research/reader-v2-dev/<run-name>/<packet>-result.json`, with one README:
   revision, model digest, Ollama and Python versions, run times, metrics with
   k/n per packet (never pooled), pass/fail per mark, unavailable rows, the
   replay check, and the note that these are development scores on packets
   whose misses informed the profile.
6. Tick the step 4 item in [PROGRESS.md](PROGRESS.md), add a handoff line,
   run `py -3 -X utf8 scripts/laif_verify.py --full --base-ref origin/main`,
   commit and push. Do not merge.

## Held-out round 1: single scoring run

For a Claude Code or Codex session on the owner's PC. The reader
configuration is frozen in
[FREEZE.json](../research/heldout-round-1-freeze/FREEZE.json)
([rationale](../research/heldout-round-1-freeze/FREEZE.md)). The round is
scored **once**. Do not change any code, prompt, option, model or packet. Do
not open the label files (`packet-source.json`, `eval-packet*.json`,
`annotator-2.jsonl`, `adjudication.json`) before step 7. Commit no publisher
text: no snapshots, texts, predictions or reading records.

Use `py -3 -B -X utf8` and PowerShell from the repository root.

1. **Branch.** `git fetch origin`. Leave any uncommitted work alone; if the
   tree is dirty, use a worktree from origin/main under
   `.worktrees/heldout-r1`. Otherwise create `claude/heldout-r1-results` from
   origin/main. Confirm the freeze folder is unchanged since it was committed:
   `git diff --quiet 19fa6416dececbceb040b9e13996acc76e1e554f HEAD -- docs/research/heldout-round-1-freeze`
   must exit 0.
2. **Check the freeze.** Ollama must already be running with
   `qwen3.8:27b-q8_0`. Never download, upgrade or install anything.

   ```powershell
   py -3 -B -X utf8 docs/research/heldout-round-1-freeze/check_freeze.py --ollama
   ```

   It must end `FREEZE CHECK: PASS`. It checks the 23 reader files, the reader
   commit, both instruction hashes, the schema, options, the packet and seal,
   the installed model digest
   `8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039` and
   Ollama 0.40.19. Any FAIL: stop, run nothing, and report the failing line.
3. **Retrieve and materialize the texts.**

   ```powershell
   $r = '.local-evidence/heldout-round-1'
   py -3 -B -X utf8 docs/research/heldout-round-1/retrieve.py --output "$r/snapshots" --keep-changed
   py -3 -B -X utf8 docs/research/heldout-round-1/materialize_inputs.py --snapshots "$r/snapshots" --output "$r/texts.jsonl" --allow-source-drift
   (Get-FileHash "$r/texts.jsonl" -Algorithm SHA256).Hash.ToLower()
   ```

   The hash must be `f333e99e88073e19d58e554e8c5fd86fd2094d5921c5c5737aa0c9705c62c88b`
   (`texts_jsonl_sha256` in `seal-adjudicated.json`). If a page cannot be
   retrieved or a hash does not match, stop and report which source. Never
   substitute or reconstruct text. A raw-byte mismatch with a matching
   normalized hash is not a failure; record the count.

   **Source drift (added 6 December 2026).** A page whose normalized text
   changed after sealing (for example the legislation.gov.uk "up to date ...
   on or before" date banner on `uk_cca_s157`) is saved unaltered and listed
   as DRIFTED. `--allow-source-drift` then accepts it only if every sealed
   passage from that page occurs in it byte for byte (exactly one match of the
   sealed passage hash); otherwise it stops. A DRIFTED line is not a failure
   when materialize prints all passages verified and the texts hash above
   matches. Record the drifted sources, their observed hashes and the offset
   shifts from `$r/drift-report.json` in the results. Any other outcome: stop.
   The scripts and `seal.json` were re-sealed for this
   (`amendments` in `seal.json`); the packet digests and texts hash are
   unchanged.
4. **Predictions, all three before any scoring.** In this order, using the
   exact commands in FREEZE.json (`prediction_command`):

   ```powershell
   $p = 'docs/research/heldout-round-1/eval-packet-adjudicated.json'
   $d = '0c6b2ba7e62351d0af12d1422282427912fe98d27636dbb919d8c4587df1afe6'
   py -3 -B -X utf8 scripts/laif_reader_rules_baseline.py $p "$r/texts.jsonl" --expect-packet-sha256 $d --predictions "$r/pred-rules-baseline.jsonl"
   py -3 -B -X utf8 scripts/laif_reader_benchmark.py $p "$r/texts.jsonl" --expect-packet-sha256 $d --model qwen3.8:27b-q8_0 --reading-profile directed --records "$r/records-model-directed.jsonl" --predictions "$r/pred-model-directed.jsonl" --no-score
   py -3 -B -X utf8 scripts/laif_reader_benchmark.py $p "$r/texts.jsonl" --expect-packet-sha256 $d --model qwen3.8:27b-q8_0 --reading-profile standard --records "$r/records-model-standard.jsonl" --predictions "$r/pred-model-standard.jsonl" --no-score
   ```

   Time each model run. Rows with a reader error stay in the file and are
   scored as unavailable. A profile may be restarted in full, with new file
   names, only if it stopped before writing its predictions or every failing
   row failed to reach Ollama (connection refused or HTTP error). Record any
   restart.
5. **Check the predictions.**

   ```powershell
   py -3 -B -X utf8 docs/research/heldout-round-1-freeze/check_freeze.py --predictions rules-baseline "$r/pred-rules-baseline.jsonl" --predictions model-directed "$r/pred-model-directed.jsonl" --predictions model-standard "$r/pred-model-standard.jsonl"
   ```

   A FAIL other than reader-error rows means the run did not use the frozen
   configuration. Stop before scoring and report it.
6. **Score once each.**

   ```powershell
   foreach ($id in 'rules-baseline','model-directed','model-standard') {
     py -3 -B -X utf8 scripts/laif_reader_eval.py $p "$r/texts.jsonl" "$r/pred-$id.jsonl" --expect-packet-sha256 $d --out "$r/result-$id.json"
   }
   ```

   Do not score any file a second time, and do not rerun any reader after this
   step. The model runs can be checked later without a model:
   `--backend replay --records "$r/records-model-directed.jsonl"` with new
   prediction names must give byte-identical predictions.
7. **Publish.** Create `docs/research/heldout-round-1-results/` with:
   - the three result JSON files, copied unchanged. They hold row ids, labels,
     decisions and witness offsets, with no passage text;
   - a README.md with: the revision; the freeze commit
     `19fa6416dececbceb040b9e13996acc76e1e554f`; the model tag and digest; the
     Ollama, Python and OS versions; retrieval results (normalized and raw
     matches); run times; restarts, if any; and, for each profile, every
     metric with k/n and its 95% Wilson interval, the pass/fail line for each
     pass mark, the unavailable rows and their errors, and the wrong firm
     answers;
   - per-stratum tables (domain, document type, jurisdiction, component and
     source, from `by_stratum`) with k/n and intervals. Say that per-stratum
     counts are small;
   - the SHA-256 of each predictions and records file (the files themselves
     stay local);
   - the limits from FREEZE.md: same-model AI annotators and adjudicator, 60
     rows, purposive sample, passage reading only, and no certification,
     legal or model-safety claim.

   Report failures as plainly as passes. The primary result is
   `model-directed`; do not promote another profile after seeing the scores.
   From now on the packet is development material.
8. **Progress, gate and push.** Tick the scoring item in
   [PROGRESS.md](PROGRESS.md), update the P6 row, and add one handoff-log
   line. Run `py -3 -X utf8 scripts/laif_verify.py --full --base-ref origin/main`
   (unshallow first if the clone is shallow). Commit only the results folder
   and PROGRESS.md, and push the branch. Do not merge.
9. **Report.** The branch and commit; the metrics table for each profile
   (exact match, stated-provision recall, wrong firm rate, not-stated
   precision, review rate, exact quote rate, unavailable rate, pass/fail);
   anything that failed or was not run.

## Standing procedure (development packets D and E)

For a Claude Code or Codex session running on the owner's PC in the LAIF
checkout. Do not change reader or detector code. Do not open
`docs/research/heldout-round-*/` labels.

1. **Branch.** Run `git fetch origin` and check `git status`.
   - If the tree has uncommitted work, leave it alone. Create a worktree from
     origin/main under `.worktrees/pc-benchmark` and work there.
   - Otherwise create branch `claude/pc-benchmark-<date>` from origin/main.

   Use `py -3 -B -X utf8`.
2. **Model.** Confirm Ollama is running and `qwen3.8:27b-q8_0` is installed
   (`ollama list`). Never download a model. If Ollama is down or the model is
   missing, stop and report it.
3. **Runs.** Follow [PC_RUNBOOK.md](PC_RUNBOOK.md) for packet D, then packet E
   (`.local-evidence/bench/e`).
   - Run each packet with `--model qwen3.8:27b-q8_0 --records <dir>/records-standard.jsonl`
     and the standard profile.
   - Then rerun each packet with `--reading-profile scope-focused`, using new
     file names.
   - If a source cannot be retrieved or its hash does not match, record it and
     continue. Never substitute text.
4. **Smaller model.** If LM Studio or a llama.cpp server is already running
   with a smaller model, also run packet D once with
   `--backend server --base-url <its /v1 url> --model <listed id>`.
   Otherwise skip it and say so. Install nothing.
5. **Results.**
   - Copy only the scored result JSON files into
     `docs/research/reader-benchmark-<date>/`. Never copy passage text or
     records.
   - Add a README.md there with: the revision; the model tag and digest; the
     Ollama and Python versions; the metrics and pass/fail lines for each run;
     the run time; any unavailable rows; and a note that packets D and E are
     development material, not held-out evidence.
   - In [PROGRESS.md](PROGRESS.md), tick the PC benchmark action and add one
     handoff-log line.
6. **Gate and push.** Run `py -3 -X utf8 scripts/laif_verify.py`. Commit and
   push the branch. Do not merge.
7. **Report.** Finish with:
   - the branch and commit;
   - a metrics table per packet and profile (exact match, stated-provision
     recall, wrong firm rate, not-stated precision, review rate, exact quote
     rate, pass/fail);
   - anything that failed.
