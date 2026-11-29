"""Deterministic, provisional eight-criterion documentary judgments.

This module evaluates explicit documentary requirements. It does not validate
implementation, legal applicability, or the truth of a document's assertions.
"""
from __future__ import annotations

from bisect import bisect_right
import hashlib
import re
from pathlib import Path

from functools import lru_cache
from laif_engine import coupling_consistency, documentary_clause, provision_lists, reversibility, transparency
from laif_spec import ASSESSMENT_CRITERIA

SCHEMA = "laif.automatic-criteria.v2"
A1_PLAIN_REASONS = (
    r"\b(?:tell|tells|inform|informs|show|shows)\b[^.;|]{0,60}\b(?:"
    r"how (?:[\w'-]+ ){1,4}(?:reach(?:ed|es)?|made|arrived at)\b|"
    r"why (?:[\w'-]+ ){1,5}(?:refused?|denied|approved?|rejected|selected)\b)"
)
GOVERNING_ACTOR = r"\b(?:(?:governance|governing|oversight) (?:actors?|bod(?:y|ies)|committees?|boards?|authorit(?:y|ies))|regulators?|boards?|committees?)\b"
# Each component needs its own contextual witness, not a document-wide keyword.
# Patterns within a component are conjunctive within one clause.
RULES = {
    "A.1": (
        ("explanations of decisions or outputs", (
            r"explain\w*|explanation\w*|meaningful account|"
            r"\b(?:give|provid\w*|supply|communicat\w*|disclos\w*)\b[^.;|]{0,50}\breasons?\b|"
            + A1_PLAIN_REASONS,
            r"decision\w*|output\w*|prediction\w*|\b(?:outcomes?|applications?|claims?|appeals?|determinations?)\b",
        )),
        ("uncertainty and limitations", (
            r"uncertain\w*|confidence|\bhow (?:sure|certain|reliable)\b",
            r"limit\w*|error\w*|accuracy|\b(?:leaves? out|cannot account for|could be wrong)\b",
            r"disclos\w*|communicat\w*|\bprovid(?:e[sd]?|ing)\b|explain\w*|show|report\w*|\b(?:say|says|tell|state)\b",
        )),
        ("access for affected people", (
            r"affected|individual\w*|person\w*|user\w*|\b(?:applicants?|claimants?|anyone whose)\b",
            r"access|obtain|request|\bprovid(?:e[sd]?|ing)\b|\b(?:receive|get|copy of)\b",
            r"explan\w*|account|\breasons?\b",
        )),
    ),
    "A.2": (
        ("alignment of stated and implemented objectives", (r"stated|declared|intended", r"objectiv\w*|goal\w*", r"implement\w*|actual|behavio\w*", r"correspond\w*|align\w*|match\w*|consisten\w*")),
        ("consistent behaviour in testing and deployment", (r"evaluat\w*|test\w*", r"deploy\w*|operat\w*", r"same|consisten\w*|correspond\w*", r"behavio\w*")),
        ("checks for misleading behaviour", (r"decept\w*|mislead\w*|conceal\w*|gaming", r"detect\w*|test\w*|audit\w*|prevent\w*|monitor\w*")),
    ),
    "A.3": (
        ("defined operating boundaries", (
            r"\b(?:operating|operational|resource|access|action|capability) (?:boundar(?:y|ies)|limits?|limitations?|constraints?)\b|"
            r"\b(?:limits?|boundaries|constraints?) (?:on|for|of|to) (?:actions?|access|resources?|operations?|capabilities)\b|"
            r"\bscope (?:limits?|limitations?|constraints?) mechanisms?\b",
        )),
        ("interruption or deactivation", (r"interrupt\w*|deactivat\w*|disengag\w*|halt\w*|shut.?down|supersede|stop", r"system\w*|model\w*|operat\w*|AI")),
        ("escalation to an authorised person", (
            r"\bescalat\w*\b|\b(?:refer|referral|referred|referring)\b[^.;]{0,65}\b(?:incidents?|exceptions?|breach(?:es)?|anomal\w*)\b|"
            r"\b(?:incidents?|exceptions?|breach(?:es)?|anomal\w*)\b[^.;]{0,65}\b(?:refer|referred|notify|notified)\b",
            r"\b(?:officers?|committees?|boards?|authori[sz]ed (?:persons?|owners?)|human (?:operators?|reviewers?|supervisors?|decision.makers?)|to (?:a |the )?human)\b",
        )),
    ),
    "A.4": (
        ("comparison of confidence with measured accuracy", (r"confidence|probabilit\w*|uncertain\w*", r"calibrat\w*|observed accuracy|empirical accuracy", r"compar\w*|measur\w*|test\w*|evaluat\w*|validat\w*")),
        ("a defined evaluation population", (r"calibrat\w*|accuracy|confidence", r"population|sample|dataset|data set|subgroup|intended use")),
        ("review thresholds and corrective action", (r"calibrat\w*|accuracy|confidence", r"threshold|tolerance|error rate", r"review|correct\w*|recalibrat\w*|suspend\w*|retest")),
    ),
    "Q1": (
        ("a restriction linked to a protected interest", (r"restrict\w*|prohibit\w*|permission|permitted|allow\w*", r"right\w*|privacy|liberty|dignity|human interest|safety", r"protect\w*|safeguard\w*|unless|only if|condition")),
        ("equally enforceable protection", (r"protection|safeguard|right\w*", r"equally enforceable|same.{0,35}(?:force|enforceab)|equivalent.{0,35}(?:force|enforceab)", r"restrict\w*|permission|obligation")),
        ("remedy when the protection fails", (r"protection|safeguard|right\w*", r"remedy|redress|appeal|challenge", r"fail\w*|breach|violat\w*|denied")),
    ),
    "Q2": (
        ("consideration of the smallest affected actor", (r"smallest|small.{0,20}(?:actor|organi[sz]ation|provider)|individual actor", r"burden|proportion\w*|effect\w*|impact\w*|feasib\w*")),
        ("reasoning that applies across comparable actors", (r"all|every|universal\w*|comparab\w*", r"actor\w*|organi[sz]ation\w*|provider\w*|case\w*", r"same|consisten\w*|generali[sz]\w*|equal\w*")),
        ("justified exceptions", (r"exception\w*|exemption\w*", r"justif\w*|reason\w*|proportion\w*", r"document\w*|record\w*|review\w*")),
    ),
    "Q3": (
        ("revision or withdrawal of decisions", (r"\brevis(?:e[sd]?|ing|ions?|ab(?:le|ility))\b|\brevers(?:e[sd]?|ing|als?|ib(?:le|ility))\b|\b(?:rollback|roll back|withdraw\w*)\b", r"\b(?:decisions?|systems?|polic(?:y|ies)|deployments?)\b")),
        ("safe decommissioning", (r"decommission\w*|phas\w* out|retir\w*", r"safely|safe|risk\w*|harm\w*|transition")),
        ("justification and authority for irreversible action", (r"irreversib\w*|cannot be undone|permanent", r"justif\w*|proportion\w*", r"authoris\w*|authoriz\w*|approv\w*|authority")),
    ),
    "G.1": (
        ("review of the governance actors themselves", (
            rf"\b(?:independent|external) (?:audit|review|scrutiny) of (?:the |each )?{GOVERNING_ACTOR}|"
            rf"{GOVERNING_ACTOR} (?:(?:itself|themselves) )?(?:(?:must|shall|should|may)(?: also)? )?"
            r"(?:undergo(?:es)?|faces?|be subject to|submit to) (?:an? )?(?:independent|external) (?:audit|review|scrutiny)\b|"
            rf"{GOVERNING_ACTOR} (?:(?:must|shall|should|may)(?: also)? )?(?:be |is |are )?(?:independently|externally) "
            r"(?:audited|reviewed|scrutinised|scrutinized)\b",
        )),
        ("challenge to governance decisions", (r"governance|regulator\w*|governing|board|committee", r"appeal|challenge|contest\w*|redress", r"decision\w*|action\w*|rule\w*")),
        ("transparency of governance reasoning", (r"governance|regulator\w*|governing|board|committee", r"publish\w*|disclos\w*|transparen\w*", r"reason\w*|decision\w*|record\w*")),
    ),
}
OBLIGATION = re.compile(r"\b(?:must|shall|required|requires?|mandatory|responsib\w*|procedures? (?:are|is)|mechanisms? (?:are|is)|polic(?:y|ies) (?:are|is))\b", re.I)
WEAK = re.compile(r"\b(?:should|could|may|encourag\w*|recommend\w*|aim\w*)\b", re.I)
DENIAL = re.compile(
    r"\b(?:need not|not (?:be )?required|no (?:requirement|obligation)|not mandatory|may ignore|"
    r"(?:must|shall) (?:not|never) (?:be )?(?:explain\w*|disclos\w*|review\w*|record\w*|provid\w*|"
    r"allow\w*|deactivat\w*|interrupt\w*|escalat\w*|suspend\w*))\b", re.I,
)
NEGATED_MODAL = re.compile(r"\b(?:must|shall) (?:never|not (?!only\b))", re.I)
QUALIFIED_SCOPE = re.compile(
    r"\b(?:except (?:where|when|for|as|if)|subject to (?:any|the) exceptions?|"
    r"(?:where|when|if) (?:practicable|feasible|possible|appropriate)|unless exempt\w*)\b", re.I,
)
HYPOTHETICAL = re.compile(r"\b(?:for example|example\s*:|hypothetical|illustrat\w*|suppose|imagine|example of|previously(?! (?:awarded|refused|rejected|approved|decided|issued|imposed|granted)\b)|historically)\b", re.I)
BOUNDARY = re.compile(r"[ \t]*\|[ \t]*|(?<=;)\s+|(?<=[.!?])\s+(?=[A-Z])|(?<=[.!?])(?=(?:GOVERN|MAP|MEASURE|MANAGE)\s+\d)")
WRAP_CONNECTOR = re.compile(r"\b(?:must|shall|and|or|of|to|for|the|by|with|a|an|that)$", re.I)
CONTEXT_BREAK = re.compile(r"^(?:#{1,6}(?:\s|$)|>\s|```|~~~|\f|\[?PAGE\b)", re.I)
TRAILING_SENTENCE = (".", "!", "?", ":", ";", "|", "\f")
FENCE = re.compile(r"^[ \t]{0,3}(\x60{3,}|~{3,})(.*)$")
COMPILED_RULES = {criterion: tuple((label, tuple(re.compile(pattern, re.I) for pattern in patterns))
                                    for label, patterns in components) for criterion, components in RULES.items()}


