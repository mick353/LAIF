"""Advisory questions shown beside verified local-reader quotations."""
from __future__ import annotations

import re


GROUNDS = re.compile(r"\b(reason(?:s|ing)?|grounds?|why|explanation|explain\w*|basis|rationale|because|justif\w*)\b", re.I)
NOTICE = re.compile(r"\b(inform\w*|notif\w*|notice|tell|sent|send|advise\w*|communicat\w*)\b", re.I)
REQUEST = re.compile(
    r"\b(?:ask(?:s|ed|ing)?|request(?:s|ed|ing)?|recommend(?:s|ed|ing|ations?)?|suggest(?:s|ed|ing)?|"
    r"petition(?:s|ed|ing)?|(?:fil(?:e|es|ed|ing)|lodg(?:e|es|ed|ing)|submit(?:s|ted|ting)?|"
    r"mak(?:e|es|ing)|bring(?:s|ing)?)\s+(?:a|an|the|its|their)\s+(?:motion|application|petition|appeal)|"
    r"appl(?:y|ies|ied|ying)\s+(?:to|for)|seek(?:s|ing)?\s+(?:an?\s+)?(?:order|review|reversal|reconsideration)|"
    r"refer(?:s|red|ring)?\s+[^.;\n]{1,55}?\s+for\s+(?:review|reconsideration))\b", re.I)
REVISION = (r"(?:revers(?:e|es|ed|ing|al)|set(?:s|ting)? aside|withdraw(?:s|n|ing|als?)?|"
            r"overturn(?:s|ed|ing)?|chang(?:e|es|ed|ing)|replac(?:e|es|ed|ing)|"
            r"revok(?:e|es|ed|ing)|vacat(?:e|es|ed|ing)|rescind(?:s|ed|ing)?|revis(?:e|es|ed|ing|ion)|"
            r"reconsider(?:s|ed|ing|ation)?|substitut(?:e|es|ed|ing)|annul(?:s|led|ling|ment)?|"
            r"nullif(?:y|ies|ied|ying|ication)|invalidat(?:e|es|ed|ing|ion))")
DIRECT_POWER = re.compile(
    rf"\b(?:can|may|shall|will|must|authori[sz]ed to|empowered to|(?:power|authority) to)\s+{REVISION}\b", re.I)
LIST_ITEM = re.compile(r"^\s*(?:[-+*•]|\d+[.)]|\([A-Za-z0-9]+\)|[A-Za-z][.)])\s")
# “On request” and “at a party's request” can introduce a direct grant.
REQUEST_CONDITION = re.compile(r"^(?:\s*(?:on|upon|at|following|after)\b[^,;.!?\n]*,)", re.I)
REQUEST_COMPLEMENT = re.compile(rf"\b(?:to|for|that|of)\b[^;.!?\n]{{0,100}}\b{REVISION}\b", re.I)
REQUEST_OUTCOME = re.compile(r"\b(?:review|reversal|reconsideration|decision|ruling|order|determination|outcome)\b", re.I)
SEPARATE_ACTION = re.compile(r"[,:\n]|\b(?:and|but|whereas|while|who|which)\b", re.I)
CLAUSE_BREAK = re.compile(r"[;.!?]\s+|\n\s*\n")

# Keep this to wording about specific material being withheld. Generic
# references to confidentiality or exceptions are too weak on their own.
RESTRICTS = re.compile(
    r"\b(?:withhold\w*|redact\w*|omit\w*|mask\w*|anonymi[sz]\w*|"
    r"(?:(?:must|may|shall|will|should)\s+not|(?:barred|forbidden|prohibited)\s+(?:to|from))"
    r"\s+(?:disclos(?:e|ing)|publish(?:ing)?|reveal(?:ing)?|releas(?:e|ing)|includ(?:e|ing)|identif(?:y|ying))|"
    r"(?:keep|remain|be)\s+[^.!?;\n]{0,100}?\b(?:confidential|anonymous|undisclosed))\b", re.I)
COLLATERAL = re.compile(
    r"\b(?:names?|identit(?:y|ies)|address(?:es)?|contact details?|personal (?:data|details|information)|"
    r"identif(?:ier|iers|ying details?)|trade secrets?|(?:bank|account|telephone|phone) numbers?|"
    r"bid (?:prices?|amounts?)|proprietary (?:\w+\s+){0,2}(?:software|code|algorithms?)|source code)\b", re.I)

REASONS_AS_CONTAINER = re.compile(r"\b(?:even\s+)?(?:in|from|within)\s+(?:the\s+)?(?:written\s+)?(?:reasons|explanation)\b", re.I)

NOTICE_CUE = "Check whether the person receives the reasons for the decision. This quote may only promise notification."
POWER_CUE = ("Check who can change the completed decision. "
             "Filing, seeking or recommending a change may leave the power with another person or body.")
EXCEPTION_CUE = ("Check what the exception limits. Withholding particular details may still leave a duty "
                 "to explain the decision.")


def list_context(line, source_lines):
    if not 0 <= line < len(source_lines) or not LIST_ITEM.match(source_lines[line]):
        return ""
    for index in range(line - 1, -1, -1):
        candidate = source_lines[index].strip()
        if candidate and not LIST_ITEM.match(candidate):
            if candidate.endswith((":", "—", "–")):
                return candidate + " " + source_lines[line]
            break
    return ""


def only_requests_revision(where):
    request_found = False
    for clause in CLAUSE_BREAK.split(where):
        clause = REQUEST_CONDITION.sub("", clause)
        request = REQUEST.search(clause)
        direct = DIRECT_POWER.search(clause)
        # A completed second clause can grant the power even if the first
        # clause lets someone else ask for its exercise.
        if direct and (not request or direct.start() < request.start()
                       or SEPARATE_ACTION.search(clause[request.end():direct.start()])):
            return False
        if request and (REQUEST_COMPLEMENT.search(clause[request.end():])
                        or (not direct and REQUEST_OUTCOME.search(clause[request.start():]))):
            request_found = True
    return request_found


def restricts_separate_content(quote):
    clauses = re.split(r"[;.!?]\s+|\n\s*\n|,\s*(?:but|although|because|whereas|while)\b|\s+but\s+", quote, flags=re.I)
    restricted = []
    for clause in clauses:
        if RESTRICTS.search(clause):
            # "Withhold names from the reasons" identifies the receiving
            # document, whereas "withhold reasons" identifies the object.
            container = REASONS_AS_CONTAINER.search(clause)
            if container and COLLATERAL.search(clause[:container.start()]):
                clause = clause[:container.start()]
            restricted.append(clause)
    return any(COLLATERAL.search(clause) for clause in restricted) and not any(
        GROUNDS.search(clause) for clause in restricted
    )


def review_cues(component, witness, source_lines):
    quote = witness["exact_quote"]
    direction = witness["direction"]
    if component in {"A.1.0", "A.1.2"}:
        if direction == "EXPLICIT" and NOTICE.search(quote) and not GROUNDS.search(quote):
            return [NOTICE_CUE]
        if direction == "CONTRARY" and restricts_separate_content(quote):
            return [EXCEPTION_CUE]
    elif component == "Q3.0" and direction == "EXPLICIT":
        context = list_context(witness["extracted_line"] - 1, source_lines)
        if only_requests_revision(quote) or (context and not DIRECT_POWER.search(quote) and only_requests_revision(context)):
            return [POWER_CUE]
    return []
