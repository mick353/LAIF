"""Index visible structure in the original Unicode string, without interpreting it.

IDs index nodes in source order. Spans are half-open. Links point to possible
context, never to a finding. A reference to a heading identifies its start,
not a conclusion about all the material under it. Layout lost on extraction
(e.g. unmarked table cells) cannot be recovered here.
"""
from collections import defaultdict
import re

from laif_engine.evidence_search import END, LINE

MAX_NODES = 30000
MAX_LINKS = 60000
MAX_GAPS = 5000
MAX_DEPTH = 24

# Adapted from scripts/laif_reading_structure.py. Keep the hosted engine
# independent of the local document loader, CLI and model dependencies.
_LEVEL = {"part": 1, "schedule": 1, "annex": 1, "chapter": 2, "section": 3,
          "article": 3, "principle": 3, "rule": 3, "clause": 4}
_NUMBER = r"(?:\d{1,12}[A-Za-z]?(?:\.\d{1,8}){0,12}|[IVXLCDM]{1,12}|[A-Z])"
_PARTS = r"(?:\([a-zA-Z0-9]{1,8}\))+"
_LABEL = rf"(?P<label>(?:{'|'.join(_LEVEL)})\b|§|sec\.|art\.)\s*(?P<num>{_NUMBER})(?!\w|\.\d)"
_TITLE = re.compile(rf"{_LABEL}(?:[.:—–-]\s*.+|\s+[-—–:]\s*.+|\s+(?-i:[A-Z])[^.!?;:]{{0,85}}|\.?)", re.I)
_MD = re.compile(r"(#{1,6})\s+(.+)")
_ITEM = re.compile(rf"({_PARTS}|\d{{1,12}}(?:\.\d{{1,8}}){{1,12}}[.)]?|\d{{1,12}}[.)]|[a-zA-Z][.)]|[-*+•▪‣])\s+")
_MARKER = re.compile(r"\(([a-zA-Z0-9]+)\)")
_DEFINITION = re.compile(
    r"""(?:["“‘']([^"”’'\n]{1,100})["”’']|([\w-]+(?: [\w-]+){0,6}))"""
    r"\s+(?:means|refers to|is defined as)\b", re.I)
_WORD = re.compile(r"[\w-]+")
_REFERENCE = re.compile(
    rf"(?<!\w)(?:{_LABEL}(?P<parts>{_PARTS})?"
    rf"|(?P<local>subsection|paragraph|subparagraph|point|item)\s+(?P<path>{_PARTS}|\d+\b)"
    r"|(?P<direction>this|previous|preceding|following|next)\s+"
    r"(?P<unit>section|article|paragraph|subsection|clause|item)\b)", re.I)
_MORE_PARTS = re.compile(rf"(?:,\s*(?:(?:and|or)\s+)?|\s+(?:and|or)\s+)({_PARTS})", re.I)
_EXTERNAL = re.compile(r"\s+of\b(?!\s+this\s+(?:policy|procedure|document|agreement|charter|code|"
                       r"instrument|act|regulation|order|directive|standard|manual|protocol)\b)", re.I)


def _key(match):
    label = match["label"].casefold()
    return {"§": "section", "sec.": "section", "art.": "article"}.get(label, label), match["num"].casefold()


def _heading(line):
    md = _MD.fullmatch(line)
    title = md[2].rstrip("#").strip() if md else line
    match = _TITLE.fullmatch(title.lstrip("\ufeff"))
    key = _key(match) if match else None
    if md:
        return len(md[1]), key
    if key:
        return _LEVEL[key[0]], key
    if 1 < len(line) < 65 and line.isupper() and line[-1].isalnum() and not _ITEM.match(line):
        return 3, None
    return None


_INLINE = re.compile(r"(?<=[:;])(?:\s+(?:and|or))?(\s+)(?=\((?:\d{1,3}|[a-z]|[ivx]{2,5})\)\s+)", re.I)


def _lines(text):
    """Retain the original indentation for enumerations printed on one line."""
    for match in LINE.finditer(text):
        raw = match[0]
        line = raw.strip()
        if not line:
            continue
        pad = len(raw) - len(raw.lstrip())
        start = match.start() + pad
        indent = len(raw[:pad].expandtabs(4))
        if "\t" in line or "|" in line.strip("|"):
            yield start, line, indent, True
            continue
        cursor = 0
        for split in _INLINE.finditer(line):
            yield start + cursor, line[cursor:split.start(1)], indent, False
            cursor = split.end()
        yield start + cursor, line[cursor:], indent, False