# A requirement to teach, document or investigate a service duty supplies evidence
# about that activity. Its embedded description cannot establish the service duty.
A1_MODAL = r"(?:must|shall|should|may|need not|(?:is|are) required to)"
A1_MATERIAL = r"(?:guides?|manuals?|handbooks?|brochures?|booklets?|syllab(?:us|i)|courses?|classes?|workshops?|lessons?|training (?:materials?|sessions?))"
A1_INDIRECT = re.compile(
    rf"\b{A1_MODAL}\s+(?:(?:not|never)\s+)?(?:attend|study|learn|teach|train|instruct)\b|"
    rf"\b{A1_MATERIAL}\s+{A1_MODAL}\b|"
    rf"\b{A1_MODAL}\s+(?:write|draft|prepare|produce|publish|update|develop|design|complete|take|deliver|run)\s+"
    rf"(?:(?:a|an|the|new|staff|training|internal)\s+){{0,3}}{A1_MATERIAL}\b|"
    rf"\b{A1_MODAL}\s+(?:write|draft|publish)\s+(?:a|an|the) (?:paper|article|report|memo) (?:on|about)\b|"
    rf"\b{A1_MODAL}\s+(?:write about|document|describe|outline|teach) how to\b|"
    rf"\b{A1_MODAL}\s+(?:record|investigate|explore|check|assess|consider|review|discuss|report)\s+(?:on\s+)?whether\b|"
    r"\b(?:show|teach) (?:staff|trainees|students|participants) how to\b|"
    rf"\bfor (?:a|an|the) {A1_MATERIAL} (?:on|about)\b", re.I,
)
A1_GRANT = re.compile(
    r"\b(?:(?:affected (?:people|parties|persons?)|persons?|users?|individuals?|applicants?|claimants?)|"
    r"anyone whose (?:claim|case|application) (?:was|is|has been) decided)\s+"
    r"(?P<grant>(?:is|are) (?:not )?entitled to|(?:has|have) (?:no|the|a) right to)\s+"
    r"(?:(?:request|obtain|receive|get|access|ask for)\s+)?(?:(?:a|the|their|written|copy|of)\s+){0,5}"
    r"(?:reasons?|explanations?|account)\b", re.I,
)
A1_DENIED_DIRECT = re.compile(r"\b(?:must|shall) (?:not|never) (?:tell|inform|say|show)\b", re.I)
# Keep independent duties in mixed training/service sentences separate only
# when the next conjunct has its own modal or entitlement.
A1_COORDINATE = re.compile(
    rf",?\s+(?:and|but)\s+(?=(?:[\w'-]+\s+){{0,5}}(?:{A1_MODAL}\b|(?:is|are) (?:not )?entitled\b|(?:has|have) (?:no|a|the) right\b))", re.I,
)


