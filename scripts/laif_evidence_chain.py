"""Deterministic evidence dependencies and role checks, without direction or grading."""
from collections import defaultdict, deque
import json
import re
from scripts import laif_document_reasoning as doc

LEGACY = "laif.evidence-chain.v1"
SCHEMA = "laif.evidence-chain.v2"
ROLES = ("subject", "capacity", "agent", "modal", "action", "object", "recipient",
         "trigger", "condition", "exception", "consequence")
QUESTIONS = (
    "Who exercises the authority, and in what capacity?",
    "Who or what is subject to that action?",
    "Does the restriction remove the action, or change who performs it?",
    "What actually changes for the affected party?",
    "Can both passages apply without withdrawing the same operation?",
    "Does any qualification change the group, timing or outcome?",
)


# Only break between coordinated predicates with an explicit new modal.
# A comma in a list, condition or company name is not an action boundary.
_JOIN = re.compile(r"(?:,\s*|\s+)(?:and|but|or|yet|whereas|while)\s+|,\s+", re.I)
_ADVERB = re.compile(r"(?:only|also|still|then|instead|immediately)\s+", re.I)


def _operations(text, unit, *, legacy=False):
    a, b = unit["start"], unit["end"]
    modes = list(doc._MODE.finditer(text, a, b))
    cuts = []
    for first, second in zip(modes, modes[1:]):
        joins = list(_JOIN.finditer(text, first.end(), second.start()))
        if joins:
            join = joins[-1]
            # A second clause inside a qualification is not independent.
            if (not doc._CLAUSE.search(text, join.end(), second.start())
                    and not (join[0].strip() == "," and doc._CLAUSE.search(text, a, first.start()))):
                cuts.append((join.start(), join.end()))
    bounds = [(a, b)] if not cuts else list(zip([a]+[v for _, v in cuts], [v for v, _ in cuts]+[b]))
    out = []
    for i, (lo, hi) in enumerate(bounds):
        lo, hi = doc._cut(text, lo, hi)
        if lo >= hi:
            continue
        inherited = unit["roles"] if "inherited wording" in unit["flags"] else None
        roles, flags = doc._roles(text, lo, hi, inherited)
        qualifiers = list(doc._CLAUSE.finditer(text, lo, hi))
        modal = roles.get("modal")
        end = hi
        while end > lo and text[end-1] in ".,;:!? ":
            end -= 1
        for m in qualifiers:
            key, x = m.lastgroup, m.start()
            if x != roles.get(key, [None])[0]:
                continue
            if not modal or x > modal[1]:
                stop = end
            elif x < modal[0]:
                # A comma can separate list items inside the subject. Only
                # use the last comma as a separator for a leading qualifier.
                leading = x == lo or bool(doc._MARK.fullmatch(text[lo:x]))
                comma = text.rfind(",", x, modal[0])
                has_tail = comma > x and bool(text[comma+1:modal[0]].strip())
                if legacy:
                    # Reproduce existing v1 exports exactly, including the
                    # historical first-comma hint when the boundary is unclear.
                    if not has_tail:
                        flags.append("uncertain qualifier boundary")
                        continue
                    stop = comma
                elif leading and has_tail:
                    stop = comma
                else:
                    # The apparent modal may itself belong to a condition
                    # (e.g. "If you are required to register, ..."). Never
                    # shrink the original hint to an incomplete fragment.
                    stop = max(roles[key][1], doc._cut(text, x, modal[0])[1])
                    if stop > modal[0]:
                        stop = end
                        flags.append("check the whole clause")
                    flags.append("uncertain qualifier boundary" if leading
                                 else "qualification within the wording before the modal")
                    if leading:
                        roles.pop("subject", None)
                if leading and has_tail and key != "consequence" and "capacity" not in roles:
                    roles["subject"] = list(doc._cut(text, comma+1, modal[0]))
            else:
                continue
            if stop > x:
                roles[key] = [x, stop]
        if i and "subject" not in roles and out and "subject" in out[-1]["roles"]:
            roles["subject"] = out[-1]["roles"]["subject"]
            flags.append("shared subject")
        if "action" in roles and "possible passive" not in flags:
            start = roles["action"][0]
            verb = _ADVERB.match(text, start, end)
            if verb and (following := doc._VERB.match(text, verb.end(), end)):
                roles["action"] = [start, following.end()]
                if "object" in roles:
                    _, stop = roles["object"]
                    if following.end() < stop:
                        roles["object"] = list(doc._cut(text, following.end(), stop))
                    else:
                        roles.pop("object")
        if "multiple actions" in flags:
            # Leave an ambiguous compound object unassigned.
            roles.pop("object", None)
            roles.pop("recipient", None)
        if len(bounds) > 1:
            flags.append("coordinated action")
        out.append(dict(start=lo, end=hi, roles=roles, flags=sorted(set(flags))))
    return out


