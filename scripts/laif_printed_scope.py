"""Recover printed scope around verified operations without assigning new effects."""
from hashlib import sha256
import re

_MARK = re.compile(r"(\(\w+\)|\d+[.)](?!\d)|[•*-](?=\s|$))\s*")
_ORDINAL = re.compile(r"[ \t]*(?:\d{1,6}[.)]|\((?:\d{1,6}|[a-zA-Z]{1,5})\))[ \t]+")
_CONNECTOR = re.compile(r"(?:provided(?:\s+however)?\s+that|except\s+that|on\s+condition\s+that|unless|subject\s+to)\s*[,，:]?", re.I)
_ROMAN = re.compile(r"x{0,3}(?:ix|iv|v?i{0,3})")


def _markers(mark):
    """Retain ambiguous (i) as both a letter and a numeral until its successor."""
    token = mark.strip("().")
    if token.isdecimal() and len(token) <= 8:
        return {mark.replace(token, "#"): int(token)}
    if mark in {"•", "-", "*"}:
        return {mark: None}
    case = "upper" if token.isupper() else "lower"
    options = {case: ord(token)} if len(token) == 1 and token.isalpha() else {}
    lower = token.lower()
    if token and (token.isupper() or token.islower()) and _ROMAN.fullmatch(lower):
        options["roman-" + case] = (10 * lower.count("x") + 5 * lower.count("v") + lower.count("i")
                                    - 2 * (lower.endswith("ix") or lower.endswith("iv")))
    return options


def _list_end(text, head_end, confirmed):
    """Require evidence for the first two children and follow one flat sequence."""
    pos = head_end
    end = previous = indent = None
    count = 0
    final_item = False
    lines = iter(text[head_end:].splitlines(keepends=True))
    for raw in lines:
        padding = len(raw) - len(raw.lstrip())
        start = pos + padding
        pos += len(raw)
        line = raw.strip()
        if not line or (indent is not None and padding != indent):
            break
        indent = padding
        marker = _MARK.match(line)
        if marker:
            options = _markers(marker[1])
            if count:
                options = {k: v for k, v in options.items()
                           if k in previous and (v is None or previous[k] + 1 == v)}
            if not options:
                break
            previous = options
            if not line[marker.end():]:
                # A standalone marker cannot stand in for its following text.
                raw = next(lines, "")
                start = pos + len(raw) - len(raw.lstrip())
                pos += len(raw)
                line = raw.strip()
                if not line or _MARK.match(line):
                    break
        elif previous or (not re.search(r"[;；](?:\s+(?:and|or))?$", line, re.I)
                          and not (final_item and line.endswith("."))):
            break
        else:
            previous = {}
        if count < 2 and not any(a <= start < b for a, b in confirmed):
            break
        final_item = bool(re.search(r";\s+(?:and|or)$", line, re.I))
        end = start + len(line)
        count += 1
        if line.endswith((".", "。", ":", "：", "—")):
            break
    return end if count >= 2 else None


def _local_conditions(text, covered):
    """Follow direct back-references inside a verified numbered sequence."""
    sections = list(re.finditer(r"(?m)^\((\d{1,6})\)", text))
    if len({m[1] for m in sections}) != len(sections):
        return
    for first, middle, last in zip(sections, sections[1:], sections[2:]):
        if not (int(first[1]) + 1 == int(middle[1]) == int(last[1]) - 1):
            continue
        if not all(any(a <= x.start() < b for a, b in covered) for x in (first, last)):
            continue
        ref = re.compile(r"\bsubsection\s+\(" + first[1] + r"\)(?!\s+(?:of|in|under)\b)", re.I)
        clause = text[middle.start():last.start()].rstrip()
        if ("\n\n" not in clause and ref.search(clause.splitlines()[0])
                and ref.search(text[last.start():].splitlines()[0])):
            yield first.start(), middle.start(), middle.start() + len(clause)


def _linked_runs(text, covered, spans, left, right, blocked_lists):
    """A shared heading can be linked separately to several verified children."""
    for match in re.finditer(r"(?m)^[^\n]+[—:：][ \t]*\n", text):
        a, b = match.span()
        if b in blocked_lists:
            continue
        if not any(x <= a and b - 1 <= y for x, y in spans):
            # An inline list may start with a separately quoted qualifying connector.
            starts = [x for x, y in spans if a < x < b and y == b - 1
                      and _CONNECTOR.fullmatch(text[x:y].strip())]
            if not starts:
                continue
            a = min(starts)
        end = _list_end(text, b, covered)
        if end and a <= left < right <= end:
            yield a, end
    for head, a, b in _local_conditions(text, covered):
        if head <= left < a and any(x <= head < y for x, y in spans):
            # Require the lead to be fully cited before linking the following subsection.
            cursor = head
            for x, y in sorted(covered):
                if x <= cursor or not text[cursor:x].strip():
                    cursor = max(cursor, y)
            if cursor >= a or not text[cursor:a].strip():
                yield head, b


