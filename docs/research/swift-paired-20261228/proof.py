"""Combine verified citations in a development overlay without changing the source readings."""
from hashlib import sha256

DIRECTIONS = {"EXPLICIT": {"support"}, "CONTRARY": {"contrary"},
              "MIXED": {"support", "contrary"}, "REVIEW": set(), "UNRESOLVED": set()}


def verify(prediction, text):
    if prediction["input_sha256"] != sha256(text.encode()).hexdigest() or prediction.get("error"):
        raise ValueError("Source hash or reading failed.")
    label = prediction["label"]
    seen = set()
    if label not in DIRECTIONS or not isinstance(prediction["witnesses"], list):
        raise ValueError("Unknown reading.")
    for witness in prediction["witnesses"]:
        a, b = witness["start"], witness["end"]
        if (type(a) is not int or type(b) is not int or not 0 <= a < b <= len(text)
                or text[a:b] != witness["quote"] or not text[a:b].strip()):
            raise ValueError("Unverifiable quotation.")
        seen.add(witness["polarity"])
    if label != "REVIEW" and seen != DIRECTIONS[label]:
        raise ValueError("Missing or inconsistent evidence.")


def group(witnesses, text):
    """Join overlaps and single soft wraps. Never interpolate unselected words."""
    results = []
    for witness in sorted(witnesses, key=lambda w: (w["polarity"], w["start"], w["end"])):
        start, end, way = witness["start"], witness["end"], witness["polarity"]
        if results and results[-1]["polarity"] == way:
            previous = results[-1]
            gap = text[previous["end"]:start].replace("\r\n", "\n").replace("\r", "\n")
            if not gap.strip(" \n\t") and gap.count("\n") <= 1:
                previous["end"] = max(previous["end"], end)
                previous["quote"] = text[previous["start"]:previous["end"]]
                continue
        results.append(dict(start=start, end=end, polarity=way, quote=text[start:end]))
    return sorted(results, key=lambda w: w["start"])


def overlay(base, check, text, *, defer_disputes):
    """Tie supplementary passages to a shared operative quote of the same polarity.

    Strict mode leaves disputed readings for review. Supplement-only mode keeps
    the initial decision unchanged even where the second reading disagrees.
    """
    identity = {k: base[k] for k in ("id", "component", "input_sha256")}
    if any(check[k] != v for k, v in identity.items()):
        raise ValueError("Mismatched readings.")
    verify(base, text)
    verify(check, text)
    label = base["label"]
    shared = set()
    for x in base["witnesses"]:
        for y in check["witnesses"]:
            if x["polarity"] == y["polarity"]:
                overlap = text[max(x["start"], y["start"]):min(x["end"], y["end"])]
                if any(c.isalnum() for c in overlap):
                    shared.add(x["polarity"])
    agreement = label == check["label"] and shared == DIRECTIONS[label]
    quotes = list(base["witnesses"])
    if label == "REVIEW" or (defer_disputes and not agreement):
        label, quotes = "REVIEW", []
    elif agreement:
        quotes.extend(check["witnesses"])
    out = dict(**identity, label=label, witnesses=group(quotes, text),
               method={"reading_protocol": "defer-v1" if defer_disputes else "supplement-v1"},
               corroborated=agreement)
    verify(out, text)
    return out