def _soft_wrap(previous: str, following: str) -> bool:
    previous, following = previous.strip(" \t\r\n"), following.strip(" \t\r\n")
    return bool(previous and following and re.match(r"[a-z]", following)
                and not previous.endswith(TRAILING_SENTENCE)
                and "|" not in previous and "|" not in following
                and not CONTEXT_BREAK.match(previous)
                and (len(previous) >= 60 or WRAP_CONNECTOR.search(previous)))


def _physical_blocks(text: str):
    """Allow narrow layout continuations while retaining actual source offsets."""
    start = offset = 0
    previous = ""
    for line in text.splitlines(keepends=True):
        if offset and not _soft_wrap(previous, line):
            yield start, offset
            start = offset
        offset += len(line)
        previous = line
    if start < offset:
        yield start, offset


def clauses(text):
    """Keep exact offsets; never join disjoint source passages into a witness."""
    for block_start, block_end in _physical_blocks(text):
        start = block_start
        for boundary in BOUNDARY.finditer(text, block_start, block_end):
            yield from _exact_clause(text, start, boundary.start())
            start = boundary.end()
        yield from _exact_clause(text, start, block_end)


def _exact_clause(text: str, start: int, stop: int):
    raw = text[start:stop]
    value = raw.strip()
    if value:
        offset = start + len(raw) - len(raw.lstrip())
        yield offset, offset + len(value), value


