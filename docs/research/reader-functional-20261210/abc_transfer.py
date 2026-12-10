"""Replay the frozen checked reader and historical comparator on official passages from exposed A/B/C."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts import laif_reader_benchmark as bench
from scripts import laif_reader_eval as ev
from scripts import laif_model_backend as mb

FROZEN = "45cb2041816dea141a36bbfd11d041915fe9a7a0"
STUDY = ROOT / "docs/research/operative-proficiency-20261129"
PROFILES = ("operative-evidence", "checked-evidence")
MODEL = "qwen3.8:27b-q8_0"
WEIGHTS = "8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039"
PACKETS = {"a": "operative-review-20261129/sealed-external-source/observed",
           "b": "operative-context-20261129/evaluation-b",
           "c": "operative-policy-20261129/observed"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def bound(path, digest):
    data = path.read_bytes()
    if sha(data) != digest:
        raise ValueError(f"Frozen digest mismatch at {path.name}")
    return data


def enroll(group, evidence):
    folder = STUDY / ("packet-" + group)
    saved = evidence / PACKETS[group]
    inventory = read(folder / "sources.json")
    if group == "b":
        freeze = read(folder / "freeze.json")
        raw = bound(folder / "packet.json", freeze["packet_sha256"])
        bound(saved / "packet.json", freeze["packet_sha256"])
        bound(folder / "protocol.md", freeze["protocol_sha256"])
        check = runpy.run_path(str(folder / "verify_sources.py"))["check"]
        check.__globals__["ROOT"] = saved
        if check()["verified_sections"] != freeze["rows"]:
            raise ValueError("Incomplete federal source verification")
    else:
        seal = read(folder / "seal.json")
        raw = bound(folder / "packet.json", seal["files"]["packet.json"])
        bound(folder / "observed_receipt.json", seal["files"]["observed_receipt.json"])
        bound(folder / "sources.json", seal["files"]["sources.json"])
        bound(folder / "protocol.md", seal["files"]["protocol.md"])
        observed = read(folder / "observed_receipt.json")
    rows, texts, excluded = [], {}, []
    names = {definition: cid for cid, definition in bench.reader.COMPONENTS.items()}
    if len(names) != len(bench.reader.COMPONENTS):
        raise ValueError("Ambiguous rubric component names")
    for item in json.loads(raw)["rows"]:
        if item.get("kind", "official") != "official":
            excluded.append(item["id"])
            continue
        if group == "b":
            key = item["source_key"]
            digest = item["text_sha256"]
            original_hash = item["source_html_sha256"]
            if inventory[key]["sha256"] != original_hash:
                raise ValueError("Federal source inventory mismatch")
            text = item["text"]
            targets = [(names[t["criterion_id"], t["component"]], t["expected"], t["witnesses"])
                       for t in item["targets"]]
        else:
            key = item["source"]
            original_hash = observed[key]["raw_sha256"]
            bound(saved / (key + ".bin"), original_hash)
            source = bound(saved / (key + ".txt"), item["normalized_source_sha256"]).decode()
            if observed[key]["text_sha256"] != item["normalized_source_sha256"]:
                raise ValueError("Normalized source inventory mismatch")
            text = source[item["start"]:item["end"]]
            digest = item["input_sha256"]
            targets = [(t["component"], t["expected"].upper(), []) for t in item["judgments"]]
        if sha(text.encode()) != digest:
            raise ValueError(f"Source binding failed for {item['id']}")
        for cid, label, anchors in targets:
            if cid not in bench.reader.COMPONENTS or label not in ("EXPLICIT", "CONTRARY", "UNRESOLVED"):
                raise ValueError("Missing exact component or incompatible source label")
            uid = f"{group.upper()}-{item['id']}-{cid}"
            if uid in texts:
                raise ValueError(f"Duplicate target {uid}")
            texts[uid] = text
            rows.append({"id": uid, "passage": item["id"], "component": cid, "labels": [{"label": label}],
                         "input_sha256": digest, "source_key": key, "source_sha256": original_hash,
                         "url": inventory[key]["url"], "anchors": [(w["start"], w["end"]) for w in anchors]})
    return rows, texts, {"original_packet_sha256": sha(raw), "original_enrolled_passages": len(json.loads(raw)["rows"]),
                         "excluded_authored_passages": excluded}


def shared_words(text):
    words = re.findall(r"\w+", text.casefold())
    return {tuple(words[i:i + 12]) for i in range(len(words) - 11)}


def prior_passages(evidence):
    result = {}
    for packet in ("r1", "d", "e"):
        path = (ROOT / "docs/research/heldout-round-1/packet-source.json" if packet == "r1"
                else STUDY / ("packet-" + packet) / "packet.json")
        lookup = {r["id"]: r for r in read(path)["rows"]}
        sources = read(path.parent / "sources.json")
        observed = read(path.parent / "observed_receipt.json")
        texts = [json.loads(line) for line in (evidence / "reader-dev" / packet / "texts.jsonl").read_bytes().splitlines()]
        if len(texts) != len(lookup) or {r["id"] for r in texts} != set(lookup):
            raise ValueError(f"Incomplete exposure index for {packet}")
        for row in texts:
            uid = row["id"]
            if sha(row["text"].encode()) != lookup[uid]["input_sha256"]:
                raise ValueError("Earlier development passage hash mismatch")
            key = lookup[uid]["source"]
            result[f"{packet}/{uid}"] = (lookup[uid]["input_sha256"], shared_words(row["text"]),
                                         observed[key]["raw_sha256"], sources[key]["url"])
    return result


def classified(rows, texts, predictions):
    if len(predictions) != len(rows) or [p["id"] for p in predictions] != [r["id"] for r in rows]:
        raise ValueError("Prediction enrollment differs")
    results = []
    for row, pred in zip(rows, predictions):
        result = ev.score_row(row, texts[row["id"]], pred)
        item = {k: result[k] for k in ("id", "expected", "predicted", "match", "wrong_firm", "issues")}
        witnesses = result["witnesses"]
        item["exact_quotes"] = [sum(w["exact"] for w in witnesses), len(witnesses)]
        if row["anchors"] and result["match"] and result["expected"] in ev.DECISIVE:
            polarity = "support" if result["expected"] == "EXPLICIT" else "contrary"
            text = texts[row["id"]]
            strength = 0
            for a, b in row["anchors"]:
                width = sum(not char.isspace() for char in text[a:b])
                for w in witnesses:
                    if not w["exact"] or w["polarity"] != polarity:
                        continue
                    overlap = sum(not c.isspace() for c in text[max(a, w["start"]):min(b, w["end"])])
                    strength = max(strength, overlap / width)
            item["reference_overlap"] = {"any": strength > 0, "at_least_half": strength >= .5, "full": strength == 1}
        results.append(item)
    return results


def run_profile(folder, rows, texts, profile, mode):
    records = folder / (profile + ".records.jsonl")
    frozen = folder / (profile + ".predictions.json")
    if records.exists() and not frozen.exists():
        raise ValueError(f"An interrupted recording is present. Preserve it and choose a new output directory: {records}")
    # Raw source text and model records stay in the explicitly supplied local evidence directory.
    settings = {k: v for k, v in bench.reader.OPTIONS.items() if k != "num_predict"}
    if mode == "run" and not records.exists():
        backend = mb.OllamaBackend(MODEL, options=settings)
        cache = [folder / (PROFILES[0] + ".records.jsonl")] if profile == PROFILES[1] else []
        backend = mb.RecordingBackend(mb.ReuseLocalAnswers(backend, cache), records)
    else:
        backend = mb.ReplayBackend(records)
    identity = {k: backend.identity()[k] for k in ("model", "model_digest", "runtime", "version", "options")}
    if (identity["model"], identity["model_digest"], identity["version"]) != (MODEL, WEIGHTS, "0.40.21"):
        raise ValueError("The registered model digest or Ollama version differs")
    def predictions(transport):
        return bench.run({"rows": rows}, texts, lambda path, cid: bench.PROFILES[profile](path, cid, transport))
    live = predictions(backend)
    replay = predictions(mb.ReplayBackend(records))
    if live != replay:
        raise ValueError(f"Predictions differ on offline replay for {profile}")
    data = bench.reader.encoded(live)
    if mode == "replay" or frozen.exists():
        if frozen.read_bytes() != data:
            raise ValueError("Stored predictions differ from the exact replay")
    else:
        frozen.write_bytes(data)
    return {"model": identity, "records_sha256": sha(records.read_bytes()), "prediction_sha256": sha(data),
            "rows": classified(rows, texts, live)}


def performance(rows):
    firm = [r for r in rows if r["predicted"] in ev.DECISIVE]
    decisive = [r for r in rows if r["expected"] in ev.DECISIVE]
    unresolved = [r for r in rows if r["predicted"] == "UNRESOLVED"]
    anchors = [r["reference_overlap"] for r in rows if "reference_overlap" in r]
    result = {"exact": [sum(r["match"] for r in rows), len(rows)],
              "wrong_firm": [sum(r["wrong_firm"] for r in firm), len(firm)],
              "decisive_recall": [sum(r["match"] for r in decisive), len(decisive)],
              "unresolved_precision": [sum(r["match"] for r in unresolved), len(unresolved)],
              "review": sum(r["predicted"] == "REVIEW" for r in rows),
              "unavailable": sum(r["predicted"] == "UNAVAILABLE" for r in rows),
              "exact_quotes": [sum(r["exact_quotes"][i] for r in rows) for i in (0, 1)]}
    if anchors:
        result["reference_anchors_given_correct_direction"] = {
            k: [sum(a[k] for a in anchors), len(anchors)] for k in ("any", "at_least_half", "full")}
    return result


def compact(entry, group):
    profiles = entry["profiles"]
    reference, candidate = [profiles[p]["rows"] for p in PROFILES]
    entry["judgments"] = [[r["id"], r["expected"], r["predicted"], c["predicted"]] for r, c in zip(reference, candidate)]
    entry["corrected"] = [r["id"] for r, c in zip(reference, candidate) if not r["match"] and c["match"]]
    entry["regressed"] = [r["id"] for r, c in zip(reference, candidate) if r["match"] and not c["match"]]
    for profile in profiles.values():
        rows = profile.pop("rows")
        profile["performance"] = performance(rows)
        profile["by_reference_label"] = {k: [sum(r["match"] for r in rows if r["expected"] == k),
                                             sum(r["expected"] == k for r in rows)]
                                          for k in ("EXPLICIT", "CONTRARY", "UNRESOLVED")}
        profile["by_predicted_label"] = {k: sum(r["predicted"] == k for r in rows)
                                          for k in sorted({r["predicted"] for r in rows})}
        if group == "b":
            repeated = set(read(STUDY / "packet-b/overlap-audit.json")["same_US_Code_sections_across_release_editions"])
            profile["section_disjoint_from_A"] = performance([r for r in rows if r["id"].split("-")[1] not in repeated])
        if group == "c":
            excluded = {"C05", "C08", "C10", "C14"}
            profile["original_scope_sensitivity"] = performance([r for r in rows if r["id"].split("-")[1] not in excluded])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("enroll", "run", "replay"))
    parser.add_argument("evidence", type=Path, help="Existing private .local-evidence root")
    parser.add_argument("output", type=Path, help="Private run directory, also used for temporary files")
    args = parser.parse_args()
    # Only the frozen implementation and original source manifests may supply this audit.
    subprocess.run(["git", "diff", "--quiet", FROZEN, "--", "scripts", "laif_spec.py",
                    "docs/research/operative-proficiency-20261129", "docs/research/heldout-round-1"], cwd=ROOT, check=True)
    args.output.mkdir(parents=True, exist_ok=True)
    tempfile.tempdir = str(args.output.resolve())
    result = {"frozen_reader": FROZEN, "packets": {}}
    prior = prior_passages(args.evidence)
    earlier_groups = {}
    for group in "abc":
        rows, texts, entry = enroll(group, args.evidence)
        result["packets"][group] = entry
        entry["targets"] = len(rows)
        entry["source_count"] = len({r["source_key"] for r in rows})
        entry["passage_count"] = len({r["passage"] for r in rows})
        entry["passages"] = {}
        for row in rows:
            rid = row["passage"]
            if rid in entry["passages"]:
                continue
            words = shared_words(texts[row["id"]])
            entry["passages"][rid] = {**{k: row[k] for k in ("source_key", "source_sha256", "input_sha256")},
                                     "earlier_exact_passages": [i for i, v in prior.items() if v[0] == row["input_sha256"]],
                                     "shared_12_word_passages": [i for i, v in prior.items() if words & v[1]],
                                     "same_source_bytes_or_url": [i for i, v in prior.items() if
                                         v[2] == row["source_sha256"] or v[3] == row["url"]],
                                     "shared_12_words_with_prior_abc": [i for i, w in earlier_groups.items() if words & w]}
        earlier_groups.update({f"{group}/{r['passage']}": shared_words(texts[r["id"]]) for r in rows})
        if args.action != "enroll":
            folder = args.output / group
            folder.mkdir(exist_ok=True)
            entry["profiles"] = {p: run_profile(folder, rows, texts, p, args.action) for p in PROFILES}
            print(f"Completed {group.upper()} and verified both replays", file=sys.stderr, flush=True)
            compact(entry, group)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
