"""Recover printed scope around verified operations without assigning new effects."""
from hashlib import sha256
import re

_MARK = re.compile(r"(\(\w+\)|\d+[.)]|[•*-])\s*")
_CONNECTOR = re.compile(r"(?:provided(?:\s+however)?\s+that|except\s+that|on\s+condition\s+that|unless|subject\s+to)\s*[,，:]?", re.I)


def _marker(line):
    match = _MARK.match(line)
    if not match:
        return None
    mark = match[1]
    token = mark.strip("().")
    if token.isdecimal():
        return mark.replace(token, "#"), int(token) if len(token) < 9 else -1
    if len(token) == 1 and token.isalpha():
        return ("upper" if token.isupper() else "lower"), ord(token)
    return mark, None


def _list_end(text, head_end, confirmed):
    """Require two independently cited children before following a flat run."""
    pos = head_end
    end = previous = None
    count = 0
    final_item = False
    for raw in text[head_end:].splitlines(keepends=True):
        start = pos + len(raw) - len(raw.lstrip())
        pos += len(raw)
        line = raw.strip()
        if not line or (count < 2 and not any(a <= start < b for a, b in confirmed)):
            break
        marker = _marker(line)
        if count and (marker or previous):
            if not marker or not previous or previous[0] != marker[0]:
                break
            if previous[1] is not None and marker[1] != previous[1] + 1:
                break
        if not marker and not re.search(r"[;；](?:\s+(?:and|or))?$", line, re.I):
            if not (final_item and line.endswith(".")):
                break
        final_item = bool(re.search(r";\s+(?:and|or)$", line, re.I))
        previous = marker
        end = start + len(line)
        count += 1
        if line.endswith((".", "。", ":", "：", "—")):
            break
    return end if count >= 2 else None


def complete(reading, passage, source):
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
        if head >= right and passage[start:head].rstrip().endswith(("—", ":", "：")):
            end = _list_end(passage, head + 1, spans)
            if end and not any(side != direction and other[0] < base + end and base + left < other[1]
                               for side, other in operations):
                spans.append((left, end))
        groups = []
        for a, b in sorted(spans):
            gap = passage[groups[-1][1]:a] if groups else ""
            if groups and not gap.strip() and gap.count("\n") <= 1:
                groups[-1][1] = max(groups[-1][1], b)
            else:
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
