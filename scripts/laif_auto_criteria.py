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
        ("defined operating boundaries", (r"boundar\w*|limit\w*|scope", r"action\w*|access|resource\w*|operat\w*")),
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


# Two components need a relationship between the governing verb and its object.
# A duty to file a request or explain delivery is a different action.
_EXPLANATION, _REVISION = RULES["A.1"][0][0], RULES["Q3"][0][0]
_ROLE = (r"(?:we|I|they|staff|personnel|team|office|officers?|boards?|panels?|agenc(?:y|ies)|"
         r"authorit(?:y|ies)|committees?|courts?|tribunals?|providers?|operators?|reviewers?|"
         r"employers?|directors?|registrars?|regulators?|departments?|applicants?|persons?|people|decision[- ]makers?)")
_MODIFIER = (r"(?:(?:the|an?|each|every|our|independent|appeals?|permit[s]?|review(?:ing)?|service|"
             r"responsible|governance|delivery|duty|case|licensed|authori[sz]ed)|(?-i:[A-Z][\w'-]+))")
_SUBJECT = rf"(?P<subject>(?:{_MODIFIER}\s+){{0,6}}{_ROLE})"
_POSITIVE = (r"must|shall|will|is required to|are required to|may|can|"
             r"(?:is|are) (?:empowered|authori[sz]ed|permitted) to|"
             r"(?:has|have) (?:the )?(?:power|authority) to")
_NEGATIVE = (r"must not|shall not|will not|may not|cannot|can never|need not|"
             r"(?:is|are) not (?:required|empowered|authori[sz]ed|permitted) to|"
             r"(?:has|have) no (?:power|authority|obligation|duty) to|"
             r"(?:does|do) not have (?:the )?(?:power|authority) to")
_FORCE = rf"(?P<force>{_NEGATIVE}|{_POSITIVE})"
_DENIED_FORCE = re.compile(rf"(?:{_NEGATIVE})\Z", re.I)
_DUTY_FORCE = re.compile(r"(?:must|shall|will|is required to|are required to)\Z", re.I)
_TARGET = (r"(?:(?:the|a[n]?|any|each|its|our|their|this|that|those|these|own|earlier|prior|previous|"
           r"original|initial|adverse|final|automated|deployment|permit|licensing|appeal)\s+){0,4}"
           r"(?:decisions?|outputs?|predictions?|rulings?|determinations?|refusals?|orders?)")
# Require an actual object boundary: in "the decision notice", decision modifies notice.
_END_OBJECT = r"(?=\s*(?:$|[.,;:)]|\b(?:in|for|on|to|by|of|if|when|within|unless|and|or|before|after|under)\b))"
_CHANGE = r"(?:set aside|revise|reverse|rescind|revoke|withdraw|overturn|vary|amend|modify|alter|change|roll back)"
_REVISE = (rf"(?:{_CHANGE}(?: or {_CHANGE})?\s+{_TARGET}|"
           rf"(?:allow|provide for|permit)\s+(?:the )?(?:revision|withdrawal|reversal) of\s+{_TARGET})")
_REASONS = (rf"(?:explain\s+(?:why\s+(?:(?:the\s+)?{_ROLE}\s+)?"
            rf"(?:made|reached|issued|took)\s+{_TARGET}|why\s+{_TARGET}\s+"
            rf"(?:was|were|is|are)\s+(?:made|reached|issued)|{_TARGET}(?:\s+outputs?)?)|"
            rf"(?:give|state|provide|send|publish|supply)\s+(?:the\s+|written\s+|its\s+|our\s+)*"
            rf"(?:reasons?|grounds|basis|rationale)\s+(?:for|of)\s+{_TARGET})")