def _definition(line, offset=0):
    m = _DEFINITION.match(line, offset)
    if not m or m[1]:
        return m
    # Unquoted "means" may be a noun, including in a wrapped sentence.
    # Require a term-like head and reject articles or stranded prepositions.
    term = m[2].split()
    if (not term[0][0].isupper() or term[0].casefold() in {"a", "an", "the"}
            or term[-1].casefold() in {"by", "through", "of", "for", "in", "as"}
            or re.match(r"\s*(?:[.,;:]|(?:of|to|by|and|or)\b)", line[m.end():], re.I)):
        return None
    return m


def _blocks(text):
    """Keep line wraps inside provisions but never cross a structural break."""
    current = None
    for start, line, indent, table in _lines(text):
        end = start + len(line)
        title = None if table else _heading(line)
        marker = None if table or title else _ITEM.match(line)
        gap = text[current[1]:start].replace("\r\n", "\n") if current else ""
        boundary = "\f" in gap or gap.count("\n") + gap.count("\r") > 1
        if current:
            # A bare citation can wrap onto the last line of a sentence.
            if (title and title[1] and not boundary and not current[3] and not current[5]
                    and previous[-1:].islower() and line.endswith(".")
                    and re.fullmatch(_LABEL + r"\.", line, re.I)):
                title = None
            # Some publishers print a number and an all-caps title on
            # successive lines. Preserve the identifier for its children.
            if (current[3] and current[3][1] and title and not title[1] and line.isupper()
                    and not boundary and not line.startswith("#")
                    and text[current[0]:current[1]].casefold() == " ".join(current[3][1])):
                current[1] = end
                previous = line
                continue
            if not (boundary or table or title or marker or current[3] or current[5]
                    or END.search(previous) or previous.endswith((":", ";", "—", "–"))
                    or _definition(line)
                    or (current[4] and len(previous) < 45 and line[0].isupper()
                        and previous[current[4].end():].istitle())):
                current[1] = end
                previous = line
                continue
            yield current
        current = [start, end, indent, title, marker, table, boundary]
        previous = line
    if current:
        yield current


def _markers(marker, after_stem):
    printed = marker[1]
    parts = _MARKER.findall(printed) or [printed.rstrip(".)")]
    first = parts[0]
    if first[0].isdigit():
        style = "numeric"
    elif not first.isalpha():
        style = "bullet"
    elif len(first) > 1 or (first.casefold() == "i" and after_stem):
        style = "roman"
    else:
        style = "upper" if first.isupper() else "lower"
    return style, tuple(p.casefold() for p in parts)


