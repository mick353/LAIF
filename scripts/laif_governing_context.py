"""Trace the governing heading and list introduction for selected source lines."""
import re

from scripts.laif_reading_structure import structure


INTERNAL = re.compile(r"^\s+of\s+this\s+(?:policy|procedure|document|agreement|charter|code|instrument|act|"
                      r"regulation|order|directive|standard|manual|protocol|constitution|handbook)\b", re.I)
SUBPART = re.compile(r"\(([a-z0-9]+)\)", re.I)


def section_content(nodes, at):
    level = nodes[at]["level"]
    end = at + 1
    while end < len(nodes) and nodes[end].get("level", level + 1) > level:
        end += 1
    return nodes[at:end]


def resolve_subpart(section, parts, text):
    """Match the complete printed path. Keep its governing lines and descendants only."""
    paths = {}
    ancestors = {}
    hits = []
    for node in section:
        parent = node["parent"]
        path = paths.get(parent, ())
        parents = ancestors.get(parent, ())
        if parent is not None:
            parents += (parent,)
        if node["kind"] == "item":
            markers = [text[m["start"]:m["end"]] for m in node.get("markers", [])] or [node["marker"]]
            path += tuple(m.strip("().").casefold() for m in markers)
            if path == parts:
                hits.append(node["start"])
        paths[node["start"]] = path
        ancestors[node["start"]] = parents
    if len(hits) != 1:
        return [], len(hits)
    target = hits[0]
    keep = set(ancestors[target]) | {target}
    return [row for row in section if row["start"] in keep or target in ancestors[row["start"]]], 1


def trace(text, first_line, last_line, *, span=None):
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
        targets = set()
        pending = [node, *(by_offset[a] for a in ancestors)]
        seen = set()
        while pending:
            owner = pending.pop()
            if owner["start"] in seen:
                continue
            seen.add(owner["start"])
            for ref in owner.get("references", []):
                limit = owner["end"]
                if span is not None and owner is node:
                    if ref["start"] < span[0] or ref["end"] > span[1]:
                        continue
                    limit = min(limit, span[1])
                if not INTERNAL.match(text[ref["end"]:limit]):
                    continue
                hits = ref["matching_headings"]
                if len(hits) != 1:
                    gaps.setdefault(node["line"], []).append({"label": ref["label"], "matches": len(hits)})
                    continue
                section = section_content(nodes, positions[hits[0]])
                printed = text[ref["start"]:ref["end"]]
                parts = tuple(p.casefold() for p in SUBPART.findall(printed))
                if parts:
                    section, matches = resolve_subpart(section, parts, text)
                    if matches != 1:
                        gaps.setdefault(node["line"], []).append({"label": printed, "matches": matches})
                        continue
                for target in section:
                    if not first_line <= target["line"] <= last_line:
                        targets.add(target["start"])
                        references[target["start"]] = {key: target[key] for key in ("line", "start", "end", "kind", "text")}
                    if target.get("references") and target["start"] not in seen:
                        pending.append(target)
        if targets:
            linked[node["line"]] = sorted(targets)
    return contexts, governed, references, linked, gaps
