"""Run the unchanged checked reader against fresh text only. No labels."""
import sys
import json
from pathlib import Path
import run_events as harness
from run_events import reader, models, swift
from scripts import laif_linked_operations as linked, laif_scope_windows as windows
sys.path.insert(0, str(harness.HERE.parent/"swift-honesty-20261228"))
import reader_run


def main(root, out, replay):
    worker = None
    if not replay:
        out.mkdir(exist_ok=False)
        opts = {k: v for k, v in reader.OPTIONS.items() if k != "num_predict"}
        worker = swift.SwiftBackend(models.DEFAULT_BASE_URL, models.DEFAULT_MODEL, options=opts,
                                    weights_sha256=models.SWIFT_PIN)
    try:
        for uid, component, text in harness.stream(root, "fresh"):
            if not uid.isalnum():
                raise ValueError("Invalid input ID")
            folder = out/uid
            path = folder/"source.txt"
            archive = folder/"calls.jsonl"
            if not replay:
                folder.mkdir()
                path.write_bytes(text.encode())
            if path.read_bytes() != text.encode():
                raise ValueError("Different input")
            backend = windows.WindowReplay(archive) if replay else models.RecordingBackend(worker, archive)
            row = dict(id=uid, input_sha256=reader.sha(text.encode()), component=component)
            try:
                receipt = reader_run.whole(linked.read_with_backend, path, component, backend)
                pred = reader_run.bench.to_prediction(row, text, receipt)
            except (ValueError, models.BackendError) as exc:
                pred = dict(row, label="UNAVAILABLE", error=str(exc), witnesses=[])
            saved = folder/"prediction.json"
            if replay:
                if backend.used != backend.records.keys() or models.canonical(pred) != saved.read_bytes():
                    raise ValueError("Replay changed")
            else:
                saved.write_bytes(models.canonical(pred))
            print(uid, pred["label"], len(pred["witnesses"]), flush=True)
    finally:
        if worker:
            worker.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), "--replay" in sys.argv[3:])