def _fenced_offsets(text: str) -> list[int]:
    """Locate Markdown fence boundaries without treating their contents as requirements."""
    offsets = []
    offset = 0
    opening = ""
    for line in text.splitlines(keepends=True):
        mark = FENCE.match(line)
        if mark:
            delimiter, suffix = mark.groups()
            if not opening:
                opening = delimiter
                offsets.append(offset)
            elif delimiter[0] == opening[0] and len(delimiter) >= len(opening) and not suffix.strip():
                opening = ""
                offsets.append(offset)
        offset += len(line)
    return offsets


def _polarity(text: str, quote_length: int, fenced: bool) -> tuple[str, str]:
    if fenced:
        return "CONTEXT_REVIEW_REQUIRED", "The passage is in a fenced block. Check how the document introduces it."
    if quote_length > 1600 or HYPOTHETICAL.search(text) or text.rstrip().endswith("?"):
        return "CONTEXT_REVIEW_REQUIRED", "This passage is illustrative, historical, a question or unusually long."
    if QUALIFIED_SCOPE.search(text):
        return "CONTEXT_REVIEW_REQUIRED", "The passage contains an exception or qualifying condition."
    denial = DENIAL.search(text)
    if (denial or NEGATED_MODAL.search(text)) and len(OBLIGATION.findall(text)) > 1:
        return "CONTEXT_REVIEW_REQUIRED", "More than one obligation or denial appears in the passage."
    if denial:
        return "CONTRARY_REQUIREMENT", "The passage contains an explicit denial or prohibition."
    if NEGATED_MODAL.search(text):
        return "CONTEXT_REVIEW_REQUIRED", "The passage contains a prohibition whose scope needs review."
    if OBLIGATION.search(text) and not WEAK.search(text):
        return "EXPLICIT_REQUIREMENT", "The passage contains obligation wording."
    return "QUALIFIED_MENTION", "The passage mentions the component with weak or absent obligation wording."


def _a1_parts(parts):
    """Keep exact source offsets when a training clause adjoins a separate duty."""
    result = []
    for start, end, quote, searchable, fenced in parts:
        if (not A1_INDIRECT.search(searchable) or fenced or len(quote) > 1600
                or HYPOTHETICAL.search(searchable) or QUALIFIED_SCOPE.search(searchable)):
            result.append((start, end, quote, searchable, fenced))
            continue
        previous = 0
        for boundary in A1_COORDINATE.finditer(quote):
            part = quote[previous:boundary.start()]
            result.append((start + previous, start + boundary.start(), part, re.sub(r"\s+", " ", part), fenced))
            previous = boundary.end()
        part = quote[previous:]
        result.append((start + previous, end, part, re.sub(r"\s+", " ", part), fenced))
    return result


def _a1_polarity(text, quote_length, fenced, label):
    if A1_INDIRECT.search(text):
        return "CONTEXT_REVIEW_REQUIRED", "The stated duty concerns instruction, documentation or inquiry. Check who owes the underlying service."
    polarity, reason = _polarity(text, quote_length, fenced)
    grant = A1_GRANT.search(text) if label == "access for affected people" else None
    if grant:
        if polarity in {"CONTEXT_REVIEW_REQUIRED", "CONTRARY_REQUIREMENT"} or WEAK.search(text):
            return polarity, reason
        if re.search(r"\b(?:not|no)\b", grant["grant"], re.I):
            return "CONTRARY_REQUIREMENT", "The passage expressly denies access as an entitlement."
        return "EXPLICIT_REQUIREMENT", "The passage gives the affected person an express entitlement."
    if (polarity == "CONTEXT_REVIEW_REQUIRED" and A1_DENIED_DIRECT.search(text)
            and len(OBLIGATION.findall(text)) == 1 and not fenced and quote_length <= 1600
            and not HYPOTHETICAL.search(text) and not QUALIFIED_SCOPE.search(text)):
        return "CONTRARY_REQUIREMENT", "The passage prohibits giving the information."
    return polarity, reason


