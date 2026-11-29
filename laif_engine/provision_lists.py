"""Recover a list item's governing duty without losing its source wording."""
from __future__ import annotations

from dataclasses import dataclass
import re

MARKER = re.compile(r"^(?:\((?P<label>[a-zA-Z0-9]{1,4})\)|(?P<num>\d{1,3})[.)]|(?P<bullet>[-*•]))\s+")
LEAD = re.compile(r"\b(?:must|shall|(?:is|are) required to)\b[^.;:!?]{0,100}(?:[:—–]|-{2})\s*$", re.I)
NOT_OPERATIVE = re.compile(r"\b(?:should|could|might|proposal|example|training|syllabus|manual|"
                           r"discuss whether|illustrat\w*|recommend(?:s|ing)? (?:that|using)|choose|either|any one of|one or more)\b", re.I)
OPERATIVE_ITEM = re.compile(r"^(?:(?:promptly|also|directly)\s+)?(?:give|provide|notify|send|tell|communicate|"
                            r"disclose|explain|publish|permit|allow|review|revise|revoke|reverse|determine|"
                            r"assess|document|apply|record|justify|ensure|consider|protect)\b", re.I)
DOCUMENT = re.compile(r"\b(?:decisions?|rulings?|determinations?|notices?|letters?|notifications?|statements? of reasons)\b", re.I)
CONTENTS = re.compile(r"\b(?:include|contain|set out|specify|state|provide)\b", re.I)
LIMIT = 1600


@dataclass(frozen=True)
class ListItem:
    start: int
    head_end: int
    item_start: int
    end: int
    header: str
    item: str


def _level(marker):
    if marker["bullet"]:
        return "bullet"
    label = marker["label"] or marker["num"]
    if label.isdigit():
        return "number"
    if re.fullmatch(r"[ivxlcdm]+", label):
        return "roman"
    return "upper" if label.isupper() else "lower"


def items(text):
    """Recognise one explicitly introduced list and its same-level siblings.

    Headings, new paragraphs of ordinary prose, new list levels and optional
    alternatives end or disqualify a block. The emitted interval includes
    intervening siblings. Only the header and named item enter the relation test.
    """
    active = None
    level = None
    pending = []
    alternative = False
    fenced = ""
    for line in re.finditer(r"[^\r\n]+", text):
        raw = line.group()
        value = raw.strip()
        if not value:
            continue
        offset = line.start() + len(raw) - len(raw.lstrip())
        mark = re.match(r"^(\x60{3,}|~{3,})", value)
        if mark:
            token = mark[1]
            if not fenced:
                fenced = token
            elif token[0] == fenced[0] and len(token) >= len(fenced):
                fenced = ""
            active = None
            if not alternative:
                yield from pending
            pending = []
            continue
        if fenced:
            continue
        marker = MARKER.match(value)
        if active and marker and (level is None or _level(marker) == level):
            value_start = offset + marker.end()
            item = text[value_start:offset + len(value)]
            if offset + len(value) - active[0] <= LIMIT:
                pending.append(ListItem(active[0], active[1], value_start, offset + len(value), active[2], item))
            alternative |= bool(re.search(r"(?:[,;]\s*|\s)or[.;]?\s*$", item, re.I) or re.match(r"^or\b", item, re.I))
            level = _level(marker)
            continue
        if not alternative:
            yield from pending
        active, level, pending, alternative = None, None, [], False
        # Keep the governing sentence, excluding any earlier independent one.
        start = max((m.end() for m in re.finditer(r"(?<=[.!?])\s+(?=[A-Z])", value)), default=0)
        header = value[start:].replace("\u2060", "").replace("\u00ad", "")
        if ("|" in header or re.match(r"^[>#]", header) or NOT_OPERATIVE.search(header)
                or not LEAD.search(header)):
            continue
        active = offset + start, offset + len(value), header
    if not alternative:
        yield from pending


def proposition(item):
    lead = re.sub(r"[:—–-]+\s*$", "", item.header).rstrip()
    body = " ".join(item.item.replace("\u2060", "").replace("\u00ad", "").split())
    if re.search(r"\b(?:must|shall)(?: not)?$", lead, re.I) and OPERATIVE_ITEM.match(body):
        return lead + " " + body
    if DOCUMENT.search(lead) and CONTENTS.search(lead):
        return lead + " " + body
    return None
