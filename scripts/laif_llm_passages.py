"""Plan exact half-open character spans of source text under UTF-8 byte budgets."""

from bisect import bisect_left, bisect_right
import re


_LINE_END = re.compile(r"\r\n|[\r\n\v\f\x85\u2028\u2029]")
_SENTENCE_END = re.compile(r"""[.!?。！？](?:["'”’)\]]*)(?:\s+|$)""")
_SPACE = re.compile(r"\s+")
_UNSPACED_END = re.compile(r"[。！？]")


def _check_budget(max_bytes):
    if type(max_bytes) is not int or max_bytes < 1:
        raise ValueError("The byte budget must be a positive integer.")


def _continuation(data, at):
    return at < len(data) and data[at] & 0xC0 == 0x80


def blocks(text: str, max_bytes: int, *, whole_tokens: bool = False) -> list[tuple[int, int]]:
    """Partition the whole source. In whole-token mode callers flag oversized indivisible spans."""
    _check_budget(max_bytes)
    data = text.encode("utf-8")
    result = []
    byte_start = char_start = 0
    while byte_start < len(data):
        end = min(byte_start + max_bytes, len(data))
        while _continuation(data, end):
            end -= 1
        if end == byte_start:
            if not whole_tokens:
                raise ValueError("A source character exceeds the UTF-8 block budget.")
            end = byte_start + len(text[char_start].encode("utf-8"))
        if end == len(data):
            result.append((char_start, len(text)))
            break
        if end > byte_start + 1 and data[end - 1:end + 1] == b"\r\n":
            end -= 1
        chunk = data[byte_start:end].decode("utf-8")
        width = len(chunk)
        boundaries = (_LINE_END, _SENTENCE_END, _UNSPACED_END, _SPACE) if whole_tokens else (_LINE_END, _SENTENCE_END, _SPACE)
        for boundary in boundaries:
            last = max((m.end() for m in boundary.finditer(chunk)), default=0)
            if last:
                width = last
                break
        else:
            if whole_tokens and not chunk[-1].isspace():
                # Leave an oversized uninterrupted token intact for the scanner to flag.
                while char_start + width < len(text) and not text[char_start + width].isspace():
                    width += 1
                    if text[char_start + width - 1] in "。！？":
                        break
        result.append((char_start, char_start + width))
        byte_start += len(text[char_start:char_start + width].encode("utf-8"))
        char_start += width
    return result


def _merge(ranges):
    """Merge touching or overlapping ranges supplied in source order."""
    merged = []
    for start, end in ranges:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def _translate_ranges(ranges, width):
    """Translate sorted disjoint spans by measuring successive source segments once."""
    result = []
    previous = translated_end = 0
    for start, end in ranges:
        translated_start = translated_end + width(previous, start)
        translated_end = translated_start + width(start, end)
        result.append((translated_start, translated_end))
        previous = end
    return result


def evidence_context(text: str, witnesses: list[tuple[int, int]], max_bytes: int) -> list[tuple[int, int]]:
    """Keep all verified anchors and share the remaining source bytes across their flanks.

    The budget covers the sum of the returned source slices. Any prompt labels
    or separators count separately. Empty input anchors produce no context.
    """
    _check_budget(max_bytes)
    checked = []
    for start, end in witnesses:
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
            raise ValueError("A witness has an invalid source character range.")
        checked.append((start, end))
    if not checked:
        return []
    data = text.encode("utf-8")
    if len(data) <= max_bytes:
        return [(0, len(text))]
    anchors = _translate_ranges(_merge(sorted(checked)), lambda a, b: len(text[a:b].encode("utf-8")))
    anchors_size = sum(end - start for start, end in anchors)
    if anchors_size > max_bytes:
        raise ValueError("The verified witnesses together exceed the UTF-8 context budget.")

    def expanded(radius):
        ranges = []
        for start, end in anchors:
            left = max(0, start - radius)
            right = min(len(data), end + radius)
            while _continuation(data, left):
                left += 1
            while _continuation(data, right):
                right -= 1
            ranges.append((left, right))
        return _merge(ranges)

    # Equal byte radii give distant anchors context on both sides. Recompute the
    # union so overlapping neighbourhoods spend their shared bytes only once.
    low, high = 0, max_bytes - anchors_size
    while low < high:
        radius = (low + high + 1) // 2
        cost = sum(end - start for start, end in expanded(radius))
        if cost <= max_bytes:
            low = radius
        else:
            high = radius - 1
    ranges = expanded(low)
    remaining = max_bytes - sum(end - start for start, end in ranges)

    # Spend the rounding remainder a character at a time, in stable source
    # order. Skip flanks that would overlap a neighbour or split a code point.
    while remaining:
        available = remaining
        for index, interval in enumerate(ranges):
            start, end = interval
            if start > (ranges[index - 1][1] if index else 0):
                left = start - 1
                while _continuation(data, left):
                    left -= 1
                if start - left <= remaining:
                    interval[0] = left
                    remaining -= start - left
            if end < (ranges[index + 1][0] if index + 1 < len(ranges) else len(data)):
                right = end + 1
                while _continuation(data, right):
                    right += 1
                if right - end <= remaining:
                    interval[1] = right
                    remaining -= right - end
        if remaining == available:
            break
    return _translate_ranges(_merge(ranges), lambda a, b: len(data[a:b].decode("utf-8")))


def complete_line_context(text, witnesses, max_bytes):
    """Keep intact extracted lines around every anchor within the source byte budget."""
    ends = [0, *(match.end() for match in re.finditer(r"\n", text))]
    if ends[-1] < len(text):
        ends.append(len(text))
    required = []
    for start, end in witnesses:
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
            raise ValueError("A witness has an invalid source character range.")
        required.append((ends[bisect_right(ends, start) - 1], ends[bisect_left(ends, end)]))
    padded = evidence_context(text, required, max_bytes)
    return [(ends[bisect_left(ends, start)], ends[bisect_right(ends, end) - 1])
            for start, end in padded]
