"""Trace the governing heading and list introduction for selected source lines."""
import re

from scripts.laif_reading_structure import structure


INTERNAL = re.compile(r"^\s+of\s+this\s+(?:policy|procedure|document|agreement|charter|code|instrument)\b", re.I)


def trace(text, first_line, last_line):
    nodes = structure(text, [])
    by_offset = {node["start"]: node for node in nodes}
    contexts = {}
    governed = {}
    linked = {}
    references = {}
    gaps = {}
    positions = {row["start"]: i for i, row in enumerate(nodes)}
    for node in nodes:
        if not first_line <= node["line"] <= last_line:
            continue
        start = node["parent"]
        ancestors = []
        while start is not None:
            parent = by_offset[start]
            if parent["line"] < first_line:
                ancestors.append(start)
                contexts[start] = {key: parent[key] for key in ("line", "start", "end", "kind", "text")}
            start = parent["parent"]
        if ancestors:
            governed[node["line"]] = ancestors[::-1]
        targets = []
        for owner in [node, *(by_offset[a] for a in ancestors)]:
            for ref in owner.get("references", []):
                if not INTERNAL.match(text[ref["end"]:owner["end"]]):
                    continue
                hits = ref["matching_headings"]
                if len(hits) != 1:
                    gaps.setdefault(node["line"], []).append({"label": ref["label"], "matches": len(hits)})
                    continue
                at = positions[hits[0]]
                level = nodes[at]["level"]
                for i in range(at, len(nodes)):
                    target = nodes[i]
                    if i > at and target.get("level", level + 1) <= level:
                        break
                    if not first_line <= target["line"] <= last_line:
                        targets.append(target["start"])
                        references[target["start"]] = {key: target[key] for key in ("line", "start", "end", "kind", "text")}
        if targets:
            linked[node["line"]] = sorted(set(targets))
    return contexts, governed, references, linked, gaps