def _surface(value):
    return " ".join(value.casefold().split())


def _compare(a, b):
    if not a or not b:
        return "unresolved"
    return "same wording" if _surface(a["quote"]) == _surface(b["quote"]) else "different wording"


class Index:
    """Operate on a freshly computed map, never trust imported roles or links."""

    def __init__(self, text, packet=None, *, schema=SCHEMA):
        if schema not in (SCHEMA, LEGACY):
            raise ValueError("Unknown inspection method.")
        self.schema = schema
        self.text = text
        self.packet = doc.analyse(text) if packet is None else packet
        if self.packet["text_sha256"] != doc.digest(text):
            raise ValueError("Source changed.")
        self.ctx = doc.Context(self.packet)
        self.units = self.packet["units"]
        self.nodes = self.packet["graph"]["nodes"]
        self.children = defaultdict(list)
        for n in self.nodes:
            self.children[n["parent"]].append(n["id"])

    def span(self, a, b):
        if type(a) is not int or type(b) is not int or not 0 <= a < b <= len(self.text):
            raise ValueError("Invalid source location.")
        return {"start": a, "end": b, "quote": self.text[a:b]}

    def operations(self, index):
        return [dict(**self.span(o["start"], o["end"]), flags=o["flags"],
                     roles={k: self.span(*s) for k, s in o["roles"].items()})
                for o in _operations(self.text, self.units[index], legacy=self.schema == LEGACY)]

    def trace(self, selected):
        """One-based passage numbers, retaining the reviewer’s selection order."""
        if (type(selected) is not list or not 1 <= len(selected) <= 2
                or any(type(i) is not int or not 1 <= i <= len(self.units) for i in selected)
                or len(set(selected)) != len(selected)):
            raise ValueError("Choose one or two distinct passage numbers.")
        anchors = [self._anchor(i-1) for i in selected]
        comparisons = []
        if len(anchors) == 2:
            first, second = (a["roles"] for a in anchors)
            comparisons = [{"role": k, "status": _compare(first.get(k), second.get(k))}
                           for k in ROLES if k in first or k in second or k in ("subject", "action", "object")]
        return dict(schema=self.schema, text_sha256=self.packet["text_sha256"], status="Not yet judged",
                    offsets=self.packet["offsets"], selected=selected, anchors=anchors,
                    comparison=comparisons, questions=list(QUESTIONS), between=self.between(anchors),
                    partial=self.ctx.partial, total_passages=len(self.units))

    def between(self, selections):
        """Expose gaps between successive citations without assigning a direction."""
        gaps = []
        cursor = None
        for a, b in sorted((s["start"], s["end"]) for s in selections):
            if cursor is not None and a > cursor:
                if a - cursor > 1200:
                    gaps.append(dict(start=cursor, end=a, omitted=True))
                else:
                    gap = self.span(cursor, a)
                    gaps.append(dict(**gap, omitted=False, spacing=not gap["quote"].strip(),
                                     passages=[j+1 for j in self.ctx.overlaps(cursor, a)]))
            cursor = b if cursor is None else max(b, cursor)
        return gaps

    def _anchor(self, i):
        u = self.units[i]
        related, gaps = self.dependencies([i])
        if self.text[u["start"]:u["end"]] != u["quote"]:
            raise ValueError("Stale location.")
        ops = self.operations(i)
        return dict(passage=i+1, line=u["line"], **self.span(u["start"], u["end"]),
                    roles=ops[0]["roles"] if len(ops) == 1 else {}, operations=ops,
                    flags=u["flags"], links=related, gaps=gaps)

    def dependencies(self, selected):
        """Separate source dependencies from suggestions. Never infer their polarity."""
        links = {}
        gaps = set()
        visited = set()
        pending = deque()
        anchors = set(selected)

        def add(j, reason, origin, track=False):
            if j in anchors:
                return
            if j not in links:
                v = self.units[j]
                links[j] = dict(passage=j+1, line=v["line"], **self.span(v["start"], v["end"]),
                                reasons=[])
            cause = dict(kind=reason, via=origin+1)
            if cause not in links[j]["reasons"]:
                links[j]["reasons"].append(cause)
            if track:
                pending.append(j)

        def attach(target, kind, origin, follow=False):
            members = self.ctx.by_node[target]
            if not members:
                gaps.add("unmapped block")
            for j in members:
                add(j, kind, origin, follow)

        for i in selected:
            pending.append(i)
        while pending:
            i = pending.popleft()
            node = self.units[i]["node"]
            if node in visited:
                continue
            visited.add(node)
            gaps.update(self.ctx.gaps[node])
            for kind, target in self.ctx.links[node]:
                target_kind = self.nodes[target]["kind"]
                if kind == "parent":
                    if target_kind == "heading":
                        attach(target, "heading", i)
                    else:
                        attach(target, "governing wording", i, True)
                elif kind == "member":
                    if self.nodes[node]["kind"] == "stem":
                        attach(target, "list member", i)
                elif kind in ("reference", "definition"):
                    attach(target, kind, i)
                    if target_kind == "heading":
                        gaps.add("inspect the full referenced section")
                        children = self.children[target]
                        if children:
                            attach(children[0], "section opening", i)
                    elif target_kind == "item" and self.nodes[target]["parent"] is not None:
                        attach(self.nodes[target]["parent"], "referenced introduction", i)
            # A condition can stand outside the selected sentence. Keep these
            # next to the quote, never count them as an automatic conclusion.
            if i in anchors:
                for j in (i-1, i+1):
                    if not 0 <= j < len(self.units):
                        continue
                    other = self.units[j]
                    if (self.nodes[other["node"]]["parent"] == self.nodes[node]["parent"]
                            and {"condition", "exception", "consequence", "trigger"} & other["roles"].keys()):
                        add(j, "nearby qualification", i)
            if self.nodes[node]["kind"] == "stem" and self.children[node]:
                tail = self.children[node][-1]+1
                if tail < len(self.nodes) and self.nodes[tail]["parent"] == self.nodes[node]["parent"]:
                    for j in self.ctx.by_node[tail][:1]:
                        if {"condition", "exception", "consequence"} & self.units[j]["roles"].keys():
                            add(j, "after list", i)
        for j in links:
            gaps.update(self.ctx.gaps[self.units[j]["node"]])
        if self.ctx.partial:
            gaps.add("incomplete map")
        return [links[j] for j in sorted(links)], sorted(gaps)


def verify(text, obj):
    if not isinstance(obj, dict):
        raise ValueError("Expected a saved review.")
    expected = Index(text, schema=obj.get("schema")).trace(obj.get("selected"))
    def canonical(x):
        return json.dumps(x, ensure_ascii=False, sort_keys=True, allow_nan=False)
    if canonical(obj) != canonical(expected):
        raise ValueError("Review differs from the source or the current method.")
    return True
