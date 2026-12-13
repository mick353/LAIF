"""Supplementary checks for source attribution. Never changes predictions or registered marks."""
from scripts import laif_reader_benchmark as bench
from scripts import laif_reader_eval as ev


def audit(row, text, receipt, prediction):
    """Report uncovered intervals and operative overlap for each reference alternative.

    An intersection is a minimum check. It cannot establish that a quotation entails a finding.
    Use on a validated packet row with its original receipt and context-inclusive prediction.
    """
    ev.validate_packet({"schema": ev.SCHEMA, "rows": [row]}, {row["id"]: text})
    if bench.to_prediction(row, text, receipt, include_governing_context=True) != prediction:
        raise ValueError("Prediction differs from the supplied reading.")
    if receipt.get("schema") not in (bench.operative.RECEIPT_SCHEMA, bench.scope.RECEIPT_SCHEMA):
        raise ValueError("An offset-bearing receipt is required.")
    reading = receipt["reading"]
    extracted, positions = bench.source_coordinates(text, receipt["source"]["extracted_text_sha256"])
    anchors = set()
    for w in reading["witnesses"]:
        start, end = w["start_offset"], w["end_offset"]
        a, b = w.get("operative_offsets", (start, end))
        if not (type(a) is type(b) is int and start <= a < b <= end and extracted[a:b].strip()):
            raise ValueError("Operative words must lie inside the quoted source.")
        anchors.add((w["direction"], a, b))
    for w in reading.get("supporting_context", []):
        if (w["direction"], *w["supports_operation"]) not in anchors:
            raise ValueError("Context does not belong to a selected operation.")
    gold = ev.gold_label(row)
    evidence = next((ann["evidence"] for ann in row["labels"]
                     if ann["label"] == gold and ann.get("evidence")), {})
    sides = {}
    for side in sorted(ev.POLARITIES[gold]):
        spans = sorted((positions[a], positions[b]) for direction, a, b in anchors
                       if bench.DIRECTIONS[direction] == side)
        cited = [(w["start"], w["end"]) for w in prediction["witnesses"] if w["polarity"] == side]
        alternatives = []
        for group in evidence.get(side, []):
            if not group:
                raise ValueError("Empty evidence alternative.")
            missing, hits = [], []
            for atom in group:
                a, b = atom["start"], atom["end"]
                if not (type(a) is type(b) is int and 0 <= a < b <= len(text)):
                    raise ValueError("Reference outside passage.")
                hits.append(any(any(c.isalnum() for c in text[max(a, x):min(b, y)])
                                for x, y in spans if x < b and a < y))
                cursor = a
                for x, y in ev.merged(cited):
                    if y <= cursor or x >= b:
                        continue
                    if x > cursor:
                        missing.append([cursor, x])
                    cursor = max(cursor, y)
                if cursor < b:
                    missing.append([cursor, b])
            alternatives.append({"missing": missing, "anchor_intersects": any(hits)})
        sides[side] = {"anchors": spans, "alternatives": alternatives,
                       "covered_with_anchor": any(not alt["missing"] and alt["anchor_intersects"]
                                                  for alt in alternatives)}
    return {"id": row["id"], "sides": sides}
