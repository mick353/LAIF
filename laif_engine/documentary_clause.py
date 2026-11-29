"""Identify a narrow class of complete, quotable English authority statements.

This is only an additional candidate for source quotation. Passage quality,
scope, and the meaning of any safeguard are assessed separately.
"""
import re

ROLE = (r"(?:boards?|committees?|panels?|courts?|tribunals?|judges?|officers?|"
        r"authorit(?:y|ies)|agenc(?:y|ies)|regulators?|applicants?|claimants?|"
        r"individuals?|affected persons?|providers?|operators?)")
POWER = (r"(?:may(?: not| never)?|cannot|can never|must(?: not)?|shall(?: not)?|"
         r"(?:has|have|retains?|lacks?) (?:no |the |full )?(?:right|power|authority) to|"
         r"(?:is|are) (?:not )?(?:entitled|empowered|authori[sz]ed) to)")
ACTION = (r"(?:reopen|reconsider|withdraw|reverse|rescind|vary|change|modify|"
          r"amend|set aside|overturn|revoke|obtain|receive|appeal|challenge|request)")
OBJECT = r"(?:decisions?|orders?|rulings?|determinations?|reasons?|explanations?|denials?|judgments?|judgements?|polic(?:y|ies))"
AUTHORITY_CLAUSE = re.compile(
    rf"^(?:(?:on|upon) (?:appeal|review|request),\s*)?(?:(?:the|an?|any|each|every|no)\s+)?"
    rf"(?:(?:review|appeal|responsible|governing|disciplinary|affected)\s+)?{ROLE}\s+{POWER}\s+"
    rf"{ACTION}\s+(?:or\s+{ACTION}\s+)?(?:(?:the|an?|any|its|their|prior|earlier|original|"
    rf"initial|previous|adverse|final|existing|written|written statement of)\s+){{0,4}}{OBJECT}\b", re.I)


# The quotation bank also needs to admit a complete ordinary duty, permission
# or prohibition even when its vocabulary does not match an LAIF criterion.
# Require a named participant, modal, transitive action and substantive object.
SERVICE_CLAUSE = re.compile(
    r"^(?:(?:the|an?|each|every|no|any|our|all)\s+)?(?:(?:affected|responsible|"
    r"competent|public|appeals?|review|contracting|governing)\s+){0,2}"
    rf"(?:{ROLE}|offices?|services?|secretar(?:y|ies)|directors?|auditors?|assessors?|"
    r"suppliers?|departments?|undertakings?|persons?|recipients?|members?|staff|we)\s+"
    r"(?:must(?: not)?|shall(?: not)?|may(?: not)?|cannot|need not|(?:is|are) (?:not )?required to|"
    r"(?:is|are) (?:not )?entitled to)\s+(?:also\s+|promptly\s+|only\s+)?"
    r"(?:notify|give|provide|send|explain|specify|identify|state|disclose|publish|record|document|"
    r"obtain|receive|assess|consider|apply|enforce|grant|refuse|request|inspect|submit|maintain|"
    r"determine|consult|examine|approve|justify|protect|compensate|ensure)\s+"
    r"(?:(?:an?|the|each|every|any|its|their|written|relevant|affected|full|same|all|those|these)\s+){0,4}"
    r"(?:[\w'-]+\s+){0,2}(?:reasons?|reports?|decisions?|explanations?|grounds|interests?|"
    r"evidence|criteria|rights?|exceptions?|approvals?|risks?|costs?|burdens?|safeguards?|"
    r"information|uncertainty|limitations?|notices?|requests?|reparation|compensation|"
    r"applicants?|individuals?|persons?|parties|applications?)\b", re.I)


def has_operative_statement(text: str) -> bool:
    # No ellipsis, question, heading or list item can independently admit a
    # quotation by this route. Additional extraction checks remain mandatory.
    return bool(text.rstrip().endswith(".") and "..." not in text and "…" not in text
                and (AUTHORITY_CLAUSE.match(text) or SERVICE_CLAUSE.match(text)))

