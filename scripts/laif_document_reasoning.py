"""Source navigation for review. Never turns a text feature into a LAIF finding."""
from bisect import bisect_right
from collections import defaultdict
from hashlib import sha256
import json
import re

from .laif_provision_graph import build_graph
from laif_engine.evidence_search import SEARCH, _tokens

SCHEMA = "laif.provision-review.v1"
MAX_UNITS = 40000
# Grammatical cues only. No component, score, subject or corpus vocabulary.
_BREAK = re.compile(r"(?<=[!?。！？;；])\s*|(?<=\.)\s+(?=[A-Z0-9(\[“‘])")
_MARK = re.compile(r"^(?:\([^\s()]{1,8}\)|\d+[.)]|[-•])\s*")
_MODE = re.compile(
    r"\b(?:(?:is|are)\s+not\s+required\s+to|"
    r"(?:is|are)\s+(?:required|permitted|prohibited|obliged)\s+(?:to|from)|"
    r"need\s+not|cannot|(?:shall|must|may|should|will|can)\b(?:\s+(?:not|never))?)\b", re.I)
_CLAUSE = re.compile(
    r"\b(?:(?P<exception>except(?:\s+for)?|unless|other\s+than|notwithstanding|"
    r"does\s+not\s+apply|do\s+not\s+apply|subject\s+to)|"
    r"(?P<trigger>when|whenever|upon|after|before|until|once)|"
    r"(?P<condition>if|where|provided\s+that|only\s+if|in\s+the\s+event\s+that)|"
    r"(?P<consequence>otherwise|failing\s+that|in\s+default))\b", re.I)
_CAPACITY = re.compile(r"\b(?:acting\s+as|in\s+(?:its|their|the)\s+capacity\s+as|on\s+behalf\s+of)\b", re.I)
_RECIPIENT = re.compile(r"\s+(?:to|for)\s+", re.I)
_PASSIVE = re.compile(r"be\s+([\w’-]+)\b", re.I)
_VERB = re.compile(r"[\w’-]+")
_COORD = re.compile(r"(?:,\s*|\s+)(?:and|but|or)\s+", re.I)
_SUFFIX = re.compile(r"\b(?:this|that|these|those|it|such)\b", re.I)


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def _cut(text, a, b):
    while a < b and text[a].isspace():
        a += 1
    while b > a and text[b-1].isspace():
        b -= 1
    return a, b


def _parts(text, node):
    a, b = node["start"], node["end"]
    for m in _BREAK.finditer(text, a, b):
        end = m.start()
        if text[end-1:end] == "." and re.search(r"(?:\b[A-Z]|\b(?:No|Sec|Art|Dr|Mr|Ms))\.$", text[max(a, end-7):end]):
            continue
        if a < end:
            yield _cut(text, a, end)
        a = m.end()
    if a < b:
        yield _cut(text, a, b)


def _roles(text, a, b, inherited):
    """Offsets for surface candidates. Ambiguity prevents operation matching."""
    slots, flags = {}, []
    body = text[a:b]

    def put(key, start, stop):
        start, stop = _cut(text, a+start, a+stop)
        if start < stop:
            slots[key] = [start, stop]

    marker = _MARK.match(body)
    first = marker.end() if marker else 0
    end = len(body.rstrip(".,:;!? "))
    clauses = list(_CLAUSE.finditer(body))
    for m in clauses:
        x = m.start()
        if m.lastgroup in slots:
            flags.append("multiple qualifiers")
            continue
        y = body.find(",", x)
        y = end if y < 0 else y
        put(m.lastgroup, x, end if m.lastgroup == "consequence" else y)
        if x == first and y < end:
            first = y + 1
            while first < end and body[first].isspace():
                first += 1
    modes = list(_MODE.finditer(body, first))
    if len(modes) > 1:
        flags.append("multiple actions")
    if modes:
        m = modes[0]
        put("modal", m.start(), m.end())
        cap = _CAPACITY.search(body, first, m.start())
        put("subject", first, cap.start() if cap else m.start())
        if cap:
            put("capacity", cap.start(), m.start())
        first = m.end()
    elif inherited:
        slots.update({k: v for k, v in inherited.items() if k in ("subject", "capacity", "modal")})
        flags.append("inherited wording")
    else:
        return slots, flags
    for m in clauses:
        if m.start() >= first:
            end = min(m.start(), end)
    while first < end and body[first].isspace():
        first += 1
    passive = _PASSIVE.match(body, first, end)
    if passive:
        flags.append("possible passive")
        by = re.search(r"\s+by\s+", body[passive.end():end], re.I)
        if by:
            put("agent", passive.end()+by.end(), end)
        put("action", *passive.span(1))
    else:
        action = _VERB.match(body, first, end)
        if action:
            put("action", *action.span())
            recipient = _RECIPIENT.search(body, action.end(), end)
            put("object", action.end(), recipient.start() if recipient else end)
            if recipient:
                put("recipient", recipient.end(), end)
            if _COORD.search(body, action.end(), end):
                flags.append("coordinated wording")
    if "subject" in slots and _SUFFIX.fullmatch(text[slice(*slots["subject"])]):
        flags.append("unresolved subject")
    return slots, sorted(set(flags))