def _outline(text, graph):
    nodes = graph["nodes"]
    headings, items = [], []
    table = None
    for start, end, indent, title, marker, row, boundary in _blocks(text):
        i = len(nodes)
        if i == MAX_NODES:
            graph["truncated"] = True
            graph["gaps"].append({"from": i - 1, "reason": "node_limit"})
            break
        line = text[start:end]
        parent = headings[-1][1] if headings else None
        kind = "paragraph"
        metadata = {}
        prev = nodes[-1] if nodes else None
        page_break = prev is not None and "\f" in text[prev["end"]:start]
        stem = prev is not None and prev["kind"] == "stem" and not page_break
        if not row or boundary:
            table = None
        if not marker or page_break:
            items.clear()
        if title:
            level, key = title
            while headings and headings[-1][0] >= level:
                headings.pop()
            parent = headings[-1][1] if headings else None
            headings.append((level, i))
            kind = "heading"
            if key:
                metadata["label"] = " ".join(key)
        elif row:
            if table is None:
                kind = "table_header"
                table = i
            else:
                kind = "table_row"
                parent = table
        else:
            if marker:
                style, path = _markers(marker, stem)
                # (v) and (x) can be letters or single-character Roman
                # numerals. Keep an established (i), (ii), ... list together.
                if (path[0] in {"v", "x", "l"} and items
                        and items[-1][:2] == (indent, "roman")):
                    style = "roman"
                while items:
                    depth, prior_style, prior_id = items[-1]
                    if (style == prior_style == "numeric" and "." in path[0]
                            and path[0].rpartition(".")[0] == nodes[prior_id]["markers"][0]):
                        parent = prior_id
                        break
                    if depth < indent or (depth == indent and stem and prior_id == i - 1
                                          and prior_style != style):
                        parent = prior_id
                        break
                    items.pop()
                    if depth == indent and prior_style == style:
                        if (style == "numeric" and path[0].rpartition(".")[0]
                                != nodes[prior_id]["markers"][0].rpartition(".")[0]):
                            continue
                        parent = nodes[prior_id]["parent"]
                        break
                else:
                    if stem:
                        parent = i - 1
                if len(items) >= MAX_DEPTH or len(path) > MAX_DEPTH:
                    graph["truncated"] = True
                    nodes.append(dict(id=i, start=start, end=end, kind="paragraph", parent=None))
                    graph["gaps"].append({"from": i, "reason": "nesting_limit"})
                    break
                items.append((indent, style, i))
                kind = "clause" if style == "numeric" else "item"
                if style != "bullet":
                    metadata["markers"] = list(path)
            definition = _definition(line, marker.end() if marker else 0)
            if definition:
                kind = "definition"
                metadata["term"] = definition[1] or definition[2]
            elif line.endswith((":", "—", "–")):
                kind = "stem"
        nodes.append(dict(id=i, start=start, end=end, kind=kind, parent=parent, **metadata))


def _unit(node):
    if "label" in node:
        return node["label"].split()[0]
    if "markers" in node:
        return "clause" if node["markers"][0][0].isdigit() else "item"
    return node["kind"]


def _index(nodes):
    targets = defaultdict(list)
    scopes, paths = {}, {}
    definitions = {}
    siblings = defaultdict(list)
    locations = {}
    for node in nodes:
        i, parent = node["id"], node["parent"]
        scope = scopes[i] = i if node["kind"] == "heading" else scopes.get(parent)
        markers = tuple(node.get("markers", []))
        prefix = paths.get(parent, ())
        if markers and "." in markers[0]:
            prefix = ()
        path = paths[i] = prefix + markers
        if "label" in node:
            targets[node["label"], ()].append(i)
        if "markers" in node:
            targets[scope, path].append(i)
            if scope is not None and "label" in nodes[scope]:
                targets[nodes[scope]["label"], path].append(i)
            enclosing = nodes[scope].get("label", "") if scope is not None else ""
            if path[0][0].isdigit() and not enclosing.startswith("clause "):
                targets["clause " + path[0], path[1:]].append(i)
        if "term" in node:
            words = tuple(_WORD.findall(node["term"].casefold()))
            if words and len(words) <= 8:
                branch = definitions
                for word in words:
                    branch = branch.setdefault(word, {})
                branch.setdefault(None, []).append(i)
        unit = _unit(node)
        group = siblings[parent, unit]
        locations[i] = (group, len(group))
        group.append(i)
    return targets, scopes, paths, definitions, locations


def _relative(nodes, locations, i, unit, direction):
    if unit == "subsection":
        unit = "clause"
    while i is not None:
        node = nodes[i]
        if _unit(node) == unit or (unit == "paragraph" and "markers" in node):
            if direction == "this":
                return [i]
            group, offset = locations[i]
            offset += -1 if direction in {"previous", "preceding"} else 1
            return group[offset:offset + 1] if offset >= 0 else []
        i = node["parent"]
    return []


def _continuations(line, match):
    """Keep coordinated parenthetical references under the same printed prefix."""
    raw = match["parts"] or match["path"] or ""
    path = tuple(_MARKER.findall(raw.casefold())) or ((raw,) if raw else ())
    parts = [(match[0], path)]
    end = match.end()
    while 0 < len(path) <= MAX_DEPTH:
        more = _MORE_PARTS.match(line, end)
        if not more:
            break
        tail = tuple(_MARKER.findall(more[1].casefold()))
        path = path[:-len(tail)] + tail
        parts.append((more[1], path))
        end = more.end()
    return parts, end


def _local_target(targets, scope, prefix, path):
    while True:
        hits = targets.get((scope, prefix + path))
        if hits or not prefix:
            return hits
        prefix = prefix[:-1]