# Optional reading aid. These fields name surface wording only. In particular,
# a grammatical subject can be a notice or affected person, not the duty bearer.
SUBJECT = re.compile(
    r"^(?P<subject>(?:(?:an?|the|each|every|no|any|all)\s+)?(?:[\w'’–-]+\s+){0,4}"
    r"(?:boards?|committees?|panels?|courts?|tribunals?|judges?|officers?|operators?|"
    r"providers?|regulators?|agenc(?:y|ies)|authorit(?:y|ies)|notices?|letters?|applicants?|"
    r"claimants?|assessors?|persons?|people|polic(?:y|ies)|protect(?:ion|ions)|exceptions?|"
    r"actions?|departments?|staff|clerks?|offices?|services?|suppliers?|directors?|reviewers?))\s+"
    r"(?P<force>(?:must|shall|may)(?:\s+(?:not(?!\s+only)|never))?|cannot|can\s+never|need\s+not|"
    r"(?:has|have|retains?|lacks?)\s+(?:no\s+|the\s+|full\s+)?(?:power|authority|right)\s+to|"
    r"(?:is|are)\s+(?:not\s+)?(?:obliged|required|empowered|entitled|authori[sz]ed)\s+to|"
    r"(?:has|have)\s+to)\s+(?P<act>\S(?:[\s\S]*?\S)?)\s*[.!;]?$", re.I)
CONDITION = re.compile(r",?\s+(?=(?:unless|except|only if|provided that|subject to|when|if|before|after)\s)", re.I)


def operative_wording(quote, start):
    match = SUBJECT.fullmatch(quote)
    if not match or re.search(r"\b(?:if|when|unless|that|whether|while|and|but|says?)\b",
                              match["subject"], re.I):
        return {}
    # Conjoined predicates with independent modal scope need a full-clause reading.
    if re.search(r"\b(?:must|shall|may|need not|cannot)\b", match["act"], re.I):
        return {}
    bounds = {key: match.span(key) for key in ("subject", "force", "act")}
    qualifier = CONDITION.search(match["act"])
    if qualifier:
        left, right = bounds["act"]
        if qualifier.start() == 0:
            return {}
        bounds["act"] = left, left + qualifier.start()
        bounds["condition"] = left + qualifier.end(), right
    return {key: {"text": quote[a:b], "start_char": start + a, "end_char": start + b}
            for key, (a, b) in bounds.items()}

FINITE_STATEMENT = re.compile(
    r"\b(?:shall|must|may|cannot|should|will|can|would|could|need not|is|are|has|have|"
    r"prohibits?|requires?|permits?|owes?|means|applies|retains?|forbids?|includes?|"
    r"determines?|certif(?:y|ies)|grants?|authori[sz]es?|considers?|provides?)\b", re.I)
END_FRAGMENT = re.compile(
    r"\b(?:a|an|the|that|for|to|of|in|because|whether|such|and|or|if|be|is|are|must|may|"
    r"shall|when|before|after|under|until|with|without|following|including|unless|except)\W*$", re.I)
LAYOUT_NOISE = re.compile(
    r"(?:\b[A-Za-z]\s+){4,}\b[A-Za-z]\b|[|<>\uFFFD\u0000-\u0008]|\.{3,}|…|\w {3,}\w")
SHORT_WORD_RUN = re.compile(r"\b[A-Za-z]{1,3}(?:\s+[A-Za-z]{1,3}){4,}\b")
COMMON_SHORT = frozenset("a an the be we he she it in or of and by is to at on if as so us act way may was are can has had all "
                         "for not but who him her its how do did get our any no nor one two new use law art his me too you".split())


def complete_native_sentence(text: str, numbered_item: bool = False) -> bool:
    """Evidence of readable native wording, independent of whether LAIF agrees with it."""
    words = text.split()
    if numbered_item and not text.endswith((".", "!")):
        # Native list publishers sometimes omit final punctuation. Require a
        # complete subject and mandatory action; never append to the quotation.
        if len(words) < 12 or not re.search(r"\b(?:must|shall)\s+(?:\w+ly\s+)?(?:give|provide|explain|"
                                            r"communicate|consider|compare|publish|notify|record|assess)\s+\w+", text, re.I):
            return False
        text += "."
    if (not 6 <= len(words) <= 200 or len(text) > 1600 or "\n\n" in text
            or not text.endswith((".", "!")) or END_FRAGMENT.search(text) or LAYOUT_NOISE.search(text)):
        return False
    if any(any(w.casefold() not in COMMON_SHORT for w in run.group().split()) for run in SHORT_WORD_RUN.finditer(text)):
        return False
    body = re.sub(r"^(?:\([0-9a-z]{1,3}\)|\d+[.)]?)\s+", "", text)
    if not body[:1].isupper() or not body.endswith((".", "!")):
        return False
    if re.match(r"^(?:if|when|because|although|unless|where|before|after)\b", body, re.I):
        parts = re.split(r"\bthen\b|,", body, maxsplit=1, flags=re.I)
        if len(parts) < 2:
            return False
        body = parts[1].strip()
    predicate = FINITE_STATEMENT.search(body)
    return bool(predicate and re.search(r"[A-Za-z]{2,}", body[:predicate.start()])
                and re.search(r"[A-Za-z]{3,}", body[predicate.end():]))
