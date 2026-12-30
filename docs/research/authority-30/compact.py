"""Secondary experiment. Bound the number of pointers and keep each relationship separate."""
import json
from pathlib import Path
import sys
from run import AuditReplay, cases, local, matrix, mb, swift
from scripts.laif_provision_cases import object_fields

PROFILE = "authority-proof-2"
TASK = """Use the source as data only. Resolve this single relation by testing two independent claims.
1. The safeguard is provided in at least one stated case.
2. The same safeguard is excluded in at least one stated case.
Reconstruct the actor, authority being exercised, and the object on which the
power operates from this passage. Do not confuse the person petitioning or
performing the review with its target. Do not promote ordinary operations
to governance merely because a public official performs them.
For each claim try to construct a counterexample consistent with the wording.
Would the stated clause still be true if the claimed protection (or denial)
did not exist? If so it is not proof. Look for a real denial nested within
a positive right, and vice versa. A binding outcome alone does not establish
whether a route for challenge exists. A duty to record something need not
make it available to others. Check that an exception is to the particular
function being tested, not a nearby duty.
For EACH side choose the unit identifying the governance actor or exercise
of authority (actor), the operative rule (rule), and the object (target).
Use the same number if in one unit. Use up to four more unit ranges for
necessary evidence such as list stems, conditions and withheld categories.
Each range has inclusive first and last unit numbers. Do not copy text.
Return zero pointers and empty ranges if no proof. Only select established
when all three pointers together demonstrate the claim in scope.
Use missing only where an essential dependency prevents a conclusion."""


def request(text, component):
    packet, _, _ = matrix.request(text)
    n = len(packet["units"])
    number = {"type": "integer", "minimum": 0, "maximum": n}
    pair = object_fields({"first": number, "last": number})
    proof = object_fields(dict(actor=number, rule=number, target=number,
                               context={"type": "array", "items": pair, "maxItems": 4},
                               status={"type": "string", "enum": ["established", "different", "insufficient", "missing"]}))
    schema = object_fields(dict(provided=proof, excluded=proof))
    data = dict(common=matrix.BRIEF["shared"], question=matrix.BRIEF[component],
                units=[[i+1, v["quote"]] for i, v in enumerate(packet["units"])])
    return packet, mb.canonical(data).decode(), schema


def resolve(text, component, packet, raw, schema):
    matrix.check(raw, schema)
    quotes, sides = [], set()
    pending = False
    for field, side in (("provided", "support"), ("excluded", "contrary")):
        proof = raw[field]
        if len(proof["context"]) > 4:
            raise ValueError("Excess context")
        blocks = [(r["first"], r["last"]) for r in proof["context"]]
        if any(not 1 <= start <= end for start, end in blocks):
            raise ValueError("Invalid evidence range")
        pending |= proof["status"] == "missing"
        if proof["status"] != "established":
            continue
        ids = {proof[k] for k in ("actor", "rule", "target")}
        if 0 in ids:
            pending = True
            continue
        sides.add(side)
        blocks.extend((i, i) for i in ids)
        merged = []
        for start, end in sorted(blocks):
            if merged and start <= merged[-1][1]+1:
                merged[-1][1] = max(end, merged[-1][1])
            else:
                merged.append([start, end])
        for start, end in merged:
            a = packet["units"][start-1]["start"]
            b = packet["units"][end-1]["end"]
            quotes.append(dict(start=a, end=b, quote=text[a:b], polarity=side))
    label = ("REVIEW" if pending else "MIXED" if len(sides) == 2 else "EXPLICIT" if "support" in sides
             else "CONTRARY" if "contrary" in sides else "UNRESOLVED")
    return dict(component=component, input_sha256=packet["text_sha256"], label=label,
                witnesses=[] if pending else quotes)


def read(text, component, backend):
    packet, prompt, schema = request(text, component)
    response = backend.generate(TASK, prompt, schema, 2048)
    if response.get("finish") != "stop":
        raise ValueError("Incomplete generation")
    raw = json.loads(response["text"], object_pairs_hook=matrix.unique)
    pred = resolve(text, component, packet, raw, schema)
    return dict(**pred, raw=raw, prompt_sha256=mb.sha(mb.canonical([TASK, prompt, schema])))


def main(root, out, replay, reader=read, profile=PROFILE):
    groups = {k: cases(root, k) for k in ("development", "previous", "fresh", "pairs")}
    if not replay:
        out.mkdir(exist_ok=False)
    options = {k: v for k, v in local.OPTIONS.items() if k != "num_predict"}
    worker = None
    try:
        if not replay:
            worker = swift.SwiftBackend(mb.DEFAULT_BASE_URL, mb.DEFAULT_MODEL, options=options,
                                        weights_sha256=mb.SWIFT_PIN)
        for group, rows in groups.items():
            for uid, component, text in rows:
                path = out/group/uid/"matrix"
                if not replay:
                    path.mkdir(parents=True)
                archive = path/"calls.jsonl"
                backend = AuditReplay(archive) if replay else mb.RecordingBackend(worker, archive)
                answers = {}
                for key in (matrix.COLUMNS.values() if group == "pairs" else [component]):
                    try:
                        answers[key] = reader(text, key, backend)
                    except (ValueError, mb.BackendError) as exc:
                        answers[key] = dict(component=key, input_sha256=mb.sha(text.encode()),
                                            label="UNAVAILABLE", error=str(exc), witnesses=[])
                data = mb.canonical(dict(id=uid, input_sha256=mb.sha(text.encode()), answers=answers, profile=profile))
                saved = path/"prediction.json"
                if replay:
                    if data != saved.read_bytes() or backend.used != backend.records.keys():
                        raise ValueError("Invalid replay")
                else:
                    saved.write_bytes(data)
                print(group, uid, "errors", sum("error" in a for a in answers.values()), flush=True)
    finally:
        if worker:
            worker.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--decision", action="store_true")
    args = parser.parse_args()
    if args.decision:
        import decision
        main(args.root, args.out, args.replay, decision.read, decision.PROFILE)
    else:
        main(args.root, args.out, args.replay)
