"""Trace the governing heading and list introduction for selected source lines."""
from scripts.laif_reading_structure import structure


def trace(text, first_line, last_line):
    nodes = structure(text, [])
    by_offset = {node["start"]: node for node in nodes}
    contexts = {}
    governed = {}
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
    return contexts, governed
