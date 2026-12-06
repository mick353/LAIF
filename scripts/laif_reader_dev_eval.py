"""Development evaluation of a reader profile on round 1, packet D and packet E, reported separately.

Development material only: held-out round 1 (scored once on 2026-12-06), and
packets D and E. It refuses any packet under ``docs/research/heldout-round-2``.
Passage text, predictions and records stay under ``.local-evidence/reader-dev/``;
only result JSON files (ids, labels, decisions, offsets) are meant to be
committed.

    python3 scripts/laif_reader_dev_eval.py --run-name NAME --reading-profile decomposed \
        --model MODEL [--backend ollama|server|cloud|replay ...] [--packets r1 d e] [--retrieve]

Each packet's sources are retrieved (``--retrieve``) and materialized with that
packet's own scripts; a source that changed or cannot be fetched stops that
packet. Every packet writes predictions, sealed records (live backends), a
result file and a one-line summary. Packets are never pooled: round 1 and D/E
answer different questions about overfitting.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from scripts import laif_reader_benchmark as bench
from scripts import laif_reader_eval as ev

LOCAL = ROOT / ".local-evidence" / "reader-dev"
OP = ROOT / "docs/research/operative-proficiency-20261129"
PACKETS = {
    "r1": {"title": "Held-out round 1 (development since 2026-12-06)", "dir": ROOT / "docs/research/heldout-round-1",
           "packet": ROOT / "docs/research/heldout-round-1/eval-packet-adjudicated.json",
           "digest": "0c6b2ba7e62351d0af12d1422282427912fe98d27636dbb919d8c4587df1afe6",
           "texts_sha256": "f333e99e88073e19d58e554e8c5fd86fd2094d5921c5c5737aa0c9705c62c88b",
           "retrieve": ["--keep-changed"], "materialize": ["--allow-source-drift"]},
    "d": {"title": "Packet D development", "dir": OP / "packet-d", "source": OP / "packet-d/packet.json",
          "annotator": "packet-d-evaluator", "retrieve": [], "materialize": []},
    "e": {"title": "Packet E development", "dir": OP / "packet-e", "source": OP / "packet-e/packet.json",
          "annotator": "packet-e-evaluator", "retrieve": [], "materialize": []},
}
HELD_OUT = ROOT / "docs/research/heldout-round-2"


def run(cmd):
    subprocess.run([sys.executable, "-B", *cmd], cwd=ROOT, check=True)


def prepare(key: str, retrieve: bool) -> tuple[Path, Path, str]:
    spec = PACKETS[key]
    if HELD_OUT in spec["dir"].parents or spec["dir"] == HELD_OUT:
        raise SystemExit("Held-out round 2 is not development material.")
    work = LOCAL / key
    work.mkdir(parents=True, exist_ok=True)
    snapshots, texts = work / "snapshots", work / "texts.jsonl"
    if retrieve or not texts.exists():
        run([str(spec["dir"] / "retrieve.py"), "--output", str(snapshots), *spec["retrieve"]])
        texts.unlink(missing_ok=True)
        run([str(spec["dir"] / "materialize_inputs.py"), "--snapshots", str(snapshots), "--output", str(texts),
             *spec["materialize"]])
    if key == "r1":
        if ev.sha(texts.read_bytes()) != spec["texts_sha256"]:
            raise SystemExit("Round 1 texts do not match the sealed hash; stop and report.")
        return spec["packet"], texts, spec["digest"]
    packet = work / "eval-packet.json"
    if not packet.exists():
        run(["scripts/laif_reader_eval_import.py", "packet", str(spec["source"]), str(packet), "--annotator",
             spec["annotator"], "--title", spec["title"], "--pass-marks", "docs/reader-programme/pass-marks.json"])
    return packet, texts, ev.sha(packet.read_bytes())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-name", required=True, help="Folder name for this configuration, e.g. decomposed-cloud-opus")
    ap.add_argument("--packets", nargs="+", choices=list(PACKETS), default=list(PACKETS))
    ap.add_argument("--retrieve", action="store_true", help="Fetch and materialize sources again")
    args, passthrough = ap.parse_known_args(argv)
    if any(flag in passthrough for flag in ("--predictions", "--result", "--no-score", "--expect-packet-sha256")):
        ap.error("Outputs and the packet digest are set by this script.")
    summary = {}
    for key in args.packets:
        packet, texts, digest = prepare(key, args.retrieve)
        out = LOCAL / key / args.run_name
        out.mkdir(parents=True, exist_ok=True)
        extra = list(passthrough)
        n = 1 + max([0] + [int(p.stem.split("-")[-1]) for p in out.glob("result-*.json") if p.stem.split("-")[-1].isdigit()])
        if "--records" not in extra:  # live runs seal here; a replay must name the records it replays
            if "replay" in extra:
                ap.error("--backend replay needs --records FILE.")
            extra += ["--records", str(out / f"records-{n}.jsonl")]
        result = out / f"result-{n}.json"
        code = bench.main([str(packet), str(texts), "--expect-packet-sha256", digest, *extra,
                           "--predictions", str(out / f"pred-{n}.jsonl"), "--result", str(result)])
        if code:
            return code
        s = json.loads(result.read_bytes())
        summary[key] = {m: (s["summary"][m]["k"], s["summary"][m]["n"]) for m in
                        ("exact_match_rate", "decisive_recall", "wrong_firm_rate", "not_stated_precision",
                         "review_rate", "exact_quote_rate", "unavailable_rate")} | {
            "all_pass": s["pass_marks"]["all_pass"], "result": str(result.relative_to(ROOT))}
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