_PREFIX = r"^\s*(?:(?P<condition>(?:if|when|where|even when|upon|after|on|under)\s+[^,;:.?!]{1,160}),\s*)?"
_DIRECT = {label: re.compile(_PREFIX + _SUBJECT + r"\s+" + _FORCE + rf"\s+(?P<act>{predicate})" + _END_OBJECT, re.I)
           for label, predicate in ((_EXPLANATION, _REASONS), (_REVISION, _REVISE))}
_CHANGED = r"(?:reversed|revised|rescinded|revoked|withdrawn|overturned|varied|amended|modified|altered|changed|set aside|rolled back)"
_PASSIVE = re.compile(_PREFIX + rf"(?P<target>{_TARGET})\s+{_FORCE}\s+"
                      rf"(?P<act>be\s+{_CHANGED}(?:\s+or\s+{_CHANGED})?)"
                      rf"(?:\s+by\s+{_SUBJECT})?" + _END_OBJECT, re.I)
# Nominal forms in the existing processor include lines split during extraction.
# Preserve those observations only with a governing provision to give an explanation.
_NOMINAL = re.compile(r"\b(?:must|shall)\s+(?:design systems to\s+)?(?:give|provide)\s+"
                      rf"(?:a\s+)?(?:meaningful\s+)?explanations?\s+of\s+(?:"
                      rf"the factors(?: and weighting)? used in (?:any )?(?:AI-assisted )?)?{_TARGET}{_END_OBJECT}", re.I)
_SCOPE_CHANGE = re.compile(r"\b(?:except(?:ion)?|unless|subject to|provided that|however|but)\b", re.I)
_WAIVER = re.compile(r"^(?:this|that)\s+(?:duty|obligation|requirement)\s+"
                     r"(?:does not apply|is waived|is inapplicable)\s+(?:to|for|where|when|if)\s+\S", re.I)


def _legacy_polarity(quote):
    if len(quote) > 1600 or HYPOTHETICAL.search(quote):
        return "CONTEXT_REVIEW_REQUIRED"
    if DENIAL.search(quote):
        return "CONTRARY_REQUIREMENT"
    if OBLIGATION.search(quote) and not WEAK.search(quote):
        return "EXPLICIT_REQUIREMENT"
    return "QUALIFIED_MENTION"


def _component_reading(label, quote, matched, relation, example):
    if label not in _DIRECT:
        return _legacy_polarity(quote) if matched else None
    if not matched and not relation:
        return None
    if (example or len(quote) > 1600 or HYPOTHETICAL.search(quote) or "?" in quote or _SCOPE_CHANGE.search(quote)
            or re.search(r"\b(?:example|hypothetical)\b", quote, re.I)):
        return "CONTEXT_REVIEW_REQUIRED"
    if relation:
        tail = quote[relation.end():]
        if re.search(r"[,;:]\s*\S|\b(?:and|or)\s+(?:not|must|shall|may|can|will)\b", tail, re.I):
            return "CONTEXT_REVIEW_REQUIRED"
        force = relation["force"]
        if _DENIED_FORCE.fullmatch(force):
            if label == _REVISION and re.search(r"need not|not required|no (?:obligation|duty)", force, re.I):
                return "QUALIFIED_MENTION"
            return "CONTRARY_REQUIREMENT"
        if label == _REVISION or _DUTY_FORCE.fullmatch(force):
            return "EXPLICIT_REQUIREMENT"
    elif label == _EXPLANATION and _NOMINAL.search(quote):
        return _legacy_polarity(quote)
    return "QUALIFIED_MENTION"


def _example_parts(parts):
    """Mark Markdown fences and sentences introduced as examples before reading them."""
    examples = set()
    fence = None
    caption = False
    for start, _, quote in parts:
        marker = re.match(r"(\x60{3,}|~{3,})(.*)", quote)
        if fence or marker or caption:
            examples.add(start)
        if marker and fence is None:
            fence = marker[1]
        elif marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
            fence = None
        caption = bool(re.search(r"\b(?:examples?|illustrations?|hypothetical)\s*:\s*$", quote, re.I))
    return examples


