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
