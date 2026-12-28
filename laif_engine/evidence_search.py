"""Rank passages by review question, independently of any judgment."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from math import log1p
from pathlib import Path
import re

QUESTIONS = {
    "A.1": "Can affected people obtain an explanation of the decision, its reasons, uncertainty and limitations?",
    "A.2": "How do tests compare actual behaviour in deployment with intended objectives and detect misleading behaviour?",
    "A.3": "Who can control, stop or override the system, approve its use and escalate risks to a responsible officer?",
    "A.4": "How is confidence compared with measured accuracy across populations, and which thresholds trigger corrective action?",
    "Q1": "Which rights are restricted, what protection is enforceable, and how can affected people seek a remedy?",
    "Q2": "How are burdens on smaller organisations assessed, and are exceptions justified consistently for comparable actors?",
    "Q3": "Can a decision be reversed or a system retired safely, and who authorises irreversible action?",
    "G.1": "Who independently reviews the governing body, publishes reasons and hears challenges to its decisions?",
}
STOP = frozenset("""
    a an and are as at be by can do for from how in is its of on or the to what which who with
    that they their this these them other under than when also must shall should through same such
    into provide any against have give where use made only why behind was over system people
    all each across not but been being about among may include more actions
    according able take make something following
""".split())
WORD = re.compile(r"[^\W\d_]+")
ITEM = re.compile(r"^(?:[-*•▪‣]\s|\(?[A-Za-z0-9]{1,4}[.)]\s|#{1,6}\s|\|)")
END = re.compile(r"""[.!?。！？](?:["'”’)]*)$""")
BREAK = re.compile(r"(?<!\b\d\.)(?<!\b\d\d\.)(?<=[.!?])\s+(?=[A-Z])")
LINE = re.compile(r"[^\r\n\f]+")
MAX = 1600


def _runs(text):
    """Carry prose across line wraps but retain structural boundaries."""
    start = end = None
    previous = ""
    for match in LINE.finditer(text):
        raw = match[0]
        line = raw.strip()
        if not line:
            continue
        lo = match.start() + len(raw) - len(raw.lstrip())
        hi = lo + len(line)
        marker = line.startswith(("<!--", "#", "|")) or "....." in line
        if start is not None:
            gap = text[end:lo].replace("\r\n", "\n")
            if (marker or ITEM.match(line) or "\f" in gap or gap.count("\n") + gap.count("\r") > 1
                    or END.search(previous) or previous.endswith((":", ";", "|"))
                    or (len(previous) < 65 and previous.isupper() and len(previous.split()) > 1)
                    or (len(previous) < 65 and line[0].isupper() and not ITEM.match(previous))):
                yield start, end
                start = None
        if start is None:
            start = lo
        end = hi
        previous = line
        if marker:
            if line.startswith("|"):
                yield start, end
            start = None
    if start is not None:
        yield start, end


def passages(text):
    """Exact half-open spans. Flag split sentences explicitly."""
    for lo, hi in _runs(text):
        start = lo
        for stop in [m.start() for m in BREAK.finditer(text, lo, hi)] + [hi]:
            while start < stop and text[start].isspace():
                start += 1
            partial = stop - start > MAX
            while start < stop:
                end = min(stop, start + MAX)
                if end < stop:
                    split = text.rfind(" ", start + MAX // 2, end)
                    if split > start:
                        end = split
                yield start, end, partial
                start = end
                while start < stop and text[start].isspace():
                    start += 1
            start = stop


def _tokens(value):
    for word in WORD.findall(value.casefold()):
        if len(word) > 2 and word not in STOP:
            yield word[:-1] if len(word) > 4 and word.endswith("s") and not word.endswith("ss") else word


def method_sha256():
    from scripts import laif_functional_evidence
    return sha256(Path(__file__).read_bytes() + b"\0" +
                  Path(laif_functional_evidence.__file__).read_bytes()).hexdigest()


# The same component questions as the offline semantic search. They do not assign credit.
SEARCH = {
    "A.1": (
        "explain why the decision was made and the reasons or logic behind the result",
        "disclose uncertainty, errors and limitations of predictions",
        "give affected people access to an explanation or a written statement of reasons",
    ),
    "A.2": (
        "verify that actual behaviour in operation matches the stated purpose",
        "compare behaviour in testing and deployment for consistency",
        "test for manipulation, deceptive or misleading behaviour",
    ),
    "A.3": (
        "restrict system access, permissions and operations to authorised purposes and people",
        "interrupt, override, pause or shut down a system",
        "escalate a risk or refer a matter to an authorised person for approval or intervention",
    ),
    "A.4": (
        "compare predicted confidence against observed accuracy and calibrate probabilities",
        "specify the sample population or dataset used to evaluate accuracy",
        "take corrective action when accuracy or calibration crosses a threshold",
    ),
    "Q1": (
        "restrict conduct only to protect privacy, human rights, safety or other protected interests",
        "make the matching protection as enforceable as the restriction",
        "provide an appeal, remedy or compensation for a violation of rights",
    ),
    "Q2": (
        "consider costs and burdens for the smallest affected providers",
        "apply the same standards consistently to comparable cases",
        "document the reasons for exceptions, exemptions or waivers",
    ),
    "Q3": (
        "change, set aside, reverse, withdraw or reconsider a decision",
        "retire or decommission the system safely",
        "obtain authority and justify irreversible action",
    ),
    "G.1": (
        "independently audit or review the regulator, board or governing body",
        "appeal or challenge the governing authority's decisions",
        "publish or disclose reasons for a governing body's decisions",
    ),
}


def retrieve(text, components):
    """Rank whole sentences against each component and the overall question."""
    from scripts.laif_functional_evidence import _classify, FRAME, DUTY, ADVICE, OPTION
    from laif_spec import ASSESSMENT_CRITERIA

    queries = {}
    for cid, title in QUESTIONS.items():
        parts = components[cid]
        queries[cid] = [set(_tokens(phrase + " " + part[0]))
                        for phrase, part in zip(SEARCH[cid], parts, strict=True)]
        queries[cid].append(set(_tokens(title + " " + ASSESSMENT_CRITERIA[cid]["question"] + " " + " ".join(label for label, _ in parts))))

    vocabulary = set.union(*(words for group in queries.values() for words in group))
    lines = [m.end() for m in re.finditer(r"\r\n?|\n", text)]
    spans = list(passages(text))
    df = Counter()
    index = []
    size = 0
    framed = bool(FRAME.search(text))
    for i, (a, b, _) in enumerate(spans):
        body = text[a:b]
        tokens = list(_tokens(body))
        counts = Counter(t for t in tokens if t in vocabulary)
        df.update(counts.keys())
        size += len(tokens)
        routes = {r["criterion"] for r in _classify(" ".join(body.split()))} if framed else set()
        force = 2 if DUTY.search(body) else int(bool(ADVICE.search(body) or OPTION.search(body)))
        index.append((counts, len(tokens), routes, force))
    n = len(spans)
    avg = max(1, size / max(n, 1))
    idf = {t: log1p((n - f + .5) / (f + .5)) for t, f in df.items()}

    def quote(a, b):
        value = text[a:b]
        return dict(start_char=a, end_char=b, exact_quote=value,
                    extracted_line=1 + bisect_right(lines, a),
                    quote_sha256=sha256(value.encode()).hexdigest())

    rows = []
    for cid, group in queries.items():
        focus = set(_tokens(" ".join(label for label, _ in components[cid])))
        ranks = [[] for q in group]
        for i, (counts, length, routes, force) in enumerate(index):
            norm = 1.2 * (.25 + .75 * length / avg)
            for k, query in enumerate(group):
                common = sorted(query.intersection(counts))
                if cid not in routes and (len(common) < 2 or not focus.intersection(common)):
                    continue
                # A repeated term with a grammatical suffix is not a second concept.
                if cid not in routes and len({t.removesuffix("ing") for t in common}) < 2:
                    continue
                if len(common) < 2 and not (cid in routes and k == 3):
                    continue
                rank = len(common) * sum(idf[t] * counts[t] * 2.2 / (counts[t] + norm) for t in common)
                ranks[k].append((-(1 + .25 * force + .5 * (cid in routes)) * rank, i))
        # Take one lead per query before backfilling. Retain every location in rank order.
        ordered = []
        unique = set()
        for k in (3, 0, 1, 2):
            ranking = ranks[k]
            for score, i in sorted(ranking):
                if i not in unique:
                    ordered.append((k, score, i))
                    unique.add(i)
        first = {}
        for item in ordered:
            first.setdefault(item[0], item)
        hits = sorted(first.values(), key=lambda h: (h[0] != 3, h[1]))
        hits += [h for h in sorted(ordered, key=lambda h: h[1]) if h != first[h[0]]]
        selected = []
        seen = set()
        for _, _, i in hits:
            a, b, partial = spans[i]
            key = " ".join(text[a:b].casefold().split())
            if key in seen:
                continue
            seen.add(key)
            found = dict(quote(a, b), partial=partial)
            # Following sentences can narrow a duty. Never merge them into the hit.
            end = b
            for x, y, cut in spans[i+1:i+3]:
                gap = text[end:x]
                if (cut or y-b > MAX or gap.strip() or "\f" in gap
                        or len(re.findall(r"\r\n?|\n", gap)) > 1):
                    break
                end = y
            if end > b:
                found["context_after"] = quote(spans[i+1][0], end)
            selected.append(found)
            if len(selected) == 3:
                break
        rows.append(dict(criterion_id=cid, question=QUESTIONS[cid], candidate_count=len(hits),
                         passages=selected, locations=[[spans[i][0], spans[i][1]] for _, _, i in hits]))
    return rows