def complete(reading, passage, source, *, blocked_lists=()):
    """Only link original, same-direction evidence. Leave all anchors intact."""
    base = source["start_offset"]
    context = list(reading.get("supporting_context", []))
    operations = {}
    for w in reading["witnesses"]:
        key = w["direction"], tuple(w.get("operative_offsets", (w["start_offset"], w["end_offset"])))
        operations.setdefault(key, []).append(w)
    for w in context:
        key = w["direction"], tuple(w["supports_operation"])
        if key in operations:
            operations[key].append(w)

    # Two operations can share a governing head and a trailing condition.
    # Carry both branches only if both were already verified between those bounds.
    links = {key: {(w["start_offset"], w["end_offset"]) for w in group if "supports_operation" in w}
             for key, group in operations.items()}
    for (direction, anchor), parts in operations.items():
        spans = []
        for part in parts:
            a, b = part["start_offset"] - base, part["end_offset"] - base
            if not 0 <= a < b <= len(passage) or passage[a:b] != part["exact_quote"]:
                raise ValueError("Evidence differs from selected source.")
            spans.append((a, b))
            # The segmenter can split an article or schedule number from the
            # rest of its printed line. Restore only that line's exact prefix.
            line = passage.rfind("\n", 0, a) + 1
            prefix = passage[line:a]
            if _ORDINAL.fullmatch(prefix) and _markers(prefix.strip()):
                spans.append((line, b))
        left, right = (x - base for x in anchor)
        if not 0 <= left < right <= len(passage):
            raise ValueError("Operation outside selected source.")
        for side, other in operations:
            if side != direction or other == anchor:
                continue
            shared = links[direction, anchor] & links[side, other]
            if (any(end <= min(anchor[0], other[0]) for _, end in shared)
                    and any(begin >= max(anchor[1], other[1]) for begin, _ in shared)):
                spans.append((other[0] - base, other[1] - base))
        start = passage.rfind("\n", 0, left) + 1
        prefix = passage[start:left].strip()
        if _CONNECTOR.fullmatch(prefix):
            spans.append((start, right))
        head = passage.find("\n", left)
        if head >= right and head + 1 not in blocked_lists and passage[start:head].rstrip().endswith(("—", ":", "：")):
            end = _list_end(passage, head + 1, spans)
            if end and not any(side != direction and other[0] < base + end and base + left < other[1]
                               for side, other in operations):
                spans.append((left, end))
        # A heading may be context on each child rather than an operation itself.
        covered = [(w["start_offset"] - base, w["end_offset"] - base)
                   for (side, _), group in operations.items() if side == direction for w in group]
        linked = []
        for a, b in _linked_runs(passage, covered, spans, left, right, blocked_lists):
            if not any(side != direction and other[0] < base + b and base + a < other[1]
                       for side, other in operations):
                linked.append((a, b))
        groups = []
        for a, b in sorted(spans):
            gap = passage[groups[-1][1]:a] if groups else ""
            if groups and not gap.strip() and gap.count("\n") <= 1:
                groups[-1][1] = max(groups[-1][1], b)
            else:
                groups.append([a, b])
        # An inferred sibling does not inherit a neighbouring operation's condition.
        for a, b in linked:
            if not any(x <= a and b <= y for x, y in groups):
                groups.append([a, b])
        for a, b in groups:
            if not any(w["start_offset"] < b + base and a + base < w["end_offset"] for w in parts):
                continue
            if any(w["start_offset"] == a + base and w["end_offset"] == b + base for w in parts):
                continue
            quote = passage[a:b]
            context.append(dict(direction=direction, supports_operation=list(anchor), start_offset=a + base,
                                end_offset=b + base, exact_quote=quote, quote_sha256=sha256(quote.encode()).hexdigest(),
                                extracted_line=source["start_line"] + passage.count("\n", 0, a),
                                relation="printed_scope"))
    return {**reading, "supporting_context": context}
