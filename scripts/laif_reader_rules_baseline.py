"""Write keyword-rules baseline predictions for a sealed evaluation packet.

The baseline is the released automatic-criteria rules
(``scripts.laif_auto_criteria.judge``) applied to each packet passage as
eligible text, the ``eligible_text`` route of the earlier held-out replays.
For the row's component:

* supported and contrary  -> MIXED
* supported only          -> EXPLICIT
* contrary only           -> CONTRARY
* neither                 -> UNRESOLVED

Witnesses are the rule clauses with polarity EXPLICIT_REQUIREMENT (support) or
CONTRARY_REQUIREMENT (contrary), at their exact passage offsets. Qualified
mentions and context-review clauses are not witnesses, as in the replay route.
No model is run and nothing is scored here; score the file with
``laif_reader_eval.py``.

python3 scripts/laif_reader_rules_baseline.py PACKET.json TEXTS.jsonl --expect-packet-sha256 HEX --predictions OUT.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import laif_auto_criteria as rules
from scripts import laif_reader_eval as ev

ROUTE = "eligible_text"
SOURCE_SCOPE = "single source passage"
POLARITY = {"EXPLICIT_REQUIREMENT": "support", "CONTRARY_REQUIREMENT": "contrary"}


def component_feature(judgment: dict, component: str) -> dict:
    criterion, index = component.rsplit(".", 1)
    block = next(c for c in judgment["criteria"] if c["criterion_id"] == criterion)
    feature = block["components"][int(index)]
    expected = rules.RULES[criterion][int(index)][0]
    if feature["component"] != expected:
        raise ValueError(f"Unexpected component {feature['component']!r} at {component}")
    return feature


def predict(row: dict, text: str) -> dict:
    base = {"id": row["id"], "component": row["component"], "input_sha256": row["input_sha256"]}
    try:
        judgment = rules.judge(text, evidence_eligible=True, source_scope=SOURCE_SCOPE)
        if judgment["evidence_eligible"] is not True:
            raise ValueError("The rules found no eligible clause in the passage.")
        feature = component_feature(judgment, row["component"])
    except (KeyError, ValueError, StopIteration, IndexError) as exc:
        return {**base, "error": f"{type(exc).__name__}: {exc}"}
    support, contrary = feature["supported"], feature["contrary"]
    label = ("MIXED" if support and contrary else "EXPLICIT" if support
             else "CONTRARY" if contrary else "UNRESOLVED")
    witnesses = [{"polarity": POLARITY[w["polarity"]], "start": w["start_char"], "end": w["end_char"],
                  "quote": w["exact_quote"]}
                 for w in feature["witnesses"] if w["polarity"] in POLARITY]
    return {**base, "label": label, "witnesses": witnesses,
            "method": {"reader": "keyword-rules", "route": ROUTE, "source_scope": SOURCE_SCOPE,
                       "rules_sha256": judgment["method_sha256"]}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packet", type=Path)
    ap.add_argument("texts", type=Path)
    ap.add_argument("--expect-packet-sha256", required=True)
    ap.add_argument("--predictions", type=Path, required=True, help="New JSONL file for the predictions")
    args = ap.parse_args(argv)
    raw = args.packet.read_bytes()
    if ev.sha(raw) != args.expect_packet_sha256:
        ap.exit(2, "Packet bytes differ from the sealed digest.\n")
    if args.predictions.exists():
        ap.exit(2, f"{args.predictions} already exists. Choose a new file.\n")
    packet = json.loads(raw)
    texts = {r["id"]: r["text"] for r in ev.read_jsonl(args.texts)}
    ev.validate_packet(packet, texts)
    predictions = [predict(row, texts[row["id"]]) for row in packet["rows"]]
    data = "".join(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n" for p in predictions).encode("utf-8")
    args.predictions.write_bytes(data)
    print(json.dumps({"rows": len(predictions), "errors": sum("error" in p for p in predictions),
                      "rules_sha256": hashlib.sha256(Path(rules.__file__).read_bytes()).hexdigest(),
                      "predictions_sha256": hashlib.sha256(data).hexdigest()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
