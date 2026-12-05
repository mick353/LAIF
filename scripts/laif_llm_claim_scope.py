"""Read a documentary provision before deciding what it proves about a control."""
from __future__ import annotations

import json

from scripts.laif_llm_citation_ids import resolve, units
from scripts.laif_llm_evidence_audit import schema


METHOD = "claim-scope"
FORCE_METHOD = "claim-source-force"
SOURCE_ONLY_METHOD = "claim-source-only"
METHODS = (METHOD, FORCE_METHOD, SOURCE_ONLY_METHOD)
MAX_CLAIMS = 5
FORCE = ("DUTY", "POWER", "PROHIBITION", "DESCRIPTION", "ADVICE")
DECISIONS = ("ESTABLISHES", "WITHHOLDS", "DIFFERENT_CONTROL", "CONTEXT", "INSUFFICIENT")
EXTRACT = """List the specific propositions most material to assessing the named component.
Use the source's own actors and actions. Include the general rule and any narrower
case that expressly changes it. Include related text only if it could be confused
with the target. A linked list, definition or exception can require more than
one source unit. Record who acts, what the action does, what it operates on, its
force and exactly when it applies. Use short phrases. Cite one to three numbered
source units for each proposition. Do not decide the answer or the direction
at this stage. Return an empty list if no relevant propositions are present."""
CHECK = """Evaluate each candidate separately against the named component and the original
numbered source. Reopen its citations. Verify that who acts, what they do, the
thing acted on, force and scope follow from the cited text. Assign exactly one
relation for each numbered candidate:
ESTABLISHES: the cited text actually supplies the requested control.
WITHHOLDS: the text expressly denies that same action or protection for a stated
scope. A restriction on a different action, object, actor or circumstance alone
cannot establish this relation.
DIFFERENT_CONTROL: it concerns a distinct action, object or purpose.
CONTEXT: it helps explain another rule and does not itself establish or withhold.
INSUFFICIENT: it lacks a material link, is misstated, or depends on missing text.
For each item give one short reason identifying the decisive link or difference.
Check the rest of the supplied source for a rule or exception that could change
the finding and is absent from the candidates. List only numbered source units
that could materially change the answer, including omitted qualifications or
linked clauses that change a candidate's meaning. If all material text is
already accounted for, use an empty list. Advisory text, silence and thematically
similar wording are insufficient for a firm conclusion. Report only what this
source establishes about the named component, within the supplied view."""


RECHECK = """The first extraction is a possibly incorrect index. Judge the original
quoted source rather than scoring accuracy of the index. Set source_force from the
actual source: DUTY for a required act, POWER for a permission or entitlement,
PROHIBITION for an act expressly barred, DESCRIPTION for a reported practice or fact,
and ADVICE for a recommendation. If only the force was wrong, correct it and classify
the same clause on its merits. Incorrect extracted metadata is not itself a different
control. If the proposed actor, action or object is materially wrong, say which
original wording dispels it and assess only a clearly identifiable source proposition.
Do not mistake what happens to individual cases for a rule about governance decisions,
or a check of inputs or processing for a check of the required outcome. More generally,
test that the source addresses the same subject, outcome and scope as the named component.
For overlooked text identify a specific material gap. A unit already cited can contain
another proposition, but re-list it only if the missing proposition could change the result."""


SOURCE_ONLY_CHECK = """The groups are proposed source locations only. No prior
interpretation is supplied. Determine anew what each group establishes about the
named component. Read surrounding original units to recover actor, action,
object, binding force, conditions and exceptions. Use BOTH_DIRECTIONS only if one
group explicitly establishes the component in one scope and withholds that
same component in a different stated scope. Explain both scopes in that case.
For a firm relation, mark the exact source IDs that support each asserted
direction. Leave the unused directions empty. Quote only original source IDs
listed for that group or essential linked statements in the supplied view.
Lack of a duty is different from prohibition. A related object, descriptive
example, incidental name or action on someone else's decision does not establish
the requested mechanism. For overlooked text, list only units needed to
establish or defeat a material proposition that the source groups missed."""


def short(limit):
    return {"type": "string", "minLength": 1, "maxLength": limit}


def items(shape, limit):
    return {"type": "array", "items": shape, "maxItems": limit}


POSITIVE_ID = {"type": "integer", "minimum": 1}
SOURCE_IDS = items(POSITIVE_ID, 3)
PROPOSITION = schema({"actor": short(70), "action": short(95), "object": short(95),
                      "condition": short(120), "force": {"type": "string", "enum": list(FORCE)},
                      "sources": {**SOURCE_IDS, "minItems": 1}})
EXTRACTION = schema({"propositions": items(PROPOSITION, MAX_CLAIMS)})
ASSESSMENT = schema({"index": POSITIVE_ID, "relation": {"type": "string", "enum": list(DECISIONS)},
                     "reason": short(170)})
REVIEW = schema({"assessments": items(ASSESSMENT, MAX_CLAIMS), "overlooked_sources": SOURCE_IDS})
FORCE_ASSESSMENT = schema({**ASSESSMENT["properties"], "source_force": PROPOSITION["properties"]["force"]})
FORCE_REVIEW = schema({**REVIEW["properties"], "assessments": items(FORCE_ASSESSMENT, MAX_CLAIMS)})
SOURCE_ASSESSMENT = schema({**ASSESSMENT["properties"], "relation": {
    "type": "string", "enum": [*DECISIONS, "BOTH_DIRECTIONS"]},
    "support_sources": SOURCE_IDS, "withholding_sources": SOURCE_IDS})