def _references(line, nodes, i, index):
    targets, scopes, paths, definitions, locations = index
    for match in _REFERENCE.finditer(line):
        parts, end = _continuations(line, match)
        if _EXTERNAL.match(line, end) and not (
                match["local"] and re.match(r"\s+of\s+this\s+(?:section|article|clause)\b",
                                            line[end:end + 40], re.I)):
            yield "external", line[match.start():end], []
        elif match["direction"]:
            yield "reference", match[0], _relative(
                nodes, locations, i, match["unit"].casefold(), match["direction"].casefold())
        elif match["local"]:
            for name, path in parts:
                yield "reference", name, _local_target(targets, scopes[i], paths[i], path)
        else:
            key = " ".join(_key(match))
            headings = targets.get((key, ()), [])
            for name, path in parts:
                hits = headings if len(headings) > 1 else targets.get((key, path))
                yield "reference", name, hits
    if definitions:
        own = tuple(_WORD.findall(nodes[i].get("term", "").casefold()))
        words = _WORD.findall(line.casefold())
        for pos in range(len(words)):
            branch = definitions
            term = None
            for end in range(pos, min(pos + 8, len(words))):
                branch = branch.get(words[end])
                if not branch:
                    break
                if None in branch:
                    term = end, branch[None]
            if term and tuple(words[pos:term[0] + 1]) != own:
                yield "definition", " ".join(words[pos:term[0] + 1]), term[1]


def _components(nodes, edges):
    """Iterative strongly connected components. No recursion on long chains."""
    forward = [[] for _ in nodes]
    reverse = [[] for _ in nodes]
    for edge in edges:
        a, b = edge["from"], edge["to"]
        forward[a].append(b)
        reverse[b].append(a)
    seen, order = set(), []
    for root in range(len(nodes)):
        if root in seen:
            continue
        pending = [(root, False)]
        while pending:
            at, done = pending.pop()
            if done:
                order.append(at)
            elif at not in seen:
                seen.add(at)
                pending.append((at, True))
                pending.extend((other, False) for other in forward[at] if other not in seen)
    components = {}
    for root in reversed(order):
        if root in components:
            continue
        stack = [root]
        while stack:
            at = stack.pop()
            if at not in components:
                components[at] = root
                stack.extend(reverse[at])
    return components


def build_graph(text: str) -> dict:
    """Return bounded navigation metadata. Unresolved uses remain explicit.

    The first delimited row is a candidate header. Definitions use literal
    case-insensitive term words. Only unambiguous, acyclic references are
    linked. Always inspect the original text before relying on context.
    """
    graph = dict(nodes=[], edges=[], gaps=[], truncated=False)
    _outline(text, graph)
    nodes, edges, gaps = graph["nodes"], graph["edges"], graph["gaps"]
    for node in nodes:
        if node["parent"] is not None:
            edges.append({"from": node["id"], "to": node["parent"], "kind": "parent"})
    if graph["truncated"]:
        # A second target may be in the unindexed suffix.
        return graph

    def gap(i, reason, name):
        if len(gaps) < MAX_GAPS:
            gaps.append({"from": i, "reason": reason, "reference": name[:120]})
        else:
            graph["truncated"] = True

    index = _index(nodes)
    for node in nodes:
        if node["kind"] == "heading":
            continue
        i = node["id"]
        line = text[node["start"]:node["end"]]
        seen = set()
        for kind, name, hits in _references(line, nodes, i, index):
            if len(edges) >= MAX_LINKS:
                gap(i, "link_limit", name)
                graph["truncated"] = True
                break
            if not hits:
                gap(i, "external_reference" if kind == "external" else "missing_reference", name)
            elif len(hits) > 1:
                gap(i, "ambiguous_" + kind, name)
            elif (kind, hits[0]) not in seen:
                edges.append({"from": i, "to": hits[0], "kind": kind})
                seen.add((kind, hits[0]))
            if graph["truncated"]:
                break
        if graph["truncated"]:
            break
    components = _components(nodes, edges)
    graph["edges"] = []
    for edge in edges:
        i, j = edge["from"], edge["to"]
        if edge["kind"] != "parent" and components[i] == components[j]:
            gap(i, "cyclic_" + edge["kind"], "node " + str(j))
        else:
            graph["edges"].append(edge)
    return graph
