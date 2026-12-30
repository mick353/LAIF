"""Read only passage text and component IDs. Record or replay through the pinned Swift backend."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from scripts import laif_local_read as local, laif_model_backend as mb, laif_swift_backend as swift
from scripts import laif_linked_operations as linked, laif_scope_windows as windows
from scripts import laif_reader_benchmark as bench
import matrix


class AuditReplay(windows.WindowReplay):
    """A sealed refusal or failed generation must also be consumed and reproduced."""

    def generate(self, system, prompt, schema, max_tokens):
        try:
            return super().generate(system, prompt, schema, max_tokens)
        except mb.BackendError:
            key = mb.request_digest(mb._request(self._identity, system, prompt, schema, max_tokens))
            if key in self.records and "backend_error" in self.records[key]["response"]:
                self.used.add(key)
            raise


def inputs(root, group):
    if group == "development":
        for name in ("r3", "r4", "r5", "r9"):
            for folder in sorted((root/"paired28"/name).iterdir()):
                if not folder.is_dir():
                    continue
                uid = folder.name
                record = json.loads((root/"takeover28/traces"/name/(uid+".json")).read_bytes())
                component = record["component_id"]
                if component in matrix.COLUMNS.values():
                    text = (folder/(uid+".txt")).read_bytes().decode()
                    if mb.sha(text.encode()) != record["source"]["extracted_text_sha256"]:
                        raise ValueError("Wrong development input")
                    yield uid, component, text
    else:
        folder = root/"reasoning-28b/fresh" if group == "previous" else root/"authority-30"/group
        for data in (folder/"inputs.jsonl").read_bytes().splitlines():
            r = json.loads(data, object_pairs_hook=matrix.unique)
            if group != "previous" or r["component"] in matrix.COLUMNS.values():
                yield r["id"], r["component"], r["text"]


def cases(root, group):
    rows = list(inputs(root, group))
    if (len(rows) != {"development": 25, "fresh": 16, "pairs": 12, "previous": 10, "transfer": 12}[group]
            or len({r[0] for r in rows}) != len(rows)
            or any(not uid.replace("-", "").isalnum() or c not in matrix.COLUMNS.values()
                   or not t.strip() or len(t.encode()) > local.MAX_SOURCE_BYTES for uid, c, t in rows)):
        raise ValueError("Wrong sample or input too long")
    return rows


def execute(path, uid, component, text, kind, worker):
    replay = worker is None
    if not replay:
        path.mkdir(parents=True, exist_ok=False)
        (path/"source.txt").write_bytes(text.encode())
    source = path/"source.txt"
    if source.read_bytes() != text.encode():
        raise ValueError("Source changed")
    archive = path/"calls.jsonl"
    backend = AuditReplay(archive) if replay else mb.RecordingBackend(worker, archive)
    row = dict(id=uid, component=component, input_sha256=mb.sha(text.encode()))
    try:
        if kind == "default":
            receipt = linked.read_with_backend(source, component, backend)
            result = bench.to_prediction(row, text, receipt)
        elif kind == "decision":
            import decision
            result = dict(id=uid, **decision.read(text, component, backend))
        else:
            result = dict(row, **matrix.read(text, backend))
    except (ValueError, mb.BackendError) as exc:
        result = dict(row, label="UNAVAILABLE", error=str(exc), witnesses=[])
    encoded = mb.canonical(result)
    saved = path/"prediction.json"
    if replay:
        if saved.read_bytes() != encoded or backend.used != backend.records.keys():
            raise ValueError("Different replay or unused requests")
    else:
        saved.write_bytes(encoded)
    return result


def main(args):
    requests = [(group, *case) for group in args.groups for case in cases(args.root, group)]
    if not args.replay:
        args.out.mkdir(exist_ok=False)
    opts = {k: v for k, v in local.OPTIONS.items() if k != "num_predict"}
    worker = None
    try:
        if not args.replay:
            worker = swift.SwiftBackend(mb.DEFAULT_BASE_URL, mb.DEFAULT_MODEL, options=opts,
                                        weights_sha256=mb.SWIFT_PIN)
        for index, (group, uid, component, text) in enumerate(requests, 1):
            readers = {"transfer": ["decision", "default"], "fresh": ["matrix", "default"]}
            for kind in readers.get(group, ["matrix"]):
                r = execute(args.out/group/uid/kind, uid, component, text, kind, worker)
                print(index, len(requests), group, uid, kind, "unavailable" if r.get("error") else "recorded",
                      flush=True)
    finally:
        if worker:
            worker.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("groups", nargs="+", choices=["development", "previous", "fresh", "pairs", "transfer"])
    p.add_argument("--replay", action="store_true")
    main(p.parse_args())
