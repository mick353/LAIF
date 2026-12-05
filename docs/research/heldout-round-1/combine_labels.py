"""Second-annotator and adjudication steps for held-out round 1.

``check`` is for the blind annotator. It reads only the materialized texts
(``{id, component, text}`` JSONL from materialize_inputs.py) and the
annotator's own file; it never opens another annotator's labels.

``combine`` is for the adjudicator. It appends the new annotator's labels to a
copy of the sealed ``eval-packet.json``, applies adjudicated labels, and
writes a new packet. The sealed packet itself is never modified.

Annotator file: JSONL, one line per passage::

    {"id": "H001", "component": "A.1.0", "label": "EXPLICIT",
     "evidence": {"support": [["exact quote", ...]], "contrary": []},
     "note": "optional short reason"}

Each evidence atom is either an exact quote from the passage (it must occur
exactly once) or ``{"start": i, "end": j}`` in passage offsets. Each inner
list is one alternative; all its atoms are required. EXPLICIT needs support
evidence, CONTRARY contrary evidence, MIXED both, UNRESOLVED none.

``check --write-offsets`` rewrites the file with every quote replaced by
passage offsets and a SHA-256, so it can be committed without publisher text.

Adjudication file: JSON ``{"H001": {"label": "MIXED", "note": "..."}, ...}``.
Rows whose annotators agree need no entry.

python3 combine_labels.py check TEXTS.jsonl ANNOTATOR.jsonl [--write-offsets OUT.jsonl]
python3 combine_labels.py combine eval-packet.json TEXTS.jsonl ANNOTATOR.jsonl OUT.json \
    --annotator codex-annotator-2 [--adjudication ADJ.json] [--require-complete]
"""
from __future__ import annotations

import argparse, hashlib, json, sys
from pathlib import Path

LABELS = ("EXPLICIT", "CONTRARY", "MIXED", "UNRESOLVED")
NEEDS = {"EXPLICIT": ("support",), "CONTRARY": ("contrary",), "MIXED": ("support", "contrary"), "UNRESOLVED": ()}


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def read_jsonl(path: Path) -> list:
    return [json.loads(line) for line in path.read_bytes().decode("utf-8").splitlines() if line.strip()]


def resolve_atom(text: str, atom, where: str) -> dict:
    if isinstance(atom, str):
        first = text.find(atom)
        if not atom or first < 0:
            raise ValueError(f"{where}: quote not found in passage")
        if text.find(atom, first + 1) >= 0:
            raise ValueError(f"{where}: quote occurs more than once; give offsets instead")
        start, end = first, first + len(atom)
    else:
        start, end = int(atom["start"]), int(atom["end"])
        if not 0 <= start < end <= len(text):
            raise ValueError(f"{where}: offsets out of range")
        if "sha256" in atom and atom["sha256"] != sha(text[start:end]):
            raise ValueError(f"{where}: span hash does not match the passage")
    return {"start": start, "end": end, "sha256": sha(text[start:end])}


def check(texts_path: Path, ann_path: Path) -> dict:
    texts = {r["id"]: r for r in read_jsonl(texts_path)}
    out, problems, seen = {}, [], set()
    for rec in read_jsonl(ann_path):
        rid = rec.get("id")
        seen.add(rid)
        try:
            if rid not in texts:
                raise ValueError(f"{rid}: unknown id")
            if rid in out:
                raise ValueError(f"{rid}: duplicate id")
            if rec.get("component") != texts[rid]["component"]:
                raise ValueError(f"{rid}: component does not match the packet")
            label = rec.get("label")
            if label not in LABELS:
                raise ValueError(f"{rid}: label must be one of {', '.join(LABELS)}")
            text = texts[rid]["text"]
            evidence = {}
            for pol in ("support", "contrary"):
                alts = (rec.get("evidence") or {}).get(pol) or []
                evidence[pol] = [[resolve_atom(text, a, f"{rid} {pol}") for a in alt] for alt in alts if alt]
            for pol in ("support", "contrary"):
                if pol in NEEDS[label] and not evidence[pol]:
                    raise ValueError(f"{rid}: {label} needs {pol} evidence")
                if pol not in NEEDS[label] and evidence[pol]:
                    raise ValueError(f"{rid}: {label} must not carry {pol} evidence")
            out[rid] = {"label": label, "evidence": evidence, "input_sha256": sha(text),
                        "component": rec["component"], "note": rec.get("note", "")}
        except ValueError as e:
            problems.append(str(e))
    missing = sorted(set(texts) - seen)
    problems += [f"{m}: no label" for m in missing]
    if problems:
        raise SystemExit("Annotator file has problems:\n  " + "\n  ".join(problems))
    return out


