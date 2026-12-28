"""Inspect passage relationships or recover earlier anchors from an archived Swift reading."""
import argparse
import json
from pathlib import Path

from scripts import laif_evidence_chain as chain


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate JSON key.")
    return result


def questions():
    """Use the real reader brief. Importing it does not start a model."""
    from scripts import laif_linked_operations as linked
    return {key: dict(component=key, function=guide["function"], scope=rule)
            for key in linked.guide.COMPONENT_GUIDE
            for guide, rule in [linked.linked_scope(key)]}


def _replay(path, receipt, archive, schema):
    from scripts import laif_reading_context as saved

    text, original = saved.reader.read_source(path)
    parts = saved.verified_parts(path, json.loads(receipt.read_bytes(), object_pairs_hook=_unique), archive)
    index = chain.Index(text, schema=schema)
    answer = []
    for part in parts:
        if part["source"]["source_sha256"] != original:
            raise ValueError("Changed source file.")
        window = saved.build(text, part)["window"]
        final, prior = [], []
        known = set()

        def add(items, stage, destination):
            for item in items:
                a, b = item["start_offset"], item["end_offset"]
                span = index.span(a, b)
                side = item["direction"]
                if (side not in ("EXPLICIT", "CONTRARY") or not window[0] <= a < b <= window[1]
                        or span["quote"] != item["exact_quote"]):
                    raise ValueError("Invalid archived selection.")
                key = side, a, b
                if key not in known:
                    known.add(key)
                    destination.append(dict(span, direction=side, stage=stage,
                                            passages=[j+1 for j in index.ctx.overlaps(a, b)]))

        add(part["reading"]["witnesses"], "selected", final)
        add(part["linked_operations"]["prior_reading"]["witnesses"], "prior", prior)
        add(part.get("prior_reading", {}).get("witnesses", []), "initial", prior)
        for stage in ("matched_provisions", "provision_cases", "source_fact_checks", "final_scope",
                      "effect_discovery", "scope_audit", "exception_scope"):
            for field in ("initial_reading", "prior_reading", "independent_reading"):
                add(part.get(stage, {}).get(field, {}).get("witnesses", []), stage+"."+field, prior)
        add(part.get("matched_provisions", {}).get("candidates", {}).values(), "candidate", prior)
        for candidate in prior:
            candidate["opposes_selected_wording"] = any(
                candidate["direction"] != current["direction"] and
                max(candidate["start"], current["start"]) < min(candidate["end"], current["end"])
                for current in final)
        ids = sorted({j for anchor in final+prior for j in anchor["passages"]})
        answer.append(dict(window=list(window), component=part["component_id"], selected=final,
                           earlier_only=prior, passages=ids, between=index.between(final)))
    if saved.reader.sha(path.read_bytes()) != original:
        raise ValueError("Source changed during reconstruction.")
    ids = sorted({i for window in answer for i in window["passages"]})
    return dict(schema="laif.selection-history.v1" if schema == chain.LEGACY else "laif.selection-history.v2",
                question=questions()[parts[0]["component_id"]],
                status="Not yet judged",
                warning="Earlier selections can include rejected claims. Check each against the source.",
                source_sha256=original, text_sha256=index.packet["text_sha256"], windows=answer,
                details=[index.trace([i])["anchors"][0] for i in ids], partial=index.ctx.partial)


def build(path, selected, receipt=None, archive=None, component=None, *, schema=chain.SCHEMA):
    if receipt:
        if selected or component:
            raise ValueError("Choose either numbered passages or a receipt.")
        return _replay(path, receipt, archive, schema)
    if archive:
        raise ValueError("A call archive needs its matching receipt.")
    from scripts.laif_provision_review import prepare
    text, packet = prepare(path)
    result = chain.Index(text, packet, schema=schema).trace(selected)
    if component is not None:
        if not isinstance(component, str) or component not in questions():
            raise ValueError("Unknown component.")
        result["question"] = questions()[component]
    if "extraction_limits" in packet:
        result["extraction_limits"] = packet["extraction_limits"]
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--passages", type=int, nargs="+")
    p.add_argument("--component")
    p.add_argument("--receipt", type=Path)
    p.add_argument("--archive", type=Path)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", type=Path)
    mode.add_argument("--verify", type=Path)
    args = p.parse_args(argv)
    supplied = None
    selection = args.passages
    if args.verify:
        supplied = json.loads(args.verify.read_bytes(), object_pairs_hook=_unique)
        if not isinstance(supplied, dict):
            raise ValueError("A review must be an object.")
        if selection is None and not args.receipt:
            selection = supplied.get("selected")
        if not args.component and not args.receipt and "question" in supplied:
            if not isinstance(supplied["question"], dict):
                raise ValueError("Invalid question.")
            args.component = supplied["question"].get("component")
    legacy = "laif.selection-history.v1" if args.receipt else chain.LEGACY
    schema = chain.LEGACY if supplied and supplied.get("schema") == legacy else chain.SCHEMA
    result = build(args.source, selection, args.receipt, args.archive, args.component, schema=schema)
    if args.verify:
        if json.dumps(result, sort_keys=True) != json.dumps(supplied, sort_keys=True):
            raise ValueError("Review differs from its reconstruction.")
        if schema == chain.LEGACY:
            print("Historical v1. Qualifier hints can end early. Reopen the original text for current hints.")
        print("Exact reconstruction. Meaning still requires review.")
    else:
        with args.write.open("x", encoding="utf8", newline="\n") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write("\n")


if __name__ == "__main__":
    main()