SOURCE_REVIEW = schema({**REVIEW["properties"], "assessments": items(SOURCE_ASSESSMENT, MAX_CLAIMS)})


def fields(value, shape):
    if not isinstance(value, dict) or set(value) != set(shape["required"]):
        raise ValueError("The model did not return the required proposition or assessment fields.")
    for name, spec in shape["properties"].items():
        element = value[name]
        if spec["type"] == "string":
            if "enum" in spec and element not in spec["enum"]:
                raise ValueError("Unknown documentary force or evidence relation.")
            if "maxLength" in spec and (not isinstance(element, str) or not element.strip()
                                       or len(element) > spec["maxLength"]):
                raise ValueError("A documentary field is empty or too long.")
        elif spec["type"] == "array":
            if not isinstance(element, list) or not spec.get("minItems", 0) <= len(element) <= spec["maxItems"]:
                raise ValueError("A documentary list is invalid.")
    return value


def source_ids(values, source_count):
    if any(type(index) is not int or not 1 <= index <= source_count for index in values):
        raise ValueError("An evidence ID does not identify a unit in the supplied source.")
    if len(set(values)) != len(values):
        raise ValueError("Evidence IDs must be unique within each list.")
    return values


def proposals(value, source_count):
    found = fields(value, EXTRACTION)["propositions"]
    for claim in found:
        fields(claim, PROPOSITION)
        source_ids(claim["sources"], source_count)
    return [{"index": i, **claim} for i, claim in enumerate(found, 1)]


def classify(value, claims, source_count, *, correct_force=False, source_only=False):
    shape = SOURCE_REVIEW if source_only else FORCE_REVIEW if correct_force else REVIEW
    value = fields(value, shape)
    assessed = [fields(item, shape["properties"]["assessments"]["items"]) for item in value["assessments"]]
    indexes = source_ids([item["index"] for item in assessed], len(claims))
    if len(indexes) != len(claims):
        raise ValueError("Every extracted proposition needs its own assessment.")
    if source_only:
        for item in assessed:
            relation = item["relation"]
            group = set(claims[item["index"] - 1]["sources"])
            for field, allowed in (("support_sources", ("ESTABLISHES", "BOTH_DIRECTIONS")),
                                   ("withholding_sources", ("WITHHOLDS", "BOTH_DIRECTIONS"))):
                ids = source_ids(item[field], source_count)
                if bool(ids) != (relation in allowed) or (ids and group.isdisjoint(ids)):
                    raise ValueError("Each firm direction requires a cited source unit in the group.")
    return {"assessments": sorted(assessed, key=lambda item: item["index"]),
            "overlooked_sources": source_ids(value["overlooked_sources"], source_count)}


def adjudicate(session, component, text, spans, scope, request, locate, row):
    numbered = units(text, spans)

    extract = request(session, component, text, spans, EXTRACT, EXTRACTION, scope=scope, source_units=numbered)
    candidates = session.ask(f"{component}-propositions", extract, lambda v: proposals(v, len(numbered)))
    row["propositions"] = candidates

    method = session.plan.get("method")
    correct_force = method == FORCE_METHOD
    source_only = method == SOURCE_ONLY_METHOD
    qualifier = SOURCE_ONLY_CHECK if source_only else RECHECK if correct_force else ""
    instruction = CHECK + ("\n" + qualifier if qualifier else "")
    shape = SOURCE_REVIEW if source_only else FORCE_REVIEW if correct_force else REVIEW
    check = request(session, component, text, spans, instruction, shape, scope=scope, source_units=numbered)
    data = json.loads(check["prompt"])
    if source_only:
        data["source_groups"] = [{key: claim[key] for key in ("index", "sources")} for claim in candidates]
    else:
        data["candidate_propositions"] = candidates
    check["prompt"] = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    assessment = session.ask(f"{component}-relations", check,
                             lambda v: classify(v, candidates, len(numbered),
                                                correct_force=correct_force, source_only=source_only))

    def witness(index, direction):
        item = resolve(text, spans, numbered, index)
        return {**locate(item["passage"], item["quote"], item["start"], item["end"], direction), "source_id": index}

    decisions = {"ESTABLISHES": ("EXPLICIT",), "WITHHOLDS": ("CONTRARY",),
                 "BOTH_DIRECTIONS": ("EXPLICIT", "CONTRARY")}
    evidence = {}
    for check in assessment["assessments"]:
        claim = candidates[check["index"] - 1]
        directions = decisions.get(check["relation"], ())
        if correct_force:
            check["force_corrected"] = claim["force"] != check["source_force"]
        if source_only and directions:
            check["evidence"] = [witness(index, direction)
                                 for direction, field in (("EXPLICIT", "support_sources"),
                                                          ("CONTRARY", "withholding_sources"))
                                 for index in check[field]]
        else:
            check["evidence"] = [witness(index, direction) for direction in directions or ("CONTEXT",)
                                 for index in claim["sources"]]
        if directions:
            for entry in check["evidence"]:
                evidence[entry["source_id"], entry["direction"]] = entry
    row["relation_checks"] = assessment["assessments"]
    row["overlooked"] = [witness(index, "REVIEW") for index in assessment["overlooked_sources"]]
    if row["overlooked"]:
        row["status"] = "EVIDENCE_NEEDS_REVIEW"
    elif not evidence:
        row["status"] = "UNRESOLVED"
    else:
        directions = {direction for _, direction in evidence}
        row.update(status="PROVISIONAL_SCOPE_READING",
                   provisional_label="MIXED" if len(directions) == 2 else next(iter(directions)),
                   evidence=list(evidence.values()))