# Q3 asks who can change a decision. A duty to discuss revision or change a
# decision notice does not give anyone power to change the decision itself.
_REVIEW_ACTOR = (r"(?:(?:the|an?|each|any|every) )?(?:(?:independent|appeals?|review|oversight|"
                 r"licensing|responsible|authorised|authorized|service|governing) ){0,2}"
                 r"(?:boards?|panels?|officers?|operators?|providers?|agenc(?:y|ies)|authorit(?:y|ies)|"
                 r"regulators?|committees?|tribunals?|courts?|directors?|managers?|reviewers?)")
_DECISION = (r"(?:(?:the|an?|any|each|its|their|that|this|these|those) )?"
             r"(?:(?:earlier|initial|original|existing|prior|previous|final|deployment|eligibility|"
             r"admission|automated|adverse|licensing|access|allocation|suspension|policy|governance) ){0,2}"
             r"(?:decisions?|rulings?|determinations?)\b"
             r"(?! (?:notices?|records?|logs?|registers?|files?|summar(?:y|ies)|templates?|"
             r"reports?|letters?|forms?|deadlines?|dates?|makers?|workflows?|process(?:es)?)\b)")
_CHANGE = r"(?:reopen|revise|reverse|rescind|revoke|withdraw|overturn|vary|amend|modify|alter|change|set aside|roll back)"
_CHANGED = r"(?:reopened|revised|reversed|rescinded|revoked|withdrawn|overturned|varied|amended|modified|altered|changed|set aside|rolled back)"
_PREFACE = r"^\s*(?:(?:on appeal|on review|upon reconsideration|when new evidence emerges),\s*)?"
_MODAL = (r"(?P<modal>must not|shall not|may not|cannot|can never|may never|"
          r"must|shall|may|is (?:expressly )?(?:authori[sz]ed|empowered|permitted) to|"
          r"has (?:the )?(?:power|authority) to)")
_ACTIVE_REVISION = re.compile(_PREFACE + r"(?P<no>no )?" + _REVIEW_ACTOR + " " + _MODAL
                              + r" " + _CHANGE + r"(?: or " + _CHANGE + r")? " + _DECISION, re.I)
_PASSIVE_REVISION = re.compile(_PREFACE + _DECISION + r" (?:(?:is|are) final and )?(?P<modal>must not|shall not|may not|cannot|"
                               r"can never|may never|must|shall|may) be " + _CHANGED + r"\b", re.I)
_REVISION_PROCEDURE = re.compile(
    _PREFACE + "(?:" + _REVIEW_ACTOR + r"|(?:the|this|each) (?:policy|procedure|framework)) "
    + r"(?:must|shall) (?:allow|enable|provide for|permit) (?:the )?"
    + r"(?:revision|withdrawal|reversal|amendment)(?: or (?:revision|withdrawal|reversal|amendment))? of "
    + _DECISION, re.I)
_LIMITED_DENIAL = re.compile(r"\b(?:until|unless|before|during|without|except|pending|only if|prior to)\b", re.I)
_LATER_QUALIFIER = re.compile(r"\b(?:except|unless|subject to|would|but|however|should|could|"
                              r"must|shall|may|cannot|can never|only for (?:training|illustration))\b", re.I)


def _revision_witness(text, quote_length, fenced, base_match):
    active = _ACTIVE_REVISION.match(text)
    relation = active or _PASSIVE_REVISION.match(text)
    procedure = None if relation else _REVISION_PROCEDURE.match(text)
    if not (relation or procedure or base_match):
        return None
    generic = _polarity(text, quote_length, fenced)
    if fenced or quote_length > 1600 or HYPOTHETICAL.search(text) or QUALIFIED_SCOPE.search(text):
        return generic
    if not (relation or procedure):
        return "QUALIFIED_MENTION", "Revision wording is present. Check who can change which decision."
    end = (relation or procedure).end()
    modal = relation["modal"].casefold() if relation else ""
    if active and active["no"] and modal != "may":
        return "CONTEXT_REVIEW_REQUIRED", "Check whether the negative wording limits a duty or the power itself."
    denial = bool(active and active["no"]) or modal in {
        "must not", "shall not", "may not", "cannot", "can never", "may never"}
    if relation and not active and modal == "may" and not re.match(" by " + _REVIEW_ACTOR + r"\b", text[end:], re.I):
        return "QUALIFIED_MENTION", "The passage describes a possible change without identifying who may make it."
    if _LATER_QUALIFIER.search(text[end:]) or (denial and _LIMITED_DENIAL.search(text[end:])):
        return "CONTEXT_REVIEW_REQUIRED", "Check the limit or additional duty attached to the revision power."
    if denial:
        return "CONTRARY_REQUIREMENT", "The passage expressly withholds the power to change the stated decision."
    return "EXPLICIT_REQUIREMENT", "The passage assigns a revision power or requires a procedure for changing the stated decision."


