"""Rank passages by review question, independently of any judgment."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from itertools import groupby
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


_DESCRIPTION = re.compile(r"^(?:an?|the) (?:[\w-]+ ){1,5}is an? |\bsuch as\b", re.I)
_DEFINITION = re.compile(r"\b(?:(?:is|are|as) defined (?:as|by|in)|means(?! (?:of|to|by))|refers? (?:generally )?to|has the meaning|encompass(?:es)?)\b", re.I)


def _pool(ranks):
    """Prefer unsampled components, then backfill in relevance order."""
    covered = set()
    for tier, rows in groupby(sorted(ranks), key=lambda row: row[0]):
        extras = []
        for _, _, i, parts in rows:
            if parts - covered:
                covered.update(parts)
                yield tier, i
            else:
                extras.append(i)
        for i in extras:
            yield tier, i


def retrieve(text, components):
    """Rank whole sentences against each component and the overall question."""
    from scripts.laif_functional_evidence import _classify, FRAME, DUTY, ADVICE, OPTION, EXAMPLE, NEGATIVE
    from laif_spec import ASSESSMENT_CRITERIA

    queries = {}
    for cid, title in QUESTIONS.items():
        parts = components[cid]
        queries[cid] = [set(_tokens(phrase + " " + part[0]))
                        for phrase, part in zip(SEARCH[cid], parts, strict=True)]
        queries[cid].append(set(_tokens(title + " " + ASSESSMENT_CRITERIA[cid]["question"] + " " + " ".join(label for label, _ in parts))))

    vocabulary = set.union(*(words for group in queries.values() for words in group))

    def stem(t):
        # Retrieval only. Two different prefixes must coincide within a clause.
        return t[:5]

    keys = {stem(t) for t in vocabulary}
    signals = {(cid, k): {stem(t) for t in q} for cid, group in queries.items()
               for k, q in enumerate(group[:3])}
    lines = [m.end() for m in re.finditer(r"\r\n?|\n", text)]
    spans = list(passages(text))
    df = Counter()
    index = []
    size = 0
    framed = bool(FRAME.search(text))
    for a, b, _ in spans:
        body = text[a:b]
        tokens = list(_tokens(body))
        counts = Counter(t for t in tokens if t in vocabulary)
        df.update(counts.keys())
        size += len(tokens)
        flat = " ".join(body.split())
        routes = {r["criterion"] for r in _classify(flat)} if framed else set()
        # A negative clause may matter just as much as an obligation.
        force = 2 if DUTY.search(flat) or NEGATIVE.search(flat) else int(bool(ADVICE.search(flat) or OPTION.search(flat)))
        # Definitions can still be material. Keep them, but let other
        # provisions lead. Treat short unpunctuated captions similarly.
        caption = len(flat) < 65 and not END.search(flat) and not force and not ITEM.match(flat)
        aside = bool(EXAMPLE.search(flat) or _DEFINITION.search(flat) or caption
                     or (force != 2 and _DESCRIPTION.search(flat)))
        related = set()
        for clause in re.split(r"[|;]", flat):
            roots = {stem(t) for t in _tokens(clause) if stem(t) in keys}
            related.update(key for key, words in signals.items() if len(words & roots) >= 2)
        index.append((counts, len(tokens), routes, force, aside, related))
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
        ranks = []
        for i, (counts, length, routes, force, aside, related) in enumerate(index):
            linked = {k for code, k in related if code == cid}
            lexical = set()
            scores = []
            norm = 1.2 * (.25 + .75 * length / avg)
            for k, query in enumerate(group):
                common = sorted(query.intersection(counts))
                # Keep all legacy lexical and provision-route locations. An
                # additional lead may use inflections absent from BM25.
                # For such a lead, score every query, even a one-word match,
                # but use the actual pair to decide component coverage.
                if not linked and not (cid in routes and k == 3):
                    if len(common) < 2:
                        continue
                    if cid not in routes and (not focus.intersection(common)
                            or len({t.removesuffix("ing") for t in common}) < 2):
                        continue
                if not linked and k != 3:
                    lexical.add(k)
                rank = len(common) * sum(idf[t] * counts[t] * 2.2 / (counts[t] + norm) for t in common)
                scores.append((1 + .25 * force + .5 * (cid in routes)) * rank)
            if scores:
                # One entry per location. Do not let the broad question
                # consume a passage before its component queries compete.
                broad_only = not linked and not lexical and cid not in routes
                tier = (broad_only, aside, not linked)
                ranks.append((tier, (-max(scores), -force), i, linked or lexical))
        hits = list(_pool(ranks))
        selected = []
        seen = set()
        for tier, i in hits:
            # Use a broad match only as a fallback when no narrower lead exists.
            if tier[0] and selected:
                break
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
                         passages=selected, locations=[[spans[i][0], spans[i][1]] for _, i in hits]))
    return rows
