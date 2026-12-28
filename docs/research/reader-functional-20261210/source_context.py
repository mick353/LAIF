"""Recover neighbouring source text for an exploratory round-one context comparison.

This reads the previously materialized inputs and normalized source snapshots only.
Reference labels, predictions and gold quotations are never inputs. Offsets index
decoded Unicode characters in the normalized snapshot, not bytes in publisher files.
The registered round-one score applies to the target passage alone.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / ".local-evidence"
LOCAL = EVIDENCE / "reader-dev/r1"
MANIFEST = ROOT / "docs/research/heldout-round-1/observed_receipt.json"
# The published round-one file seal covers both files. These pins avoid reading
# any file containing human judgments or accepting a substituted source catalog.
INPUT_DIGEST = "f333e99e88073e19d58e554e8c5fd86fd2094d5921c5c5737aa0c9705c62c88b"
MANIFEST_DIGEST = "f089dfa2150c7ecf06cc15a932f987e3a860175dcd4bf500670b716d23353332"
# The archived PC retrieval and drift-report both identify this later extraction.
# Its surrounding text is an observation from that retrieval, not sealed context.
OBSERVED_DRIFT = {
    "uk_cca_s157": ("2a0f40fd9ba9a3cff030913c3ceaba07cedf015944e0701e2b250bf9db369a31",
                    "efa0a34d3ba21c7820467b90c57b715752544b67820ff03ce16830cfc5e57905"),
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def verified(path, expected):
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError(f"Digest mismatch for {path.name}.")
    return raw


def snapshots(manifest):
    sources = {}
    for name, record in manifest.items():
        if not name.isidentifier():
            raise ValueError("Invalid snapshot identifier.")
        raw = (LOCAL / "snapshots" / (name + ".txt")).read_bytes()
        original, observed = record["text_sha256"], digest(raw)
        if observed != original and OBSERVED_DRIFT.get(name) != (original, observed):
            raise ValueError(f"Unregistered normalized source drift in {name}.")
        sources[name] = (raw.decode("utf-8"), original, observed)
    return sources


def locate(target, sources):
    if not target:
        raise ValueError("An empty passage cannot identify a source position.")
    matches = []
    for name, (source, _, _) in sources.items():
        pos = source.find(target)
        while pos != -1:
            matches.append((name, pos))
            pos = source.find(target, pos + 1)
    return matches


def materialize(row, sources, radius, include_observed):
    if radius < 1:
        raise ValueError("The context radius must be positive.")
    target = row["text"]
    matches = locate(target, sources)
    result = {"id": row["id"], "component": row["component"],
              "target_sha256": digest(target.encode("utf-8")), "match_count": len(matches)}
    if len(matches) != 1:
        return {**result, "status": "ambiguous" if matches else "missing",
                "candidate_positions": [{"source": name, "start": pos} for name, pos in matches]}
    name, start = matches[0]
    source, original, observed = sources[name]
    end = start + len(target)
    result.update(source=name, sealed_source_sha256=original, observed_source_sha256=observed,
                  source_chars=len(source), target_start=start, target_end=end)
    if original != observed and not include_observed:
        return {**result, "status": "drifted_context_withheld"}
    left, right = max(0, start - radius), min(len(source), end + radius)
    return {**result, "status": "original" if original == observed else "observed_drift",
            "window_start": left, "window_end": right, "preceding": source[left:start],
            "target": source[start:end], "following": source[end:right]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path, help="Local-only JSONL under .local-evidence")
    ap.add_argument("--radius", type=int, default=600, help="Maximum adjacent characters on each side")
    ap.add_argument("--include-observed-drift", action="store_true",
                    help="Include the exact previously recorded newer snapshot, marked as observed drift")
    args = ap.parse_args()
    output = args.output.resolve()
    if EVIDENCE.resolve() not in output.parents:
        ap.error("Publisher text must stay inside the checkout's .local-evidence directory.")
    manifest = json.loads(verified(MANIFEST, MANIFEST_DIGEST))
    sources = snapshots(manifest)
    rows = [materialize(json.loads(line), sources, args.radius, args.include_observed_drift)
            for line in verified(LOCAL / "texts.jsonl", INPUT_DIGEST).splitlines()]
    raw = b"".join((json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8") for row in rows)
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with output.open("xb") as handle:
            handle.write(raw)
    except FileExistsError:
        if output.read_bytes() != raw:
            ap.error("The existing output differs. Choose a new output path.")
    print(json.dumps({"rows": len(rows), "status": Counter(r["status"] for r in rows), "sha256": digest(raw)}))


if __name__ == "__main__":
    main()
