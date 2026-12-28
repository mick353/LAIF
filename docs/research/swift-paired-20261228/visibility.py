"""Audit how much of the reference a reviewer can locate. Does not score the reader for release."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

import verify_overlays as study
from scripts import laif_reader_eval as ev
from scripts import laif_reading_context as view
from scripts import laif_citation_context as context
import proof
import evidence_view


def visible(prediction, text, parts):
    original = prediction["witnesses"]
    yield "witnesses", original
    if prediction["label"] not in ev.DECISIVE:
        for key in ("joined", "anchors", "linked", "surrounding"):
            yield key, original
        return
    yield "joined", proof.group(original, text)

    def interval(direction, bounds):
        a, b = bounds
        return dict(start=a, end=b, quote=text[a:b],
                    polarity="support" if direction=="EXPLICIT" else "contrary")

    anchors, links, blocks = [], [], []
    for part in parts:
        data = view.build(text, part)
        units = context.local_units(text, data["window"])
        for card in data["cards"]:
            direction = card["direction"]
            anchors.append(interval(direction, card["envelope"]))
            links.extend(interval(direction, link) for link in card["linked"])
            for span in [card["envelope"], *card["linked"]]:
                blocks.append(interval(direction, context.expand(span, units)))
    yield "anchors", proof.group(anchors, text)
    yield "linked", proof.group(anchors+links, text)
    yield "surrounding", proof.group(blocks, text)


def measure(directory):
    stats = defaultdict(Counter)
    for n, (folder, name) in study.run.R.items():
        source = directory / folder.name
        paths = [source/name, source/"blind/inputs.jsonl"]
        frozen = study.read(study.HERE/"metrics.json")["packets"][n]
        study.check([sha256(p.read_bytes()).hexdigest() for p in paths] == frozen[:2], "Inputs changed.")
        packet = study.read(paths[0])
        texts = {row["id"]: row["text"] for row in ev.read_jsonl(paths[1])}
        ev.validate_packet(packet, texts)
        for row in packet["rows"]:
            uid = row["id"]
            text = texts[uid]
            pair = directory / "paired28" / n / uid
            path = pair/(uid+".txt")
            study.check(path.read_bytes() == text.encode(), "Source changed.")
            receipt = study.read(directory/"takeover28"/"traces"/n/(uid+".json"))
            parts = view.verified_parts(path, receipt, pair/"checked-linked-operations.jsonl")
            base = study.read(pair/"checked-linked-operations.json")["pred"]
            study.check(study.run.bench.to_prediction(row, text, receipt)==base, "Prediction changed.")
            alternative = evidence_view.evidence_view(row, text)
            for tag, citations in visible(base, text, parts):
                projection = dict(base, witnesses=citations)
                proof.verify(projection, text)
                result = ev.score_row(row, text, projection)
                positions = {(w["polarity"], i) for w in citations for i in range(w["start"], w["end"])}
                stats[tag].update(rows=1, complete=result["grounded"], characters=len(positions),
                                  alternate=evidence_view.complete(alternative, result, text))
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    for key, counts in measure(parser.parse_args().directory).items():
        print(key, dict(counts))
