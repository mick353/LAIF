"""Trace the governing heading and list introduction for selected source lines."""
import re

from scripts.laif_reading_structure import heading, structure


INTERNAL = re.compile(r"^\s+of\s+this\s+(?:policy|procedure|document|agreement|charter|code|instrument|act|"
                      r"regulation|order|directive|standard|manual|protocol|constitution|handbook)\b", re.I)
SUBPART = re.compile(r"\(([a-z0-9]+)\)", re.I)
RELATIVE_USE = re.compile(r"\b(?:in|under|by|with|follow|apply|satisfy|observe|"
                          r"(?:requirements?|conditions?|provisions?|rules?|terms) of)\s+"
                          r"(?P<ref>this section|the preceding subsection|that paragraph)\b", re.I)
NUMBERED_MARKDOWN_SECTION = re.compile(r"^##\s+(?:[A-Z]|\d+)[.)]\s+\S", re.I)
POSSIBLE_SECTION = re.compile(r"^(?:#{1,6}\s+)?(?:section\s+|sec\.\s*|§\s*)"
                              r"(?:\d+[a-z]?|[a-z]|[ivxlcdm]+)\b", re.I)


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


def printed_section(node):
    title = heading(node["text"].lstrip("\ufeff")) if node["kind"] == "heading" else None
    return bool(title and title[1] and title[1].startswith("section "))


def relative_reference_uses(text, first_line, last_line, *, span=None, nodes=None):
    """Locate uses of a section's contents for a reviewer. Never follow them recursively."""
    nodes = structure(text, []) if nodes is None else nodes
    positions = {n["start"]: i for i, n in enumerate(nodes)}
    selected = [n for n in nodes if first_line <= n["line"] <= last_line]
    owners = {}
    for n in selected:
        while n is not None and n["start"] not in owners:
            owners[n["start"]] = n
            n = nodes[positions[n["parent"]]] if n["parent"] is not None else None
    results = []
    for owner in sorted(owners.values(), key=lambda n: n["start"]):
        if owner["kind"] not in ("paragraph", "item"):
            continue
        for match in RELATIVE_USE.finditer(owner["text"]):
            start = owner["start"] + match.start("ref")
            end = owner["start"] + match.end("ref")
            if span is not None and first_line <= owner["line"] <= last_line and (
                    owner["start"] + match.start() < span[0] or end > span[1]):
                continue
            use = {"line": owner["line"], "start": start, "end": end, "text": text[start:end]}
            results.append(use)
            if match["ref"].casefold() != "this section":
                use["reason"] = "The intended paragraph or subsection requires a source check."
                continue
            if (re.match(r"\s+of\b", owner["text"][match.end():], re.I) and
                    not INTERNAL.match(owner["text"][match.end():])):
                use["reason"] = "The reference names another or unspecified document."
                continue
            if owner["text"].startswith(">") or re.search(r"""["“”‘]|(?:^|\s)'""", owner["text"][:match.start()]):
                use["reason"] = "The reference may belong to quoted material."
                continue
            ancestors = []
            parent = owner["parent"]
            while parent is not None:
                node = nodes[positions[parent]]
                if node["kind"] == "heading":
                    ancestors.append(node)
                parent = node["parent"]
            candidates = [n for n in ancestors if printed_section(n)]
            if ancestors and NUMBERED_MARKDOWN_SECTION.match(ancestors[0]["text"]):
                nearest = ancestors[0]
                if (len(ancestors) == 2 and ancestors[1]["text"].startswith("# ") and
                        any(n["kind"] == "heading" and n["parent"] == nearest["parent"] and
                            n["start"] != nearest["start"] and NUMBERED_MARKDOWN_SECTION.match(n["text"])
                            for n in nodes)):
                    candidates.append(nearest)
            if len(candidates) != 1:
                use["reason"] = "The source outline does not establish a single enclosing section."
                continue
            section = section_content(nodes, positions[candidates[0]["start"]])
            if any(printed_section(n) or (n["kind"] != "literal" and POSSIBLE_SECTION.match(n["text"]))
                   for n in section[1:]):
                use["reason"] = "An intervening section marker makes the extent of the section uncertain."
                continue
            use["section"] = {"first_line": section[0]["line"], "last_line": section[-1]["line"],
                              "start": section[0]["start"], "end": section[-1]["end"], "heading": section[0]["text"]}
    return results


def trace(text, first_line, last_line, *, span=None, nodes=None):
    nodes = structure(text, []) if nodes is None else nodes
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