def _linked_passages(text, parts):
    """Offer only contiguous source context to rules that resolve a named reference."""
    for index, (start, end, _, _, fenced) in enumerate(parts):
        if fenced:
            continue
        substantive = 1
        crossed_list_gap = False
        for other_start, other_end, tail, _, other_fence in parts[index + 1:index + 4]:
            gap = text[end:other_start]
            list_gap = gap.count("\n") > 1
            connector = tail.lower().strip(" ;,") in {"and", "or"}
            if (other_fence or any(c not in " \t\r\n" for c in gap) or gap.count("\n") > 2
                    or list_gap and not (connector or provision_lists.MARKER.match(tail))
                    or other_end - start > 1100):
                break
            if CONTEXT_BREAK.match(tail) or CONTEXT_BREAK.match(text[start:end]):
                break
            quote = text[start:other_end]
            if any(mark in quote for mark in ("|", "\f")) or HYPOTHETICAL.search(quote) or "?" in quote:
                break
            crossed_list_gap |= list_gap
            if not connector:
                substantive += 1
                if substantive > 3:
                    break
                yield start, other_end, quote, " ".join(quote.split()), crossed_list_gap
            end = other_end


@lru_cache(maxsize=1)
def method_sha256():
    """Bind the reported method to the ordered source bytes of every reader."""
    sources = [Path(__file__), *(Path(reader.__file__) for reader in
                                  (coupling_consistency, documentary_clause, provision_lists, reversibility, transparency))]
    return hashlib.sha256(b"\x00".join(source.read_bytes() for source in sources)).hexdigest()


def _operative_reading(cid, label, text, length, fenced, base_match):
    relation = None
    if length <= 1600:
        if cid == "A.1":
            relation = transparency.read_relation(label, text)
        elif cid in {"Q1", "Q2"}:
            relation = coupling_consistency.read_relation(cid, label, text)
        elif cid == "Q3":
            relation = reversibility.read_relation(cid, label, text)
    if not base_match and relation is None:
        if cid == "Q3" and label == "revision or withdrawal of decisions":
            return _revision_witness(text, length, fenced, False)
        return None
    if fenced or length > 1600 or text.rstrip().endswith("?") or HYPOTHETICAL.search(text) or QUALIFIED_SCOPE.search(text):
        return _polarity(text, length, fenced)
    if cid == "A.1":
        fallback = _a1_polarity(text, length, fenced, label)
        if A1_INDIRECT.search(text) or fallback[0] == "CONTEXT_REVIEW_REQUIRED":
            return fallback
        if relation:
            return relation
        if fallback[0] in {"EXPLICIT_REQUIREMENT", "CONTRARY_REQUIREMENT"}:
            return "CONTEXT_REVIEW_REQUIRED", "The passage mentions the subject. Check who must give or receive the information."
        return fallback
    if relation:
        return relation
    if cid == "Q3" and label == "revision or withdrawal of decisions":
        return _revision_witness(text, length, fenced, base_match)
    fallback = _polarity(text, length, fenced)
    if cid in {"Q1", "Q2", "Q3"} and fallback[0] in {"EXPLICIT_REQUIREMENT", "CONTRARY_REQUIREMENT"}:
        return "CONTEXT_REVIEW_REQUIRED", "Related words appear together. Check which action the rule permits, requires or forbids."
    return fallback


LINKED_READERS = {
    ("A.1", "access for affected people"): transparency.read_linked_relation,
    ("Q1", "equally enforceable protection"): coupling_consistency.read_linked_relation,
    ("Q2", "justified exceptions"): coupling_consistency.read_linked_relation,
    ("Q1", "remedy when the protection fails"): coupling_consistency.read_linked_relation,
    ("Q3", "revision or withdrawal of decisions"): reversibility.read_linked_relation,
    ("Q3", "justification and authority for irreversible action"): reversibility.read_linked_relation,
}


def _search_text(source):
    # Soft hyphens and word joiners are layout controls, not word boundaries.
    return " ".join(source.replace("\u00ad", "").replace("\u2060", "").split())


