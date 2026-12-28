"""Sensitivity analysis only. Never replace the sealed, official evaluation."""
from hashlib import sha256

from scripts import laif_reader_eval as ev


def evidence_view(row, text):
    """Use a validated adjudicator record where supplied, else retain the official view."""
    if sha256(text.encode()).hexdigest() != row["input_sha256"]:
        raise ValueError("Invalid source hash.")
    if "adjudicated_evidence" not in row:
        return row
    label = ev.gold_label(row)
    supplied = row["adjudicated_evidence"]
    if supplied is None and not ev.POLARITIES[label]:
        return row
    if (not isinstance(supplied, dict) or set(supplied) != ev.POLARITIES[label]
            or row.get("adjudicated") != label):
        raise ValueError("Adjudicated directions and decision disagree.")
    for options in supplied.values():
        if not isinstance(options, list) or not options:
            raise ValueError("Missing alternatives.")
        for option in options:
            if not isinstance(option, list) or not option:
                raise ValueError("Missing spans.")
            for span in option:
                if not isinstance(span, dict):
                    raise ValueError("Invalid span.")
                a, b = span.get("start"), span.get("end")
                if (type(a) is not int or type(b) is not int or not 0 <= a < b <= len(text)
                        or not text[a:b].strip() or sha256(text[a:b].encode()).hexdigest() != span.get("sha256")):
                    raise ValueError("Invalid evidence offset or digest.")
    return {**row, "labels": [{"label": label, "evidence": supplied}]}


def complete(view, original, text):
    """Reconstruct only already exact witnesses for a coverage-only rescore."""
    if not original["match"] or any(not w["exact"] for w in original["witnesses"]):
        return False
    pred = dict(component=original["component"], label=original["predicted"],
                input_sha256=view["input_sha256"],
                witnesses=[dict(w, quote=text[w["start"]:w["end"]]) for w in original["witnesses"]])
    return ev.score_row(view, text, pred)["grounded"]
