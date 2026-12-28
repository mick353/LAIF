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
STOP = frozenset("a an and are as at be by can do for from how in is its of on or the to what which who with that they their this these them its other under for how than when also what must shall should".split())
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
    return sha256(Path(__file__).read_bytes()).hexdigest()


def retrieve(text, components):
    """BM25 over the complete source. Require two distinct terms and deduplicate repeats."""
    from scripts.laif_functional_evidence import _classify, FRAME, DUTY, ADVICE, OPTION
    framed = bool(FRAME.search(text))
    queries = {cid: set(_tokens(question + " " + " ".join(name for name, _ in components[cid])))
               for cid, question in QUESTIONS.items()}
    vocabulary = set.union(*queries.values())
    lines = [m.end() for m in re.finditer(r"\r\n?|\n", text)]
    spans = list(passages(text))
    df = Counter()
    index = []
    size = 0
    for i, (a, b, _) in enumerate(spans):
        tokens = list(_tokens(text[a:b]))
        counts = Counter(t for t in tokens if t in vocabulary)
        df.update(counts.keys())
        size += len(tokens)
        # Reuse the existing provision routes on the complete sentence rather
        # than only on the 160 blocks selected for the detailed topic view.
        routes = {r["criterion"] for r in _classify(" ".join(text[a:b].split()))} if framed else set()
        if len(counts) >= 2 or routes:
            index.append((i, counts, len(tokens), routes))
    n = len(spans)
    avg = max(1, size / max(n, 1))
    idf = {t: log1p((n - f + .5) / (f + .5)) for t, f in df.items()}

    def quote(a, b):
        value = text[a:b]
        return dict(start_char=a, end_char=b, exact_quote=value,
                    extracted_line=1 + bisect_right(lines, a),
                    quote_sha256=sha256(value.encode()).hexdigest())

    rows = []
    for cid, query in queries.items():
        hits = []
        query_focus = set(_tokens(" ".join(name for name, _ in components[cid])))
        for i, counts, length, routes in index:
            common = sorted(query.intersection(counts))
            if cid not in routes and (len(common) < 2 or not any(
                    t in query_focus for t in common)):
                continue
            norm = 1.2 * (.25 + .75 * length / avg)
            rank = sum(idf[t] * counts[t] * 2.2 / (counts[t] + norm) for t in common)
            # Prefer agreement across retrieval methods without asserting truth.
            a, b, _ = spans[i]
            clause = text[a:b]
            force = 2 if DUTY.search(clause) else int(bool(ADVICE.search(clause) or OPTION.search(clause)))
            agreement = int(cid in routes and bool(common))
            hits.append((-(2 * agreement + force), -rank, i))
        selected = []
        seen = set()
        for _, _, i in sorted(hits):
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
                if cut or y-b > MAX or gap.strip() or "\f" in gap or len(gap.splitlines()) > 1:
                    break
                end = y
            if end > b:
                found["context_after"] = quote(spans[i+1][0], end)
            selected.append(found)
            if len(selected) == 3:
                break
        rows.append(dict(criterion_id=cid, question=QUESTIONS[cid], candidate_count=len(hits),
                         passages=selected, locations=[[spans[i][0], spans[i][1]] for _, _, i in sorted(hits)]))
    return rows
