"""Freeze first-three and linked visibility on blind inputs. No reference access."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from scripts import laif_document_reasoning as review


def predict(row, fallback=False):
    packet = review.analyse(row["text"])
    review.verify(row["text"], packet)
    index = review.Context(packet)
    leads = review.leads(packet, row["component"])[:3]
    if fallback:
        leads = [s["unit"] for s in review.review_queue(packet, row["component"])[:3]]
    selected = []
    linked = []
    for i in leads:
        u = packet["units"][i]
        selected.append([u["start"], u["end"]])
        for part in index.inspect(*selected[-1])["parts"]:
            v = packet["units"][part["unit"]]
            linked.append([v["start"], v["end"]])
    return dict(id=row["id"], component=row["component"], text_sha256=packet["text_sha256"],
                first=selected, linked=linked, truncated=packet["graph"]["truncated"])


if __name__ == "__main__":
    rows = [predict(json.loads(s), "--fallback" in sys.argv[3:]) for s in Path(sys.argv[1]).read_bytes().splitlines()]
    with Path(sys.argv[2]).open("x", encoding="utf8", newline="\n") as f:
        for row in rows:
            print(json.dumps(row, sort_keys=True), file=f)