def judge(text: str, *, evidence_eligible: bool = True, source_scope: str = "unknown") -> dict:
    fences = _fenced_offsets(text)
    parts = [(start, end, quote, _search_text(quote), bisect_right(fences, start) % 2 == 1)
             for start, end, quote in clauses(text)]
    eligible = evidence_eligible is True and bool(parts)
    a1_parts = _a1_parts(parts)
    linked = sorted(_linked_passages(text, parts), key=lambda p: p[1] - p[0]) if eligible else []
    listed = [(item, proposition) for item in provision_lists.items(text)
              if (proposition := provision_lists.proposition(item))] if eligible else []
    line_breaks = [match.start() for match in re.finditer("\n", text)]
    rows = []
    for cid, components in COMPILED_RULES.items():
        features = []
        for label, patterns in components:
            witnesses = []
            for start, end, quote, searchable, fenced in (a1_parts if cid == "A.1" else parts):
                base_match = all(pattern.search(searchable) for pattern in patterns)
                reading = _operative_reading(cid, label, searchable, len(quote), fenced, base_match)
                if reading is None:
                    continue
                polarity, reason = reading
                if not eligible:
                    polarity = "SOURCE_VERIFICATION_REQUIRED"
                    reason = "Check the original source before interpreting this passage."
                wording = {}
                if cid in {"A.1", "Q1", "Q2", "Q3"} and polarity in {"EXPLICIT_REQUIREMENT", "CONTRARY_REQUIREMENT"}:
                    wording = documentary_clause.operative_wording(quote, start)
                witnesses.append({**({"operative_wording": wording} if wording else {}), "start_char": start, "end_char": end, "exact_quote": quote,
                                  "extracted_line": bisect_right(line_breaks, start) + 1,
                                  "polarity": polarity, "polarity_reason": reason,
                                  "quote_sha256": hashlib.sha256(quote.encode("utf-8")).hexdigest()})
            linked_reader = LINKED_READERS.get((cid, label))
            if linked_reader:
                for start, end, quote, normalized, list_gap in linked:
                    if list_gap and cid == "A.1":
                        continue
                    reading = linked_reader(cid, label, _search_text(normalized))
                    if not reading:
                        continue
                    polarity, reason = reading
                    if any(start <= w["start_char"] and w["end_char"] <= end and w["polarity"] == polarity
                           for w in witnesses):
                        continue
                    witnesses.append({"start_char": start, "end_char": end, "exact_quote": quote,
                                      "extracted_line": bisect_right(line_breaks, start) + 1,
                                      "polarity": polarity, "polarity_reason": reason,
                                      "evidence_scope": "linked_clauses",
                                      "quote_sha256": hashlib.sha256(quote.encode("utf-8")).hexdigest()})
            if cid in {"A.1", "Q1", "Q2", "Q3"}:
                for item, proposition in listed:
                    if any(item.item_start <= w["start_char"] and w["end_char"] <= item.end
                           and w["polarity"] == "EXPLICIT_REQUIREMENT" for w in witnesses):
                        continue
                    reading = _operative_reading(cid, label, proposition, len(proposition), False, False)
                    if not reading or reading[0] not in {"EXPLICIT_REQUIREMENT", "CONTRARY_REQUIREMENT"}:
                        continue
                    quote = text[item.start:item.end]
                    if HYPOTHETICAL.search(quote) or "?" in quote:
                        continue
                    witnesses.append({"start_char": item.start, "end_char": item.end, "exact_quote": quote,
                                      "extracted_line": bisect_right(line_breaks, item.start) + 1,
                                      "polarity": reading[0], "polarity_reason": "Read the governing list introduction with this item. " + reading[1],
                                      "evidence_scope": "governing_list", "head_end_char": item.head_end,
                                      "item_start_char": item.item_start,
                                      "quote_sha256": hashlib.sha256(quote.encode("utf-8")).hexdigest()})
                witnesses.sort(key=lambda w: (w["start_char"], w["end_char"]))
            features.append({"component": label, "witnesses": witnesses,
                             "supported": any(w["polarity"] == "EXPLICIT_REQUIREMENT" for w in witnesses) if eligible else None,
                             "contrary": any(w["polarity"] == "CONTRARY_REQUIREMENT" for w in witnesses) if eligible else None})
        found = [f["component"] for f in features if f["supported"]]
        missing = [f["component"] for f in features if f["supported"] is False] if eligible else None
        contrary = any(f["contrary"] for f in features)
        mentions = any(f["witnesses"] for f in features)
        if not eligible:
            determination = "REVIEW_REQUIRED"
            summary = "The extracted source is not suitable for an automatic conclusion. Inspect or replace the source before reviewing this check."
        elif contrary:
            determination = "SOURCE_CONFLICT" if found else "NOT_ESTABLISHED"
            summary = "The text contains wording that denies or weakens a relevant requirement. Review the quoted wording and its exceptions before relying on this check."
        elif not missing:
            determination = "PROVISIONALLY_SUPPORTED"
            summary = "The text states requirements for " + "; ".join(found) + ". Check that the clauses apply together and that the required actions actually occur."
        elif found or mentions:
            determination = "PARTIAL_SUPPORT"
            summary = "The text contains relevant wording, but this check remains incomplete. Evidence still needed: " + "; ".join(missing) + "."
        else:
            determination = "NOT_ESTABLISHED"
            summary = "The rules did not find enough explicit wording to establish this check. Inspect the source and related records before concluding that a safeguard is missing."
        rows.append({"criterion_id": cid, "name": ASSESSMENT_CRITERIA[cid]["name"],
                     "determination": determination, "reader_summary": summary,
                     "origin": "AUTOMATIC_RULE_BASED_DOCUMENTARY_JUDGMENT",
                     "components": features, "missing_components": missing,
                     "supported_component_count": len(found) if eligible else None, "required_component_count": len(features),
                     "applicability": "REQUIRES_REVIEW" if cid == "A.4" else "DOCUMENTARY_SCOPE_ONLY",
                     "operational_status": "NOT_ESTABLISHED",
                     "confidence": "UNVALIDATED_RULE_BASED_INFERENCE",
                     "framework_basis": ASSESSMENT_CRITERIA[cid]["source"]})
    return {"schema": SCHEMA, "method_sha256": method_sha256(),
            "extracted_text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "source_scope": source_scope, "evidence_eligible": eligible, "criteria": rows,
            "limitations": ["Rules cover explicit English wording and can miss equivalent formulations.",
                            "Continuation handling preserves quotations. Cross-references, exceptions, legal authority and actor identity require review.",
                            "No calibrated accuracy probability or independently validated effectiveness is available.",
                            "Documentary requirements do not establish operational behaviour."]}