_MARK = r"(?:\([A-Za-z0-9]+\)|\d+[.)]|[-*•])\s+"
_NOTICE_INTRO = re.compile(
    rf"^(?:{_MARK})?(?:each|every|the|a|any)\s+(?:written\s+)?(?:notice|decision letter)"
    r"(?:\s+(?:provided|issued|given|sent)\s+under\s+(?:subsection|paragraph|section)\s+[\w().-]+)?"
    r"\s+(?P<force>must|shall)\s+(?:also\s+)?(?:include|contain|state|set out)"
    r"\s+(?:(?:all|each)\s+of\s+)?the following\s*[:—–]$", re.I)
_MERITS_ITEM = re.compile(
    rf"^{_MARK}(?:(?:in (?:the )?case of|in the event of|for)\s+(?:a |an |the )?"
    r"(?:denial|refusal|rejection),\s*)?"
    r"(?P<act>(?:identify|specify|list|state|identification of|a statement of|a list of)\s+(?:the |which )?"
    r"(?:(?:specific|eligibility)\s+)?(?:elements?|standards?|requirements?|conditions?|criteria)\s+"
    r"(?:(?:which|that)\s+)?(?:(?:were|was|are|is)\s+)?(?:not met|unmet|not satisfied|not fulfilled)\s+"
    r"(?:leading to|resulting in|that led to|that caused)\s+(?:the |this |that )?(?:denial|refusal|rejection))"
    r"\s*[.;]?$", re.I)


def _notice_requirements(text, examples):
    """Find mandatory notice contents in the actual printed list hierarchy."""
    if not re.search(r"\b(?:leading to|resulting in|that led to|that caused)\b", text, re.I):
        return []
    from scripts.laif_reading_structure import structure

    nodes = structure(text, [])
    by_offset = {node["start"]: node for node in nodes}
    readings = []
    for item in nodes:
        if item["kind"] != "item" or item["lead_in"] is None:
            continue
        action = _MERITS_ITEM.fullmatch(item["text"])
        if not action:
            continue
        introduction = by_offset[item["lead_in"]]
        requirement = _NOTICE_INTRO.fullmatch(introduction["text"])
        start, end = introduction["start"], item["end"]
        if not requirement or end - start > 1600 or start in examples or item["start"] in examples:
            continue
        quotation = text[start:end]
        if HYPOTHETICAL.search(quotation) or _SCOPE_CHANGE.search(quotation) or "\f" in quotation:
            continue
        witness = _witness(text, start, end, quotation, "EXPLICIT_REQUIREMENT")
        witness["operative_wording"] = {
            key: {"text": match[key], "start_char": offset + match.start(key), "end_char": offset + match.end(key)}
            for key, match, offset in (("force", requirement, start), ("act", action, item["start"]))}
        witness["reading_basis"] = "REQUIRED_NOTICE_CONTENTS"
        readings.append(witness)
    return readings


def _witness(text, start, end, quote, polarity):
    return {"start_char": start, "end_char": end, "exact_quote": quote,
            "extracted_line": text.count("\n", 0, start) + 1, "polarity": polarity,
            "quote_sha256": hashlib.sha256(quote.encode("utf-8")).hexdigest()}


