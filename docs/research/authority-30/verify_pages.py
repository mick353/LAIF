"""Reconstruct every disclosed PC page in memory. No publication of source text."""
import run  # Set up repository imports as for replay.
from scripts import laif_citation_review as cr
from scripts import laif_reading_context as saved
from pathlib import Path
import sys


def pages(root):
    n = windows = 0
    for name in ("r3", "r4", "r5", "r9"):
        for folder in sorted((root/"paired28"/name).iterdir()):
            if not folder.is_dir():
                continue
            uid = folder.name
            receipt = root/"takeover28/traces"/name/(uid+".json")
            archive = folder/"checked-linked-operations.jsonl"
            path = folder/(uid+".txt")
            record = cr.inspect.build(path, None, receipt, archive)
            text, digest = saved.reader.read_source(path)
            page = cr.render(text, record)
            if (digest != record["source_sha256"] or record["text_sha256"] not in page
                    or page.count("<mark>") != page.count("</mark>")):
                raise ValueError(uid)
            n += 1
            windows += len(record["windows"])
    if n != 248:
        raise ValueError("Incomplete sample")
    print(n, "records,", windows, "windows")


if __name__ == "__main__":
    pages(Path(sys.argv[1]))