def combine(packet_path: Path, texts_path: Path, ann_path: Path, out_path: Path, annotator: str,
            adj_path: Path | None, require_complete: bool) -> None:
    labels = check(texts_path, ann_path)
    raw = packet_path.read_bytes()
    packet = json.loads(raw)
    adjudication = json.loads(adj_path.read_bytes()) if adj_path else {}
    disagree, unadjudicated = [], []
    for row in packet["rows"]:
        new = labels[row["id"]]
        if new["input_sha256"] != row["input_sha256"]:
            raise SystemExit(f"{row['id']}: passage text does not match the sealed packet")
        if any(a["annotator"] == annotator for a in row["labels"]):
            raise SystemExit(f"{row['id']}: annotator {annotator} already present")
        row["labels"].append({"annotator": annotator, "label": new["label"], "evidence": new["evidence"]})
        if len({a["label"] for a in row["labels"]}) > 1:
            disagree.append(row["id"])
            if row["id"] in adjudication:
                if adjudication[row["id"]]["label"] not in LABELS:
                    raise SystemExit(f"{row['id']}: invalid adjudicated label")
                row["adjudicated"] = adjudication[row["id"]]["label"]
                if adjudication[row["id"]].get("note"):
                    row["adjudication_note"] = adjudication[row["id"]]["note"]
            else:
                unadjudicated.append(row["id"])
    if require_complete and unadjudicated:
        raise SystemExit(f"{len(unadjudicated)} disagreements lack adjudication: {', '.join(unadjudicated)}")
    packet["combined_from_sha256"] = hashlib.sha256(raw).hexdigest()
    data = (json.dumps(packet, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    out_path.write_bytes(data)
    n = len(packet["rows"])
    print(f"rows {n}; raw agreement {n - len(disagree)}/{n}; disagreements {len(disagree)}; "
          f"unadjudicated {len(unadjudicated)}")
    if unadjudicated:
        print("needs adjudication:", ", ".join(unadjudicated))
    print(hashlib.sha256(data).hexdigest())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("texts", type=Path)
    c.add_argument("annotations", type=Path)
    c.add_argument("--write-offsets", type=Path)
    m = sub.add_parser("combine")
    m.add_argument("packet", type=Path)
    m.add_argument("texts", type=Path)
    m.add_argument("annotations", type=Path)
    m.add_argument("out", type=Path)
    m.add_argument("--annotator", required=True)
    m.add_argument("--adjudication", type=Path)
    m.add_argument("--require-complete", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        labels = check(a.texts, a.annotations)
        if a.write_offsets:
            rows = [{"id": rid, "component": v["component"], "input_sha256": v["input_sha256"], "label": v["label"],
                     "evidence": v["evidence"], "note": v["note"]} for rid, v in sorted(labels.items())]
            a.write_offsets.write_bytes("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode("utf-8"))
        print(f"{len(labels)} labels valid")
    else:
        if a.out.resolve() == a.packet.resolve():
            raise SystemExit("Refusing to overwrite the sealed packet; choose a new output file")
        combine(a.packet, a.texts, a.annotations, a.out, a.annotator, a.adjudication, a.require_complete)
    return 0


if __name__ == "__main__":
    sys.exit(main())
