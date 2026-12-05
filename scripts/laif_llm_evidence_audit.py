"""Blind documentary readings and a separate test of what the cited source entails."""
from __future__ import annotations

from scripts.laif_llm_citation_ids import resolve, units
from scripts.laif_llm_session import SourceCitationError


METHOD = "evidence-audit"
SCOPE_METHOD = "evidence-audit-v2"
BOUNDED_METHOD = "evidence-audit-v3"
SCOPE_METHODS = (SCOPE_METHOD, BOUNDED_METHOD)
METHODS = (METHOD, *SCOPE_METHODS)
READ = """Read the supplied numbered source units for the named component. Identify
the rule or arrangement, who acts, what the actor can or must do, and when.
Select up to three unit IDs for a provision supplying the component and up to
three different unit IDs for a provision expressly withholding it. A scoped
exception may supply the second direction. If neither direction is established,
leave both arrays empty and say which evidence is missing. Use the linked units
needed to make the case, including operative terms and material exceptions.
Describe scope and force precisely in your reason. Documentary design,
implementation claims and evidence of actual performance have different meanings."""
BLIND = """Read the numbered source units and develop your own answer. Start by
spelling out the essential parts of the named component. Check that each is
established for the same actor, object and circumstances. A thematic similarity,
a practice relevant to a different component, or only one side of a comparison
is insufficient. Select up to three IDs for provisions supplying the target and
up to three different IDs for provisions expressly withholding the target.
An express exception to a granted protection can justify both directions.
Leave both arrays empty if the evidence leaves the target open, and explain what
specific link would settle it. Describe material qualifications in your reason."""
VERIFY = """Test the proposed answer against the original source. For each claimed
direction, use its actual cited lines and surrounding text to test every material
part of that direction. Look for a narrower actor or scope, missing comparator,
wrong object, example, exception or nonbinding statement. Check documentary
claims about design or plans separately from claims about what actually operates.
Use SUPPORTED only when the cited source establishes the material claim at the
scope stated. Use INSUFFICIENT for missing support, OVERSTATED when a materially
narrower claim would fit, and NOT_ASSERTED for an empty direction. Explain the
specific missing link or qualification. A plausible conclusion with the wrong
citation still fails this check. Do not issue a replacement finding in this pass."""


COMPARE = """The second reading was prepared without seeing the first. Begin by
comparing the actual provisions and claims, not their category names. For every
direction, do both readings identify the same material actor, action, object
and conditions? Different phrasing or adjacent citations may describe the same
rule. Different powers, affected groups, conditions or provisions are materially
different. Return SAME, DIFFERENT or UNCLEAR as appropriate. Independently
test the first reading's citations as instructed. A shared source unit may
carry both a general rule and an express exception. If both directions cite
the same unit, verify an identifiable statement for each and explain each
statement's scope. A mere absence or a qualification without an express
restriction cannot supply the opposing direction.
Never treat an assertion that a control is used as proof that it works."""


def schema(fields):
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


ID_LIST = {"type": "array", "items": {"type": "integer", "minimum": 1}, "maxItems": 3}
OPINION = schema({"supports": ID_LIST, "excludes": ID_LIST, "reason": {"type": "string"}})
ASSESSMENT = ("SUPPORTED", "INSUFFICIENT", "OVERSTATED", "NOT_ASSERTED")
CHECK = schema({"supports": {"type": "string", "enum": list(ASSESSMENT)},
                "excludes": {"type": "string", "enum": list(ASSESSMENT)},
                "reason": {"type": "string"}})


SCOPE_CHECK = schema({**CHECK["properties"], "shared_scope": {
    "type": "string", "enum": ["SAME", "DIFFERENT", "UNCLEAR"]}})


def bounded_check(reading):
    directions = {citation["direction"] for citation in reading["evidence"]}
    status = {"type": "string", "enum": list(ASSESSMENT[:-1])}
    fields = {side: status for side, direction in (("supports", "EXPLICIT"), ("excludes", "CONTRARY"))
              if direction in directions}
    return schema({**fields, "shared_scope": SCOPE_CHECK["properties"]["shared_scope"],
                   "reason": {"type": "string", "minLength": 1, "maxLength": 420}})


def reason(value, shape):
    if not isinstance(value, dict) or set(value) != set(shape["required"]):
        raise ValueError("Unexpected fields in the model response.")
    explanation = value["reason"]
    limit = shape["properties"]["reason"].get("maxLength", 1800)
    if not isinstance(explanation, str) or not 1 <= len(explanation.strip()) <= limit:
        raise ValueError("The model must provide a bounded explanation.")
    return explanation.strip()


