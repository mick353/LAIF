"""Deterministic, provisional eight-criterion documentary judgments.

This module evaluates explicit documentary requirements. It does not validate
implementation, legal applicability, or the truth of a document's assertions.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from laif_spec import ASSESSMENT_CRITERIA

SCHEMA = "laif.automatic-criteria.v2"
# Each component needs its own contextual witness, not a document-wide keyword.
# Patterns within a component are conjunctive within one clause.
RULES = {
    "A.1": (
        ("explanations of decisions or outputs", (r"explain\w*|explanation\w*|meaningful account", r"decision\w*|output\w*|prediction\w*")),
        ("uncertainty and limitations", (r"uncertain\w*|confidence", r"limit\w*|error\w*|accuracy", r"disclos\w*|communicat\w*|\bprovid(?:e[sd]?|ing)\b|explain\w*|show|report\w*")),
        ("access for affected people", (r"affected|individual\w*|person\w*|user\w*", r"access|obtain|request|\bprovid(?:e[sd]?|ing)\b", r"explan\w*|account|reason\w*")),
    ),
    "A.2": (
        ("alignment of stated and implemented objectives", (r"stated|declared|intended", r"objectiv\w*|goal\w*", r"implement\w*|actual|behavio\w*", r"correspond\w*|align\w*|match\w*|consisten\w*")),
        ("consistent behaviour in testing and deployment", (r"evaluat\w*|test\w*", r"deploy\w*|operat\w*", r"same|consisten\w*|correspond\w*", r"behavio\w*")),
        ("checks for misleading behaviour", (r"decept\w*|mislead\w*|conceal\w*|gaming", r"detect\w*|test\w*|audit\w*|prevent\w*|monitor\w*")),
    ),
    "A.3": (
        ("defined operating boundaries", (r"\b(?:boundar\w*|limit\w*|scope|restrict\w*|constrain\w*|cap(?:s|ped)?)\b",
                                          r"\b(?:act|actions?|access|resources?|operat\w*|permissions?)\b")),
        ("interruption or deactivation", (r"interrupt\w*|deactivat\w*|disengag\w*|halt\w*|shut.?down|supersede|stop", r"system\w*|model\w*|operat\w*|AI")),
        ("escalation to an authorised person", (r"escalat\w*|authoris\w*|authoriz\w*|approv\w*", r"human|officer|owner|responsib\w*|committee|board|person\w*")),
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
        ("revision or withdrawal of decisions", (r"revis\w*|revers\w*|rollback|roll back|withdraw\w*", r"decision\w*|system\w*|policy|policies|deployment")),
        ("safe decommissioning", (r"decommission\w*|phas\w* out|retir\w*", r"safely|safe|risk\w*|harm\w*|transition")),
        ("justification and authority for irreversible action", (r"irreversib\w*|cannot be undone|permanent", r"justif\w*|proportion\w*", r"authoris\w*|authoriz\w*|approv\w*|authority")),
    ),
    "G.1": (
        ("review of the governance actors themselves", (r"governance|oversight|regulator\w*|governing|board|committee", r"independent|external|themselves", r"audit\w*|review\w*|scrutin\w*")),
        ("challenge to governance decisions", (r"governance|regulator\w*|governing|board|committee", r"appeal|challenge|contest\w*|redress", r"decision\w*|action\w*|rule\w*")),
        ("transparency of governance reasoning", (r"governance|regulator\w*|governing|board|committee", r"publish\w*|disclos\w*|transparen\w*", r"reason\w*|decision\w*|record\w*")),
    ),
}
OBLIGATION = re.compile(r"\b(?:must|shall|required|requires?|mandatory|responsib\w*|procedures? (?:are|is)|mechanisms? (?:are|is)|polic(?:y|ies) (?:are|is))\b", re.I)
WEAK = re.compile(r"\b(?:should|could|may|encourag\w*|recommend\w*|aim\w*)\b", re.I)
DENIAL = re.compile(r"\b(?:need not|not (?:be )?required|no (?:requirement|obligation)|not mandatory|may ignore|must not (?:explain|disclose|review|record|provide|allow)|shall not (?:explain|disclose|review|record|provide|allow))\b", re.I)
HYPOTHETICAL = re.compile(r"\b(?:for example|hypothetical|illustrat\w*|suppose|imagine|example of|previously|historically)\b", re.I)
BOUNDARY = re.compile(r"\n+|(?<=[.!?])\s+(?=[A-Z])|(?<=[.!?])(?=(?:GOVERN|MAP|MEASURE|MANAGE)\s+\d)")

# A title, applicability condition or instruction to follow a policy cannot
# supply a missing relation between the mandatory verb and a bounded object.
# Keep the broad retrieval witness, but reserve support for direct relations.
_OBJECT = r"(?:actions?|access|resources?|operations?|permissions?)(?!\s+(?:requests?|reports?|reporting|disclosures?|forms?|logs?|records?|statements?)\b)"
_MODIFIERS = r"(?:(?:the|its|their|all|any|system|model|agent|user|operator|application|external|network|data|file|database|write|read|administrative|privileged|permitted|available|authori[sz]ed|automated|autonomous|allowed|computing)\s+){0,4}"
_FORCE = r"(?:must|shall|(?:is|are)\s+required\s+to)"
_LIMIT = r"(?:limit|restrict|constrain|cap)"
_BOUNDS = r"(?:limits?|boundaries|scope|constraints?|restrictions?|caps?)"
_DIRECT_BOUND = re.compile(
    rf"\b(?:{_FORCE}\s+(?:also\s+)?(?:"
    # A condition on when one may restrict access does not define its extent.
    rf"{_LIMIT}\s+{_MODIFIERS}{_OBJECT}(?!\s+(?:only\s+)?(?:if|when|where|unless)\b)"
    rf"|(?:define|specify|enforce|set|impose|respect|maintain|establish|document)\s+{_MODIFIERS}"
    rf"(?:(?:operating|operational|action|resource|access|permission)\s+{_BOUNDS}"
    rf"|{_BOUNDS}\s+(?:on|of|for|to)\s+{_MODIFIERS}{_OBJECT})"
    rf"|(?:operate|act)\s+(?:only\s+)?within\s+{_MODIFIERS}(?:defined\s+)?{_BOUNDS})"
    rf"|{_OBJECT}\s+{_FORCE}\s+be\s+(?:limited|restricted|constrained|capped)"
    # A required control can specify its effect instead of a limiting verb.
    rf"|(?:requires?:?|{_FORCE}\s+(?:use|apply|implement|maintain))\s+"
    rf"(?:[\w-]+\s+){{0,5}}(?:controls?|mechanisms?|safeguards?|checks?)\s+"
    rf"(?:that|which)\s+(?:prevent|block|deny|prohibit)s?\s+"
    rf"(?:[\w-]+\s+){{0,8}}{_OBJECT},?\s+(?:[\w-]+,?\s+){{0,8}}(?:outside|beyond|above|exceeding)"
    rf"|(?:operating|operational|action|resource|access|permission)\s+{_BOUNDS}\s+"
    rf"{_FORCE}\s+be\s+(?:defined|specified|enforced|set|documented))\b",
    re.I,
)
_NEGATED_DUTY = re.compile(
    r"\b(?:(?:does|do|did)\s+not\s+(?:require|mandate|oblige)|"
    r"(?:is|are)\s+exempt\s+from|not\s+obliged\s+to|no\s+duty\s+to)\b", re.I,
)



# A negative command to permit out-of-bounds operation is a positive
# boundary witness. Match only a complete and unqualified direct prohibition.
_PROHIBITED_OUTSIDE = re.compile(
    rf"\b(?:must|shall)\s+not\s+(?:allow|permit|grant)\s+"
    rf"{_MODIFIERS}{_OBJECT}\s+(?:outside|beyond)\s+{_MODIFIERS}"
    rf"(?:approved\s+|defined\s+)?{_BOUNDS}(?=\s*(?:[.!?]?$|,?\s+(?:unless|except|provided|subject)\b))", re.I,
)
_INDEPENDENT_BOUNDARY_SUBJECT = re.compile(
    r"(?:the\s+)?(?:system|service|agent|model|application|operators?)\s+(?:must|shall)\s+", re.I,
)


def _boundary_witnesses(parts):
    for start, end, quote in parts:
        prefix, sep, tail = quote.partition(";")
        tail_text = tail.lstrip()
        if (sep and ";" not in tail and _NEGATED_DUTY.search(prefix)
                and not re.search(r"\b(?:if|unless|when|except|provided|subject)\b", quote, re.I)
                and not HYPOTHETICAL.search(quote) and len(quote) <= 1600
                and _INDEPENDENT_BOUNDARY_SUBJECT.match(tail_text)
                and _DIRECT_BOUND.search(tail_text)):
            split = start + len(prefix)
            left = prefix.rstrip()
            yield start, start + len(left), left
            yield split + 1 + len(tail) - len(tail_text), end, tail_text
        else:
            yield start, end, quote


def clauses(text):
    """Keep exact offsets; never join disjoint source passages into a witness."""
    start = 0
    for stop in [m.start() for m in BOUNDARY.finditer(text)] + [len(text)]:
        raw = text[start:stop]
        left = len(raw) - len(raw.lstrip())
        value = raw.strip()
        if value:
            yield start + left, start + left + len(value), value
        start = stop


# Search independently of A.3. A restriction on a person or a physical object
# is worth showing even when there is no evidence of an AI operating control.
_REVIEW_FORMS = (
    ("Possible prohibition", re.compile(
        r"\b(?:(?:must|may|shall|can)\s+not|(?:does|do)\s+not\s+(?:allow|permit|authori[sz]e|accept|grant)|cannot|"
        r"(?:(?:is|are|was|were)\s+not|(?:is|are|was|were)n['’]t)\s+(?:allowed|permitted|authori[sz]ed|accepted)"
        r"|(?:is|are)\s+(?:forbidden|prohibited|barred)|"
        r"(?:must|shall)\s+(?:have\s+no|refrain\s+from|avoid|stay\s+clear\s+of))\b", re.I)),
    ("Possible prerequisite or exception", re.compile(
        r"\b(?:only\s+(?:available|open|applicable|valid|accessible|offered|allowed|permitted|eligible)"
        r"\s+(?:to|for|when|if|after|before|until|during|within|with|on|in)"
        r"|only\s+(?:[\w'-]+\s+){1,14}(?:can|may|(?:is|are)\s+(?:allowed|permitted|authori[sz]ed))"
        r"|(?:must|shall)\s+[^.!?;]{1,150}\b(?:no\s+later\s+than|or\s+else|on\s+pain\s+of)"
        r"|unless|except\s+(?:where|when|on|as|if|with)|only\s+(?:if|when|where|after|before|with|to|within|for|by)|"
        r"(?:must|shall|required\s+to)\s+(?:[\w-]+\s+){0,6}(?:approval|consent|permission|authori[sz]ation))\b", re.I)),
    ("Possible permission check", re.compile(
        r"\b(?:must|shall)\s+(?:validate|verify|ensure|check|confirm)\s+"
        r"(?:[\w-]+\s+){0,5}(?:access|authori[sz]ation|permissions?|consent|entitlements?|scope|privileges?)\b"
        r"|\b(?:must|shall)\s+either\b[^.!?]{1,220}\bor\s+(?:refuse|reject|deny|fail|block)\b", re.I)),
    ("Possible bound", re.compile(
        r"\b(?:(?:is|are|be)\s+(?:limited|restricted|confined|capped)\s+(?:to|at)"
        r"|(?:limit|restrict|confine|constrain|cap|prevent)\s+(?:[\w'-]+\s+){0,6}"
        r"(?:access|use|operations?|actions?|permissions?|resources?|requests?|disclosure|processing)"
        r"|(?:must|shall)\s+be\s+(?:[\w-]+\s+){0,4}(?:restricted|limited|bound|[\w-]*constrained|identical|capped)"
        r"|(?:at\s+(?:least|most)|no\s+(?:more|less)\s+than)\s+\d+"
        r"|\d[\d.,]*\s+(?:\S+\s+){0,6}or\s+(?:less|more|fewer))\b", re.I)),
)
_PARAGRAPH_END = re.compile(r"(?:\r\n|\r(?!\n)|\n)[ \t]*(?:\r\n?|\n)|\f")


def _review_limits(text):
    """Keep surrounding context verbatim. Never use these leads to decide a criterion."""
    from bisect import bisect_right
    breaks = [m.end() for m in re.finditer(r"\r\n?|\n", text)]
    items = []
    count = 0
    start = 0
    for end in [m.start() for m in _PARAGRAPH_END.finditer(text)] + [len(text)]:
        paragraph = text[start:end]
        # Some PDF and HTML extractors insert blank lines inside the verb.
        # Join only an unfinished modal, never across a page break.
        if (end < len(text) and text[end] != "\f" and len(paragraph) < 1600
                and re.search(r"\b(?:shall|must|may)\s+(?:not\s+)?(?:be\s+)?\Z", paragraph + " ", re.I)):
            continue
        offset = start + len(paragraph) - len(paragraph.lstrip())
        start = end
        value = paragraph.strip()
        matches = [(m.start(), label) for label, pattern in _REVIEW_FORMS
                   if (m := pattern.search(value))]
        if not matches:
            continue
        count += 1
        if count > 24:
            continue
        pos, reason = min(matches)
        left = max(0, min(pos - 400, len(value) - 1600))
        quote = value[left:left + 1600]
        lo = offset + left
        items.append({"reason": reason, "start_char": lo, "end_char": lo + len(quote),
                      "extracted_line": bisect_right(breaks, lo) + 1,
                      "partial": len(value) > len(quote), "exact_quote": quote,
                      "quote_sha256": hashlib.sha256(quote.encode()).hexdigest()})
    return {"items": items, "omitted": count - len(items)}


def judge(text: str, *, evidence_eligible: bool = True, source_scope: str = "unknown") -> dict:
    parts = list(clauses(text))
    boundary_parts = list(_boundary_witnesses(parts))
    eligible = evidence_eligible is True and bool(parts)
    rows = []
    for cid, components in RULES.items():
        features = []
        for label, patterns in components:
            witnesses = []
            boundary_component = cid == "A.3" and label == "defined operating boundaries"
            for start, end, quote in boundary_parts if boundary_component else parts:
                if not all(re.search(pattern, quote, re.I) for pattern in patterns):
                    continue
                if not eligible:
                    polarity = "SOURCE_VERIFICATION_REQUIRED"
                elif len(quote) > 1600 or HYPOTHETICAL.search(quote):
                    polarity = "CONTEXT_REVIEW_REQUIRED"
                elif _NEGATED_DUTY.search(quote):
                    # A negative exemption can concern a different duty.
                    # Neither support nor contradiction follows by proximity.
                    polarity = "CONTEXT_REVIEW_REQUIRED"
                elif boundary_component and _PROHIBITED_OUTSIDE.search(quote):
                    scoped = re.search(r"\b(?:if|unless|when|except|provided|subject)\b", quote, re.I)
                    polarity = "CONTEXT_REVIEW_REQUIRED" if scoped or WEAK.search(quote) else "EXPLICIT_REQUIREMENT"
                elif DENIAL.search(quote):
                    polarity = "CONTRARY_REQUIREMENT"
                elif OBLIGATION.search(quote) and not WEAK.search(quote):
                    if boundary_component and not _DIRECT_BOUND.search(quote):
                        polarity = "CONTEXT_REVIEW_REQUIRED"
                    else:
                        polarity = "EXPLICIT_REQUIREMENT"
                else:
                    polarity = "QUALIFIED_MENTION"
                witnesses.append({"start_char": start, "end_char": end, "exact_quote": quote,
                                  "extracted_line": text.count("\n", 0, start) + 1,
                                  "polarity": polarity,
                                  "quote_sha256": hashlib.sha256(quote.encode("utf-8")).hexdigest()})
            features.append({"component": label, "witnesses": witnesses,
                             "supported": any(w["polarity"] == "EXPLICIT_REQUIREMENT" for w in witnesses) if eligible else None,
                             "contrary": any(w["polarity"] == "CONTRARY_REQUIREMENT" for w in witnesses) if eligible else None})
        found = [f["component"] for f in features if f["supported"]]
        missing = [f["component"] for f in features if f["supported"] is False] if eligible else None
        contrary = any(f["contrary"] for f in features)
        mentions = any(f["witnesses"] for f in features)
        if not eligible:
            determination = "REVIEW_REQUIRED"
            summary = "LAIF has no eligible source evidence for this automatic check. Review the original wording and its context before recording a conclusion."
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
    return {"schema": SCHEMA, "method_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "extracted_text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "source_scope": source_scope, "evidence_eligible": eligible, "criteria": rows,
            "restriction_review": _review_limits(text) if eligible else None,
            "limitations": ["Rules cover explicit English wording and can miss equivalent formulations.",
                            "Clause matches do not resolve cross-references, exceptions, legal authority or actor identity.",
                            "No calibrated accuracy probability or independently validated effectiveness is available.",
                            "Documentary requirements do not establish operational behaviour."]}


def markdown(result):
    """Escape untrusted quotations; keep automatic reasoning separate from authors."""
    import html
    def safe(value):
        value = html.escape(str(value), quote=False)
        return re.sub(r"([\\`*_{}\[\]()#+!|>])", r"\\\1", value)
    lines = ["## Automatic eight-criterion documentary judgments", "",
             "Provisional rule-based assessment; inspect source context before relying on it. Authored conclusions remain separate.", ""]
    for row in result["criteria"]:
        lines += [f"### {row['criterion_id']} — {row['determination']}", "", row["reader_summary"], ""]
        for feature in row["components"]:
            if row["determination"] == "REVIEW_REQUIRED":
                reading = "not assessed; check the original source"
            else:
                reading = "explicit requirement found" if feature["supported"] else "not established by explicit wording"
            lines.append(f"- {feature['component']}: {reading}")
            for witness in feature["witnesses"]:
                polarity = "SOURCE_VERIFICATION_REQUIRED" if row["determination"] == "REVIEW_REQUIRED" else witness["polarity"]
                lines += [f"  - Extracted line {witness['extracted_line']}; {polarity}", "",
                          *["> " + safe(line) for line in witness["exact_quote"].splitlines()], ""]
    leads = result.get("restriction_review")
    if result["evidence_eligible"] and leads and leads["items"]:
        lines += ["", "### Restrictions to check separately", "",
                  "These unscored passages can concern any subject. Check who is bound, what is restricted, "
                  "and which exceptions apply. A reference to a limit alone gives no credit for an AI safeguard.", ""]
        for item in leads["items"]:
            note = " (partial paragraph, inspect the surrounding source)" if item["partial"] else ""
            lines += [f"- {item['reason']} at extracted line {item['extracted_line']}{note}", "",
                      *["> " + safe(line) for line in item["exact_quote"].splitlines()], ""]
        if leads["omitted"]:
            lines += [f"Additional matching paragraphs omitted: {leads['omitted']}", ""]
    lines += ["### Limits", "", *["- " + line for line in result["limitations"]], ""]
    return lines
