"""Convert existing study material into the common reader-evaluation format.

* ``packet``: a sealed passage packet in the packet D/E layout (rows with
  ``id, component, expected, input_sha256, gold``) becomes a
  ``laif.reader-eval-packet.v1`` file. Pass marks are copied only from an
  explicit JSON file, so none are invented after the fact.
* ``replay``: a ``replay_rules.py``/``replay_external.py`` result file becomes
  prediction JSONL for one route (``document`` or ``eligible_text``). Witness
  quotes are recovered from the local texts only when the recorded hash matches.
  A route that withheld judgment (``gated``) is recorded as REVIEW.

python3 scripts/laif_reader_eval_import.py packet PACKET_JSON OUT --annotator NAME [--pass-marks FILE] [--title T]
python3 scripts/laif_reader_eval_import.py replay RESULT_JSON TEXTS_JSONL OUT --route eligible_text
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROUTE_LABELS = {"explicit": "EXPLICIT", "contrary": "CONTRARY", "conflict": "MIXED",
                "unresolved": "UNRESOLVED", "gated": "REVIEW"}
POLARITY = {"EXPLICIT_REQUIREMENT": "support", "SUPPORT": "support", "support": "support",
            "CONTRARY_EVIDENCE": "contrary", "CONTRARY": "contrary", "contrary": "contrary"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dump(path: Path, data) -> None:
    path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"))


def convert_packet(source: dict, annotator: str, title: str, pass_marks: dict | None, source_sha256: str) -> dict:
    rows = []
    for r in source["rows"]:
        rows.append({"id": r["id"], "component": r["component"], "input_sha256": r["input_sha256"],
                     "labels": [{"annotator": annotator, "label": r["expected"], "evidence": r.get("gold") or {}}],
                     "strata": {"source": r.get("source", "")}})
    return {"schema": "laif.reader-eval-packet.v1", "title": title, "converted_from_sha256": source_sha256,
            "pass_marks": pass_marks or {}, "rows": rows}


def convert_replay(result: dict, texts: dict, route: str) -> list:
    out = []
    for row in result["rows"]:
        for j in row["judgments"]:
            block = j[route]
            label = ROUTE_LABELS.get(block.get("label"))
            rec = {"id": row["id"], "component": j["component"], "input_sha256": row["input_sha256"]}
            if label is None:
                rec["error"] = block.get("error") or f"route label {block.get('label')!r}"
                out.append(rec)
                continue
            text = texts.get(row["id"], "")
            witnesses = []
            for w in block.get("witnesses", []):
                quote = text[w["start_char"]:w["end_char"]]
                polarity = POLARITY.get(w.get("polarity"))
                if polarity and sha(quote.encode("utf-8")) == w["sha256"]:
                    witnesses.append({"polarity": polarity, "start": w["start_char"], "end": w["end_char"], "quote": quote})
            rec.update(label=label, witnesses=witnesses)
            out.append(rec)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("packet")
    p.add_argument("packet", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--annotator", required=True)
    p.add_argument("--title", default="")
    p.add_argument("--pass-marks", type=Path)
    r = sub.add_parser("replay")
    r.add_argument("result", type=Path)
    r.add_argument("texts", type=Path)
    r.add_argument("out", type=Path)
    r.add_argument("--route", required=True, choices=("document", "eligible_text"))
    args = ap.parse_args(argv)
    if args.cmd == "packet":
        raw = args.packet.read_bytes()
        marks = json.loads(args.pass_marks.read_bytes()) if args.pass_marks else None
        data = convert_packet(json.loads(raw), args.annotator, args.title, marks, sha(raw))
        dump(args.out, data)
        print(sha(args.out.read_bytes()))
    else:
        texts = {}
        for line in args.texts.read_bytes().splitlines():
            if line.strip():
                rec = json.loads(line)
                texts[rec["id"]] = rec["text"]
        preds = convert_replay(json.loads(args.result.read_bytes()), texts, args.route)
        args.out.write_bytes("".join(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n" for p in preds).encode("utf-8"))
        print(len(preds))
    return 0


if __name__ == "__main__":
    sys.exit(main())