def opinion(value, text, spans, source_units, locate, *, scoped=False):
    explanation = reason(value, OPINION)
    positions = set()
    evidence = []
    for field, direction in (("supports", "EXPLICIT"), ("excludes", "CONTRARY")):
        ids = value[field]
        if not isinstance(ids, list) or len(ids) > 3:
            raise SourceCitationError("A direction must use at most three source units.")
        for source_id in ids:
            unit = resolve(text, spans, source_units, source_id)
            key = (source_id, direction) if scoped else source_id
            if key in positions:
                message = ("Repeated evidence in the same direction." if scoped
                           else "Each cited unit must have a single direction.")
                raise SourceCitationError(message)
            positions.add(key)
            evidence.append({**locate(unit["passage"], unit["quote"], unit["start"], unit["end"], direction),
                             "source_id": source_id})
    label = ("MIXED" if value["excludes"] else "EXPLICIT") if value["supports"] else (
        "CONTRARY" if value["excludes"] else "UNRESOLVED")
    return {"label": label, "reason": explanation, "evidence": evidence}


def audit(value, reading, *, scoped=False, bounded=False):
    shape = bounded_check(reading) if bounded else SCOPE_CHECK if scoped else CHECK
    explanation = reason(value, shape)
    if bounded:
        # An omitted direction was never asserted. The model only hears about
        # decisions it needs to make, and consumers retain the same output shape.
        value = {"supports": "NOT_ASSERTED", "excludes": "NOT_ASSERTED", **value}
    if scoped and value["shared_scope"] not in ("SAME", "DIFFERENT", "UNCLEAR"):
        raise ValueError("Invalid comparison of reading scope.")
    directions = {w["direction"] for w in reading["evidence"]}
    agreed = True
    for field, direction in (("supports", "EXPLICIT"), ("excludes", "CONTRARY")):
        check = value[field]
        expected = direction in directions
        if check not in ASSESSMENT or expected == (check == "NOT_ASSERTED"):
            raise ValueError("The audit must assess exactly the directions asserted by the proposal.")
        if expected and check != "SUPPORTED":
            agreed = False
    return {**value, "reason": explanation, "upheld": agreed}


def adjudicate(session, component, text, spans, scope, request, locate, row):
    numbered = units(text, spans)
    method = session.plan.get("method")
    scoped = method in SCOPE_METHODS
    bounded = method == BOUNDED_METHOD
    extra = (" A single source unit may be specified in both arrays only when it separately grants "
             "the protection and expressly withholds it for a defined case." if scoped else "")

    def ask(key, instruction, shape, validate, *, proposal=None, comparison=None):
        extra_args = {"comparison": comparison} if comparison is not None else {}
        payload = request(session, component, text, spans, instruction, shape, scope=scope,
                          proposal=proposal, source_units=numbered, **extra_args)
        return session.ask(f"{component}-{key}", payload, validate)

    def bind(answer):
        return opinion(answer, text, spans, numbered, locate, scoped=scoped)

    first_instruction = READ.replace("three different unit IDs", "three unit IDs") if scoped else READ
    second_instruction = BLIND.replace("three different IDs", "three IDs") if scoped else BLIND
    first = ask("source-reading", first_instruction + extra, OPINION, bind)
    row["proposal"] = first
    second = ask("blind-reading", second_instruction + extra, OPINION, bind)
    row["blind_reading"] = second
    if first["label"] != second["label"]:
        row["status"] = "READERS_DISAGREE"
        return
    if first["label"] == "UNRESOLVED":
        row["status"] = "UNRESOLVED"
        return
    if scoped:
        shape = bounded_check(first) if bounded else SCOPE_CHECK
        instruction = VERIFY + "\n" + COMPARE
        if bounded:
            instruction += ("\nOnly evaluate the directions listed in the output schema. "
                            "Explain the decisive source language or missing link in one or two short sentences, "
                            "at most 420 characters. Avoid repeating the proposal.")
        checked = ask("evidence-audit", instruction, shape,
                      lambda v: audit(v, first, scoped=True, bounded=bounded), proposal=first, comparison=second)
    else:
        checked = ask("evidence-audit", VERIFY, CHECK, lambda v: audit(v, first), proposal=first)
    row["evidence_audit"] = checked
    if scoped and checked["shared_scope"] != "SAME":
        row["status"] = "READERS_DISAGREE"
    elif checked["upheld"]:
        row.update(status="PROVISIONAL_SOURCE_READING", provisional_label=first["label"])
    else:
        row["status"] = "EVIDENCE_NOT_UPHELD"
