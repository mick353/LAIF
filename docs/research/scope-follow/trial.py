"""A recorded local trial. Never read labels in this process."""
import argparse
import json
from pathlib import Path
import roles
import frames
import choices
from functools import partial

READERS = {"roles": roles.read, "frames": frames.read, "named": choices.read,
           "reverse": partial(choices.read, visible=False, reverse=True),
           "named_reverse": partial(choices.read, reverse=True)}
import run
from run import mb, local, swift


def inputs(root, group):
    if group == "prior":
        for name in ("transfer", "fresh", "development", "previous"):
            yield from run.cases(root, name)
    elif group == "pairs":
        for uid, _, text in run.cases(root, "pairs"):
            for k, c in roles.matrix.COLUMNS.items():
                yield uid+"-"+k, c, text
    elif group in ("blind", "followup"):
        folder = "fresh" if group == "blind" else "followup"
        path = root/"scope-follow"/folder/"inputs.jsonl"
        for line in path.read_bytes().splitlines():
            obj = json.loads(line, object_pairs_hook=roles.matrix.unique)
            yield obj["id"], obj["component"], obj["text"]
    else:
        raise ValueError("Unknown group")


def cases(root, group):
    rows = list(inputs(root, group))
    if (len(rows) != {"prior": 63, "pairs": 36, "blind": 24, "followup": 12}[group]
            or len({uid for uid, _, _ in rows}) != len(rows)
            or any(not uid.replace("-", "").isalnum() or not uid.isascii() or c not in roles.QUESTIONS
                   or not text.strip() or len(text.encode()) > local.MAX_SOURCE_BYTES for uid, c, text in rows)):
        raise ValueError("Invalid case list")
    return rows


def execute(out, uid, component, text, worker, reader):
    if worker:
        out.mkdir(parents=True, exist_ok=False)
    path = out/"calls.jsonl"
    backend = mb.RecordingBackend(worker, path) if worker else run.AuditReplay(path)
    try:
        answer = reader(text, component, backend)
    except (ValueError, mb.BackendError) as exc:
        answer = dict(component=component, input_sha256=mb.sha(text.encode()),
                      label="UNAVAILABLE", witnesses=[], error=str(exc))
    data = mb.canonical(dict(id=uid, **answer))
    file = out/"prediction.json"
    if worker:
        file.write_bytes(data)
    elif file.read_bytes() != data or backend.used != backend.records.keys():
        raise ValueError("Replay mismatch")
    return answer


def main(args):
    rows = [(g, *r) for g in args.groups for r in cases(args.root, g)]
    worker = None
    if not args.replay:
        args.out.mkdir(exist_ok=False)
    opts = {k: v for k, v in local.OPTIONS.items() if k != "num_predict"}
    try:
        if not args.replay:
            worker = swift.SwiftBackend(mb.DEFAULT_BASE_URL, mb.DEFAULT_MODEL, options=opts,
                                        weights_sha256=mb.SWIFT_PIN)
        for i, (g, uid, component, text) in enumerate(rows, 1):
            for name in args.methods:
                if name in ("reverse", "named_reverse") and g != "pairs":
                    continue
                path = args.out/g/uid/name
                if name in ("default", "decision"):
                    r = run.execute(path, uid, component, text, name, worker)
                else:
                    r = execute(path, uid, component, text, worker, READERS[name])
                print(i, g, uid, name, "error" if r.get("error") else "ok", flush=True)
    finally:
        if worker:
            worker.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("groups", nargs="+", choices=["prior", "pairs", "blind", "followup"])
    p.add_argument("--methods", nargs="+", choices=["decision", "default", *READERS], default=["roles"])
    p.add_argument("--replay", action="store_true")
    main(p.parse_args())