def analyse(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Provide readable source text.")
    graph = build_graph(text)
    units, stems = [], {}
    lines = [m.end() for m in re.finditer(r"\r\n?|\n", text)]
    for node in graph["nodes"]:
        for a, b in _parts(text, node):
            if a >= b:
                continue
            if len(units) >= MAX_UNITS:
                graph["truncated"] = True
                break
            parent = stems.get(node["parent"]) if node["kind"] == "item" else None
            roles, flags = _roles(text, a, b, parent)
            if node["kind"] == "stem" and "modal" in roles:
                stems[node["id"]] = roles
            units.append(dict(node=node["id"], start=a, end=b, line=1+bisect_right(lines, a),
                              quote=text[a:b], roles=roles, flags=flags))
        if len(units) >= MAX_UNITS:
            if node["id"]+1 < len(graph["nodes"]):
                graph["truncated"] = True
            break
    return dict(schema=SCHEMA, text_sha256=digest(text), length=len(text),
                offsets="Unicode code points, zero based, end exclusive",
                status="Not yet judged", graph=graph, units=units)


def verify(text, packet):
    """Reconstruct, including relations, gaps, flags and extracted role offsets."""
    expected = analyse(text)

    def canonical(value):
        return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if canonical(expected) != canonical(packet):
        raise ValueError("Source, review links or wording differ from reconstruction.")
    return True


class Context:
    """Find bounded, separately attributed context for an exact source span."""

    def __init__(self, packet):
        graph = packet["graph"]
        self.nodes = graph["nodes"]
        self.units = packet["units"]
        self.starts = [u["start"] for u in self.units]
        self.by_node = defaultdict(list)
        self.links = defaultdict(list)
        self.gaps = defaultdict(list)
        self.partial = graph["truncated"]
        for i, u in enumerate(self.units):
            self.by_node[u["node"]].append(i)
        for e in graph["edges"]:
            self.links[e["from"]].append((e["kind"], e["to"]))
            if e["kind"] == "parent" and self.nodes[e["to"]]["kind"] in ("stem", "table_header"):
                self.links[e["to"]].append(("member", e["from"]))
        for gap in graph["gaps"]:
            self.gaps[gap["from"]].append(gap["reason"])

    def overlaps(self, a, b):
        i = max(0, bisect_right(self.starts, a)-1)
        while i < len(self.units) and self.starts[i] < b:
            if self.units[i]["end"] > a:
                yield i
            i += 1

    def inspect(self, a, b, budget=1500):
        hits = list(self.overlaps(a, b))
        seen, result, gaps = set(), [], set()
        if self.partial or not hits:
            gaps.add("incomplete structure")
        queue = [(i, "anchor") for i in hits]
        expanded, lists = set(), set()
        for i in hits:
            node = self.units[i]["node"]
            for j in (i+1, i-1):
                if 0 <= j < len(self.units):
                    other = self.units[j]
                    if ("exception" in other["roles"] or "condition" in other["roles"]
                            or _SUFFIX.match(other["quote"])):
                        if self.nodes[other["node"]]["parent"] == self.nodes[node]["parent"]:
                            queue.append((j, "nearby qualification"))
            if node in expanded:
                continue
            expanded.add(node)
            parent = self.nodes[node]["parent"]
            if parent is not None and parent not in lists and self.nodes[parent]["kind"] == "stem":
                lists.add(parent)
                siblings = [k for kind, k in self.links[parent] if kind == "member"]
                if siblings:
                    tail = siblings[-1]+1
                    if tail < len(self.nodes) and self.nodes[tail]["parent"] == self.nodes[parent]["parent"]:
                        for k in self.by_node[tail][:1]:
                            if "exception" in self.units[k]["roles"] or _SUFFIX.match(self.units[k]["quote"]):
                                queue.append((k, "after list"))
                    queue.extend((k, "list member") for s in siblings for k in self.by_node[s])
            for kind, target in self.links[node]:
                queue.extend((k, kind) for k in self.by_node[target])
                if self.nodes[target]["kind"] == "heading" and kind == "reference":
                    if target+1 < len(self.nodes) and self.nodes[target+1]["parent"] == target:
                        queue.extend((k, "section opening") for k in self.by_node[target+1])
                    gaps.add("check full referenced section")
            queue.extend((k, "same provision") for k in self.by_node[node])
        for i, reason in queue:
            if i in seen:
                continue
            seen.add(i)
            u = self.units[i]
            cost = u["end"] - u["start"]
            if reason == "anchor":
                cost -= max(0, min(b, u["end"])-max(a, u["start"]))
            gaps.update(self.gaps[u["node"]])
            if cost > budget:
                gaps.add("context limit")
                continue
            result.append(dict(unit=i, relation=reason))
            budget -= cost
        return dict(parts=result, gaps=sorted(gaps))


def same_operation(text, first, second):
    """A necessary check for automatic pairing. Never sufficient for inference."""
    keys = ("subject", "capacity", "action", "object", "recipient")

    def signature(unit):
        roles = unit["roles"]
        if unit["flags"] or not all(k in roles for k in ("subject", "action", "object", "modal")):
            return None
        return tuple(" ".join(text[slice(*roles[k])].casefold().split()) if k in roles else "" for k in keys)
    left = signature(first)
    return left is not None and left == signature(second)


def leads(packet, component):
    """Rank source locations and retain questions with no lexical leads."""
    from collections import Counter
    from math import log1p

    criterion, index = component.rsplit(".", 1)
    if criterion not in SEARCH or index not in ("0", "1", "2"):
        raise ValueError("Unknown component.")
    query = set(_tokens(SEARCH[criterion][int(index)]))
    counts, matches = Counter(), []
    for i, u in enumerate(packet["units"]):
        tokens = list(_tokens(u["quote"]))
        shared = query.intersection(tokens)
        counts.update(shared)
        if shared:
            matches.append((i, shared, len(tokens)))
    n = len(packet["units"])
    ranked = []
    for i, shared, length in matches:
        weight = sum(log1p((n-counts[t]+.5)/(counts[t]+.5)) for t in sorted(shared))
        ranked.append((-weight/(1+length/100), i))
    return [i for _, i in sorted(ranked)]


def review_queue(packet, component):
    """Keep the basis of every suggestion explicit. Never infer from zero hits."""
    ranked = leads(packet, component)
    lexical = set(ranked)
    # Use remaining space to sample different provisions. Do not give list
    # members credit for their inherited modal, or imply a component match.
    units = packet["units"]
    seen = {units[i]["node"] for i in ranked[:3]}

    def priority(i):
        roles = units[i]["roles"]
        return (-(2 * int("modal" in roles)
                  + int("action" in roles)
                  + int(bool({"trigger", "condition", "exception"} & roles.keys()))), i)

    more = sorted((i for i, unit in enumerate(units) if unit["roles"] and i not in lexical), key=priority)
    distinct, rest = [], []
    for i in more:
        node = units[i]["node"]
        (rest if node in seen else distinct).append(i)
        seen.add(node)
    return ([{"unit": i, "basis": "question terms"} for i in ranked] +
            [{"unit": i, "basis": "grammar only"} for i in distinct + rest])


def inspect_unit(packet, index):
    if type(index) is not int or not 0 <= index < len(packet["units"]):
        raise ValueError("Invalid location.")
    u = packet["units"][index]
    return Context(packet).inspect(u["start"], u["end"])
