"""Locate printed section-sign citations and candidate headings for offline navigation."""
import re

from scripts.laif_reading_structure import heading


SECTION_NUMBER = r"[0-9]+(?:\.[0-9]+)*[A-Za-z]?"
SECTION_SIGN = re.compile(rf"(?<!§)§[^\S\n]*(?P<number>{SECTION_NUMBER})(?:\([A-Za-z0-9]+\))*"
                          r"(?![\w(]|\.\w|\s*(?:[-–—]|\b(?:to|through)\b)\s*(?:\d|\())", re.I)
SIGN_HEADING = re.compile(rf"(?:#{{1,6}}\s+)?§\s*(?P<number>{SECTION_NUMBER})(?:\s+[—–-]\s+.+)?")


def section_sign_locations(nodes, first, last, span):
    """Pair literal citations with possible heading locations, without following them."""
    uses = []
    for row in nodes:
        if not first <= row["line"] <= last or row["kind"] in {"literal", "heading"}:
            continue
        if SIGN_HEADING.fullmatch(row["text"]):
            continue
        for match in SECTION_SIGN.finditer(row["text"]):
            start = row["start"] + match.start()
            end = row["start"] + match.end()
            if span is None or span[0] <= start and end <= span[1]:
                uses.append((match["number"].casefold(), match[0], row["line"], start, end))
    if not uses:
        return []
    headings = {}
    for row in nodes:
        if row["kind"] == "literal":
            continue
        signed = SIGN_HEADING.fullmatch(row["text"])
        title = heading(row["text"]) if row["kind"] == "heading" else None
        if signed:
            number = signed["number"].casefold()
        elif title and title[1] and title[1].startswith("section "):
            number = title[1].removeprefix("section ")
        else:
            continue
        headings.setdefault(number, []).append(row["line"])
    return [(label, line, start, end, headings.get(number, [])) for number, label, line, start, end in uses]