def judge(text: str, *, evidence_eligible: bool = True, source_scope: str = "unknown") -> dict:
    parts = list(clauses(text))
    eligible = evidence_eligible is True and bool(parts)
    examples = _example_parts(parts)
    rows = []
    for cid, components in RULES.items():
        features = []
        for label, patterns in components:
            witnesses = []
            for index, (start, end, quote) in enumerate(parts):
                if label == _EXPLANATION and re.search(r"\bexplanations?$", quote, re.I) and index + 1 < len(parts):
                    next_start, next_end, following = parts[index + 1]
                    if text[end:next_start].count("\n") == 1 and re.match(r"^of\s+", following, re.I):
                        end, quote = next_end, text[start:next_end]
                matched = all(re.search(pattern, quote, re.I) for pattern in patterns)
                relation = _DIRECT[label].match(quote) if label in _DIRECT else None
                if label == _REVISION and relation is None:
                    relation = _PASSIVE.match(quote)
                polarity = _component_reading(label, quote, matched, relation, start in examples)
                if polarity is None:
                    continue
                if not eligible:
                    polarity = "SOURCE_VERIFICATION_REQUIRED"
                witness = _witness(text, start, end, quote, polarity)
                if eligible and relation and polarity in {"EXPLICIT_REQUIREMENT", "CONTRARY_REQUIREMENT"}:
                    witness["operative_wording"] = {
                        key: {"text": relation[key], "start_char": start + relation.start(key),
                              "end_char": start + relation.end(key)}
                        for key, value in relation.groupdict().items() if value is not None}
                    if relation.re is _PASSIVE:
                        witness["reading_basis"] = "PASSIVE_REVISION"
                witnesses.append(witness)
                if label == _EXPLANATION and relation and polarity == "EXPLICIT_REQUIREMENT" and index + 1 < len(parts):
                    next_start, next_end, following = parts[index + 1]
                    gap = text[end:next_start]
                    # "This duty" can refer back only to one immediately preceding
                    # duty, within a paragraph, with no competing action or modal.
                    if ("\n" not in gap and not gap.strip() and _WAIVER.match(following)
                            and len(following) <= 1600 and not HYPOTHETICAL.search(following)
                            and not re.search(r"[,;]|\b(?:and|or)\b", quote, re.I)):
                        witnesses.append(_witness(text, next_start, next_end, following, "CONTRARY_REQUIREMENT"))
            if label == _EXPLANATION and eligible:
                witnesses.extend(_notice_requirements(text, examples))
                witnesses.sort(key=lambda item: (item["start_char"], item["end_char"]))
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
    sources = (Path(__file__), Path(__file__).with_name("laif_reading_structure.py"))
    method_digest = hashlib.sha256(b"\x00".join(path.read_bytes() for path in sources)).hexdigest()
    return {"schema": SCHEMA, "method_sha256": method_digest,
            "extracted_text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "source_scope": source_scope, "evidence_eligible": eligible, "criteria": rows,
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
                if feature["supported"] and feature["contrary"]:
                    reading = "supporting and contrary wording found; check who and what the exception covers"
                elif feature["contrary"]:
                    reading = "contrary wording found; check its scope"
                elif feature["supported"]:
                    reading = "explicit requirement or power found" if feature["component"] == _REVISION else "explicit requirement found"
                else:
                    reading = "not established by explicit wording"
            lines.append(f"- {feature['component']}: {reading}")
            for witness in feature["witnesses"]:
                polarity = "SOURCE_VERIFICATION_REQUIRED" if row["determination"] == "REVIEW_REQUIRED" else witness["polarity"]
                lines += [f"  - Extracted line {witness['extracted_line']}; {polarity}", "",
                          *["> " + safe(line) for line in witness["exact_quote"].splitlines()], ""]
                if row["determination"] != "REVIEW_REQUIRED":
                    labels = {"subject": "Named actor", "target": "Decision affected", "force": "Duty or power",
                              "act": "Action", "condition": "Condition"}
                    if witness.get("reading_basis") == "PASSIVE_REVISION" and "subject" not in witness["operative_wording"]:
                        lines.append("  - Check the surrounding provision to identify who exercises this power.")
                    if witness.get("reading_basis") == "REQUIRED_NOTICE_CONTENTS":
                        lines.append("  - The notice must identify the unmet conditions that led to the adverse decision. "
                                     "Check the governing provision for its issuer and recipient.")
                    for key, span in witness.get("operative_wording", {}).items():
                        lines.append(f"  - {labels[key]}: {safe(span['text'])}")
    lines += ["### Limits", "", *["- " + line for line in result["limitations"]], ""]
    return lines
