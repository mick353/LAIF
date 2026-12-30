"""Exploratory directional aggregation. Same-model agreement is not proof."""
from collections import Counter
from inspect_scope import METHODS, SIDES, checked


def spans(text, selected, side):
    """Keep only selected intervals. Include intervening whitespace, never intervening words."""
    ranges = []
    for i in sorted(selected):
        if ranges and not text[ranges[-1][1]:i].strip():
            ranges[-1][1] = i+1
        else:
            ranges.append([i, i+1])
    return [dict(start=a, end=b, polarity=side, quote=text[a:b]) for a, b in ranges if text[a:b].strip()]


def combine(text, component, answers, *, overlap=2):
    checked(text, component, answers)
    if type(overlap) is not int or overlap not in (1, 2):
        raise ValueError("Unsupported overlap")
    common = dict(component=component, input_sha256=answers["default"]["input_sha256"])
    if any(r["label"] == "UNAVAILABLE" for r in answers.values()):
        return dict(**common, label="UNAVAILABLE", witnesses=[], error="Incomplete comparison")
    if any(r["label"] == "REVIEW" for r in answers.values()):
        return dict(**common, label="REVIEW", witnesses=[])
    accepted = set()
    witnesses = []
    for side in SIDES:
        counts = Counter()
        readers = 0
        for name in METHODS:
            # Several overlapping quotes from one method count once per character.
            positions = {i for w in answers[name]["witnesses"] if w["polarity"] == side
                         for i in range(w["start"], w["end"])}
            if positions:
                readers += 1
                counts.update(positions)
        if readers < 3:
            continue
        common_words = {i for i, n in counts.items() if n >= overlap}
        if not any(text[i].isalnum() for i in common_words):
            return dict(**common, label="REVIEW", witnesses=[])
        witnesses.extend(spans(text, common_words, side))
        accepted.add(side)
    label = ("MIXED" if len(accepted) == 2 else "EXPLICIT" if "support" in accepted
             else "CONTRARY" if accepted else "UNRESOLVED")
    return dict(**common, label=label, witnesses=witnesses)
