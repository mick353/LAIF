# PC task: measure the real local model

## Current request (update this section for each PC round)

Round 2, 2026-12-05.
- Run packets D and E with `--reading-profile directed` only, keeping the same
  model and pass marks.
- Use output names `*-directed.*` and the results folder
  `docs/research/reader-benchmark-20261205-directed/`.
- Skip the standard and scope-focused runs. Those were measured in round 1
  (#194), and their code is unchanged.
- Step 4 (smaller model) applies only if a server is already running.

## Standing procedure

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
