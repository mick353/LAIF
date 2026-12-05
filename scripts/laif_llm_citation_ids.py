"""Number exact source slices so a local reader can cite repeated wording by position."""
import re

from scripts.laif_llm_passages import blocks


MAX_UNIT_BYTES = 380
# Whitespace after a Western terminator distinguishes "3.1" from a sentence
# ending. CJK terminators also separate sentences written without spaces.
_SENTENCE_END = re.compile(r"""(?:[.!?]+["'”’»)\]]*(?=\s|$)|[。！？]+["'”’»）)\]]*)""")
_LIST_PREFIX = re.compile(r"\s*(?:\d+(?:\.\d+)*|[A-Za-z])\.")

# The opt-in protocol keeps legacy catalogues stable. Unicode decimal digits
# cover localized enumerators. Marks that end sentences without a following
# space remain separate from periods used inside decimals and section numbers.
_CLOSING = r"""["'”’»›)\]）］】〕》〉」』]*"""
_BIDI_MARKS = r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]*"
_MULTILINGUAL_SENTENCE_END = re.compile(
    rf"(?:[.!?．]+{_CLOSING}{_BIDI_MARKS}(?=\s|$)|[。！？؟۔।॥]+[!?]*{_CLOSING}{_BIDI_MARKS})"
)
_MULTILINGUAL_LIST_PREFIX = re.compile(
    rf"\s*{_BIDI_MARKS}(?:\d+(?:[.．٫]\d+)*|[^\W\d_])[.．۔।॥]{_BIDI_MARKS}"
)


def _check_spans(text, spans):
    previous = 0
    for start, end in spans:
        if type(start) is not int or type(end) is not int or not previous <= start < end <= len(text):
            raise ValueError("Expected ordered, disjoint, nonempty source character spans.")
        previous = end


def _trim(text, start, end):
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _bounded(text, start, end):
    start, end = _trim(text, start, end)
    if start == end:
        return
    sentence = text[start:end]
    if len(sentence.encode("utf-8")) <= MAX_UNIT_BYTES:
        yield start, end
        return
    for left, right in blocks(sentence, MAX_UNIT_BYTES):
        left, right = _trim(text, start + left, start + right)
        if left != right:
            yield left, right


def units(text: str, spans: list[tuple[int, int]], *, multilingual: bool = False) -> list[tuple[int, int]]:
    """Split parent passages without rewriting their source text."""
    _check_spans(text, spans)
    sentence_end = _MULTILINGUAL_SENTENCE_END if multilingual else _SENTENCE_END
    list_prefix = _MULTILINGUAL_LIST_PREFIX if multilingual else _LIST_PREFIX
    result = []
    for left, right in spans:
        line_start = left
        for line in text[left:right].splitlines(keepends=True):
            sentence_start = 0
            for mark in sentence_end.finditer(line):
                if list_prefix.fullmatch(line, sentence_start, mark.end()):
                    continue
                result.extend(_bounded(text, line_start + sentence_start, line_start + mark.end()))
                sentence_start = mark.end()
            line_end = line_start + len(line)
            result.extend(_bounded(text, line_start + sentence_start, line_end))
            line_start = line_end
    return result


def catalog(text: str, source_units: list[tuple[int, int]], *, first_id: int = 1) -> str:
    """Print exact units, continuing a larger catalogue when first_id is supplied."""
    if type(first_id) is not int or first_id < 1:
        raise ValueError("The first catalogue ID must be a positive integer.")
    _check_spans(text, source_units)
    return "\n".join(f"[{index}] {text[start:end]}" for index, (start, end) in enumerate(source_units, first_id))


def resolve(text: str, spans: list[tuple[int, int]], source_units: list[tuple[int, int]], citation_id: int) -> dict:
    """Resolve one ID from this source catalogue. Equal quotes retain distinct locations."""
    if type(citation_id) is not int or not 1 <= citation_id <= len(source_units):
        raise ValueError("A citation ID must be a one-based integer present in the supplied catalogue.")
    _check_spans(text, spans)
    start, end = source_units[citation_id - 1]
    _check_spans(text, [(start, end)])
    for number, (left, right) in enumerate(spans, 1):
        if left <= start and end <= right:
            return {"id": citation_id, "passage": number, "start": start, "end": end, "quote": text[start:end]}
    raise ValueError("The cited source unit falls outside its parent passages.")