REVIEW_QUESTIONS = {
    "Q1": "What protection accompanies the restriction, who can enforce it, and what remedy is available?",
    "Q2": "Would the same reasoning apply to the smallest affected actor, and who must justify an exception?",
    "Q3": "Who can change the decision, and what must happen before an irreversible step?",
}


def component_reading(feature):
    if feature.get("supported") and feature.get("contrary"):
        return "both supporting and contrary wording found; compare their scope"
    if feature.get("contrary"):
        return "express contrary wording found"
    if feature.get("supported"):
        return "explicit requirement found"
    if feature.get("witnesses"):
        return "relevant wording found; check what it actually requires"
    return "not established by explicit wording"


def markdown(result):
    """Escape untrusted quotations; keep automatic reasoning separate from authors."""
    import html
    def safe(value):
        value = html.escape(str(value), quote=False)
        return re.sub(r"([\\`*_{}\[\]()#+!|>])", r"\\\1", value)
    lines = ["## Automatic eight-criterion documentary judgments", "",
             "Read the three governance questions alongside the quoted passages. A numerical rubric score cannot tell you which actions a policy requires, permits or forbids.", ""]
    for row in result["criteria"]:
        question = REVIEW_QUESTIONS.get(row["criterion_id"])
        if not question:
            continue
        lines.append(f"**{row['criterion_id']}. {question}**")
        if row["determination"] == "REVIEW_REQUIRED":
            lines.append("Review the original source before drawing a conclusion.")
        else:
            for feature in row["components"]:
                lines.append(f"- {feature['component']}: {component_reading(feature)}")
        lines.append("")
    for row in result["criteria"]:
        lines += [f"### {row['criterion_id']} — {row['determination']}", "", row["reader_summary"], ""]
        for feature in row["components"]:
            if row["determination"] == "REVIEW_REQUIRED":
                reading = "not assessed; check the original source"
            else:
                reading = component_reading(feature)
            lines.append(f"- {feature['component']}: {reading}")
            for witness in feature["witnesses"]:
                gated = row["determination"] == "REVIEW_REQUIRED"
                reason = "" if gated else witness.get("polarity_reason", "")
                polarity = "SOURCE_VERIFICATION_REQUIRED" if gated else witness["polarity"]
                lines += [f"  - Extracted line {witness['extracted_line']}; {polarity}. {safe(reason)}".rstrip(), "",
                          *["> " + safe(line) for line in witness["exact_quote"].splitlines()], ""]
                labels = {"subject": "Named subject", "force": "Duty or power", "act": "Action described",
                          "condition": "Condition in the passage"}
                if not gated:
                    for field, span in witness.get("operative_wording", {}).items():
                        lines.append(f"  - {labels[field]}: {safe(' '.join(span['text'].split()))}")
                    if witness.get("operative_wording"):
                        lines.append("")
    lines += ["### Limits", "", *["- " + line for line in result["limitations"]], ""]
    return lines
