"""Build a text-free numerical receipt from finished, disclosed development runs."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts.laif_model_backend import ReplayBackend
from scripts.laif_local_read import COMPONENTS


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check_document(directory, case, variant, label, *, saved_replay, extension=".md"):
    """Tie each counted label to the actual source and sealed model answers."""
    prefix = directory / (case["id"] + "-" + variant)
    live = read(Path(str(prefix) + ("-ollama.json" if saved_replay else ".json")))
    records = ReplayBackend(prefix.with_suffix(".jsonl"))
    if live["method"]["model_digest"] != records.identity()["model_digest"]:
        raise ValueError(f"Model digest differs for {prefix}")
    raw = (directory / (case["id"] + extension)).read_bytes()
    if (raw.decode().replace("\r\n", "\n") != case["source"] or
            sha(raw) != live["source"]["source_sha256"] or live["reading"]["label"] != label or
            live["component_id"] != case["component"] or
            (live["source"]["start_line"], live["source"]["end_line"]) != (case["first"], case["last"])):
        raise ValueError(f"Document judgement differs from the counted case in {prefix}")
    for witness in live["reading"]["witnesses"]:
        if case["source"][witness["start_offset"]:witness["end_offset"]] != witness["exact_quote"]:
            raise ValueError(f"Quotation differs for {prefix}")
    if saved_replay:
        replay = read(Path(str(prefix) + "-replay.json"))
        if (any(live[k] != replay[k] for k in ("source", "reading")) or
                live["method"]["request_sha256"] != replay["method"]["request_sha256"]):
            raise ValueError(f"Document replay differs for {prefix}")
    return live


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run", type=Path)
    ap.add_argument("previous", type=Path)
    ap.add_argument("--output", type=Path, help="Write a UTF-8, LF-terminated numerical receipt")
    args = ap.parse_args()
    result = {"packets": {}, "document_checks": {}, "checked_by_component": {}}
    rates = ("exact_match_rate", "wrong_firm_rate", "decisive_recall", "grounded_decisive_rate",
             "not_stated_precision", "review_rate", "unavailable_rate", "exact_quote_rate")
    for group in ("r1", "d", "e", "pairs"):
        runs = {}
        proposals = {}
        specs = [("original", args.previous, "operative-evidence"), ("clause", args.previous, "clause-scope"),
                 ("functional", args.run, ""), ("directional", args.run, "directional"),
                 ("mixed_recovery", args.run, "grounded"), ("entailment", args.run, "entailment"),
                 ("relations", args.run, "relations"), ("resolution", args.run, "resolve"),
                 ("visible_schema", args.run, "visible"), ("source_proof", args.run, "proof"),
                 ("application", args.run, "application"), ("inventory", args.run, "inventory"),
                 ("traced_application", args.run, "application-traced"), ("traced_inventory", args.run, "inventory-traced"),
                 ("blind_object", args.run, "object"), ("checked", args.run, "checked"),
                 ("denial_discovery", args.run, "discovery-fixed"), ("verify_denials", args.run, "denial-fixed"),
                 ("separate_denials", args.run, "separate")]
        if group == "d":
            specs.append(("medium_effort", args.previous, "reasoned-medium"))
        gold = None
        for name, parent, stem in specs:
            prefix = group + "-" + (stem + "-" if stem else "")
            replay = (parent / (prefix + "replay.jsonl")).read_bytes()
            replay_sources = {"traced_application": "application", "traced_inventory": "inventory", "separate_denials": "discovery",
                              "denial_discovery": "discovery", "verify_denials": "discovery"}
            mode = "replay" if name == "mixed_recovery" or name in replay_sources else "ollama"
            scores = read(parent / (prefix + mode + ".json"))
            if sha(replay) != scores["predictions_sha256"]:
                raise ValueError(f"Prediction digest mismatch on {prefix}")
            if mode == "ollama" and replay != (parent / (prefix + mode + ".jsonl")).read_bytes():
                raise ValueError(f"Live and replay differ on {prefix}")
            if scores != read(parent / (prefix + "replay.json")):
                raise ValueError(f"Live and replay score sheets differ on {prefix}")
            record_prefix = group + "-" + replay_sources[name] + "-" if name in replay_sources else prefix
            records = ReplayBackend(parent / (record_prefix + "records.jsonl"))
            identity = records.identity()
            identity.pop("replayed_by")
            if "model" not in result:
                result["model"] = identity
            baseline = result["model"]
            if any(identity[key] != baseline[key] for key in ("model", "model_digest", "version", "runtime")):
                raise ValueError(f"Local model identity changed in {prefix}")
            if name != "medium_effort" and identity != baseline:
                raise ValueError(f"Generation options changed in {prefix}")
            rows = scores["rows"]
            identities = [(r["id"], r["component"], r["expected"]) for r in rows]
            if gold is None:
                gold = identities
                original = {r["id"]: r for r in rows}
                packet = scores["packet_sha256"]
            if identities != gold or scores["packet_sha256"] != packet:
                raise ValueError(f"Packet or reference labels differ for {prefix}")
            def count(key):
                rate = scores["summary"][key]
                return [rate["k"], rate["n"]]
            runs[name] = {key: count(key) for key in rates}
            protocols = Counter(json.loads(line).get("method", {}).get("reading_protocol", "unavailable")
                                for line in replay.splitlines())
            runs[name].update(criteria_met=scores["pass_marks"]["all_pass"], prediction_sha256=sha(replay),
                              protocols=dict(protocols), recorded_requests=len(records.records),
                              failed_marks=[k for k, v in scores["pass_marks"]["checks"].items() if not v["pass"]],
                              corrected=[r["id"] for r in rows if r["match"] and not original[r["id"]]["match"]],
                              regressed=[r["id"] for r in rows if not r["match"] and original[r["id"]]["match"]])
            if name == "medium_effort":
                runs[name]["options"] = identity["options"]
            if name in ("mixed_recovery", "entailment", "relations"):
                proposals[name] = rows
            if name == "checked" and group in ("r1", "d", "e"):
                for component in sorted(COMPONENTS):
                    selected = [r for r in rows if r["component"] == component]
                    firm = [r for r in selected if r["predicted"] in ("EXPLICIT", "CONTRARY", "MIXED")]
                    result["checked_by_component"].setdefault(component, {})[group] = {
                        "exact": [sum(r["match"] for r in selected), len(selected)],
                        "wrong_firm": [sum(r["wrong_firm"] for r in firm), len(firm)],
                        "grounded_decisive": [sum(r["grounded"] for r in selected),
                                             sum(r["expected"] != "UNRESOLVED" for r in selected)]}
            if group == "pairs":
                by_pair = defaultdict(list)
                for row in rows:
                    by_pair[row["strata"]["pair"]].append(row["match"])
                if any(len(pair) != 2 for pair in by_pair.values()):
                    raise ValueError("Incomplete authored pair")
                runs[name]["complete_pairs"] = [sum(all(pair) for pair in by_pair.values()), len(by_pair)]
        result["packets"][group] = {"packet_sha256": packet, "runs": runs}
        same_firm, wrong = 0, []
        for rows in zip(*proposals.values(), strict=True):
            first = rows[0]
            if first["predicted"] in {"EXPLICIT", "CONTRARY", "MIXED"} and all(
                    r["predicted"] == first["predicted"] for r in rows):
                same_firm += 1
                if first["wrong_firm"]:
                    wrong.append(first["id"])
        result["packets"][group]["agreement_of_three_proposals"] = {
            "profiles": list(proposals), "unanimous_firm": same_firm, "wrong_firm_ids": wrong}
    here = Path(__file__).resolve().parent
    for name, fixture in (("document", "governing-cases"), ("transfer", "transfer-cases")):
        cases = read(args.run / (name + "-results-v2.json"))
        signed = [json.loads(s) for s in (here / (fixture + ".jsonl")).read_bytes().splitlines()]
        if [(r["id"], r["expected"]) for r in cases] != [(r["id"], r["expected"]) for r in signed]:
            raise ValueError("Document cases differ from the preregistered expectations.")
        same_input = defaultdict(Counter)
        for row in signed:
            selected = "".join(row["source"].splitlines(keepends=True)[row["first"]-1:row["last"]])
            same_input[row["component"], selected][row["expected"]] += 1
        for row, case in zip(cases, signed, strict=True):
            for variant in ("selection", "context"):
                check_document(args.run / (name + "-cases-v2"), case, variant, row[variant], saved_replay=True)
        result["document_checks"][fixture] = {
            "n": len(cases), "selection_correct": sum(r["selection"] == r["expected"] for r in cases),
            "context_correct": sum(r["context"] == r["expected"] for r in cases),
            "maximum_correct_from_identical_selections_alone": sum(max(counts.values()) for counts in same_input.values()),
            "corrected_by_context": [r["id"] for r in cases if r["selection"] != r["expected"] == r["context"]],
            "regressed_with_context": [r["id"] for r in cases if r["selection"] == r["expected"] != r["context"]],
            "context_errors": [r["id"] for r in cases if r["context"] != r["expected"]]}
    for file, version, groups in (("role-tests", "v1", ("role-cases", "transfer-cases", "governing-cases")),
                                  ("visible-contract-diagnostic", "v2", ("role-cases", "transfer-cases", "governing-cases")),
                                  ("visible-contract-transfer", "v2", ("contract-transfer",))):
        role_rows = read(args.run / (file + ".json"))
        for group in groups:
            cases = [r for r in role_rows if r["set"] == group]
            signed = [json.loads(s) for s in (here / (group + ".jsonl")).read_bytes().splitlines()]
            if [(r["id"], r["expected"]) for r in cases] != [(r["id"], r["expected"]) for r in signed]:
                raise ValueError("Source relationship cases differ from the registered expectations.")
            entry = result["document_checks"].setdefault(group, {})
            for row, case in zip(cases, signed, strict=True):
                for variant in ("operative", "relations"):
                    check_document(args.run / file, case, variant, row[variant], saved_replay=False)
            entry.update(n=len(cases), operative_correct=sum(r["operative"] == r["expected"] for r in cases))
            entry["relations_" + version] = {"correct": sum(r["relations"] == r["expected"] for r in cases),
                "errors": [r["id"] for r in cases if r["relations"] != r["expected"]]}
    for folder, fixture, variant in (("scope-proof-transfer", "scope-proof-transfer", "proof"),
                                      ("application-cases", "scope-proof-transfer", "proof"),
                                      ("prospective-cases", "independent-scope-cases", "proof"),
                                      ("inventory-cases", "clause-inventory-cases", "inventory"),
                                      ("criterion-blind", "criterion-blind-cases", "object"),
                                      ("object-transfer", "independent-scope-cases", "object"),
                                      ("criterion-blind-checked", "criterion-blind-cases", "checked"),
                                      ("object-transfer-checked", "independent-scope-cases", "checked")):
        registered = [json.loads(line) for line in (here / (fixture + ".jsonl")).read_bytes().splitlines()]
        outcomes = read(args.run / (folder + ".json"))
        metrics = {}
        for method in ("base", variant):
            correct, covered, stated, wrong_firm, firm, review = 0, 0, 0, 0, 0, 0
            for case, row in zip(registered, outcomes, strict=True):
                if (case["id"], case["expected"]) != (row["id"], row["expected"]):
                    raise ValueError("Case differs from its registered expectation.")
                live = check_document(args.run / folder, case, method, row[method], saved_replay=False, extension=".txt")
                match = row[method] == case["expected"]
                correct += match
                is_firm = row[method] in ("CONTRARY", "EXPLICIT", "MIXED")
                firm += is_firm
                wrong_firm += is_firm and not match
                review += row[method] == "REVIEW"
                if "support" in case and case["expected"] != "UNRESOLVED":
                    stated += 1
                    anchors = [(direction, anchor) for key, direction in (("support", "EXPLICIT"), ("contrary", "CONTRARY"))
                               for anchor in case[key]]
                    covered += match and all(any(w["direction"] == direction and anchor in w["exact_quote"]
                                                  for w in live["reading"]["witnesses"]) for direction, anchor in anchors)
            metrics[method] = {"exact": [correct, len(outcomes)], "wrong_firm": [wrong_firm, firm],
                               "review": [review, len(outcomes)], "correct_and_contains_registered_anchors": [covered, stated]}
        result["document_checks"][folder] = {"source_sha256": sha((here / (fixture + ".jsonl")).read_bytes()),
                                             "methods": metrics, "outcomes": outcomes}
    for folder in ("full-document-proof", "full-document-object", "full-document-checked"):
        rows = read(args.run / (folder + ".json"))
        cases = [json.loads(line) for fixture in ("governing-cases", "transfer-cases")
                 for line in (here / (fixture + ".jsonl")).read_bytes().splitlines()]
        for row, case in zip(rows, cases, strict=True):
            receipt = read(args.run / folder / (row["id"] + ".json"))
            records = ReplayBackend(args.run / folder / (row["id"] + ".jsonl"))
            source = (args.run / (row["group"] + "-cases-v2") / (row["id"] + ".md")).read_bytes()
            if (case["id"] != row["id"] or source.decode().replace("\r\n", "\n") != case["source"]
                    or case["expected"] != row["expected"] or row["proof"] != receipt["reading"]["label"]
                    or row["source_sha256"] != sha(source) or receipt["source"]["source_sha256"] != sha(source)
                    or receipt["method"]["model_digest"] != records.identity()["model_digest"]):
                raise ValueError(f"Full document scope check changed in {folder}.")
        result["document_checks"][folder] = {group: [sum(r["expected"] == r["proof"] for r in rows if r["group"] == group),
                                                    sum(r["group"] == group for r in rows)] for group in ("document", "transfer")}
    families = [json.loads(line)["component"] for line in (here / "additional-components.jsonl").read_bytes().splitlines()]
    untested = {key for key, groups in result["checked_by_component"].items()
                if all(counts["exact"][1] == 0 for counts in groups.values())}
    if set(families) != untested or len(families) != len(untested):
        raise ValueError("The authored component check differs from the unmeasured components.")
    packet = (args.run / "component-families/packet.json").read_bytes()
    family_runs = {}
    for name in ("original", "checked"):
        prefix = "other-components-" + name
        scores = read(args.run / (prefix + "-ollama.json"))
        replay = (args.run / (prefix + "-replay.jsonl")).read_bytes()
        if (scores != read(args.run / (prefix + "-replay.json")) or scores["packet_sha256"] != sha(packet)
                or replay != (args.run / (prefix + "-ollama.jsonl")).read_bytes()
                or sha(replay) != scores["predictions_sha256"]):
            raise ValueError("The authored component predictions do not reproduce.")
        backend = ReplayBackend(args.run / (prefix + "-records.jsonl"))
        family_runs[name] = {"rates": {metric: scores["summary"][metric] for metric in rates},
                             "prediction_sha256": sha(replay), "model_digest": backend.identity()["model_digest"]}
    result["additional_component_checks"] = {"packet_sha256": sha(packet), "components": families,
                                             "scope": "Four authored verdict cases per component", "runs": family_runs}
    output = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_bytes(output.encode("utf-8"))
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
