"""Require separate evidence for the parts of a composite LAIF component."""
from __future__ import annotations

from bisect import bisect_left

from scripts import laif_llm_mechanism_check as mechanism
from scripts.laif_llm_citation_ids import resolve, units
from scripts.laif_llm_claim_scope import fields, short, source_ids
from scripts.laif_llm_evidence_audit import schema
from scripts.laif_llm_word_tables import attach as attach_table_locations


METHOD = mechanism.LINKED_METHOD
VERIFY_METHOD = mechanism.VERIFY_LINKED_METHOD
TRIGGER_METHOD = mechanism.TRIGGER_LINKED_METHOD
INDEXED_METHOD = mechanism.INDEXED_LINKED_METHOD
COMPLETE_METHOD = mechanism.COMPLETE_LINKED_METHOD
ROUTES_METHOD = mechanism.ROUTES_LINKED_METHOD
QUALIFIED_METHOD = mechanism.QUALIFIED_LINKED_METHOD
SCOPED_METHOD = mechanism.SCOPED_LINKED_METHOD
RECONCILED_METHOD = mechanism.RECONCILED_LINKED_METHOD
RECOVERY_METHOD = mechanism.RECOVERY_LINKED_METHOD
RECONCILIATION_METHODS = (RECONCILED_METHOD, RECOVERY_METHOD)
SOURCE_DISPLAY_METHODS = (SCOPED_METHOD, *RECONCILIATION_METHODS)
QUALIFICATION_METHODS = (QUALIFIED_METHOD, *SOURCE_DISPLAY_METHODS)
ROUTES_METHODS = (ROUTES_METHOD, *QUALIFICATION_METHODS)
COMPLETE_METHODS = (COMPLETE_METHOD, *ROUTES_METHODS)
METHODS = (METHOD, VERIFY_METHOD, TRIGGER_METHOD, INDEXED_METHOD, *COMPLETE_METHODS)

# These are documentary prompts for existing components, not scoring rules.
# The last field describes the disputed operation in each direction.
CONTRACTS = {
    "Q1.2": (
        {"protection": "The specific protection or safeguard afforded to the affected person.",
         "failure": "A failure, breach or denial of that protection that can trigger a remedy."},
        "An available corrective or restorative action for that failure. A hearing, report or sanction alone is insufficient.",
        "An express exclusion of corrective or restorative action for that failure. A filing rule alone is insufficient.",
    ),
    "Q1.1": (
        {"restriction": "The stated restriction and its affected class.",
         "protection": "The protection attached to that restriction for the affected class."},
        "Evidence of comparable enforceability or effective access to enforcement. Two mandatory verbs alone do not show parity.",
        "A stated disparity in enforceability or effective access for the restriction and its associated protection.",
    ),
    "A.2.0": (
        {"stated_objective": "The disclosed objective of this system.",
         "implemented_objective": "Evidence or a verification procedure addressing the objective actually pursued by that system."},
        "A documented correspondence or procedure for verifying correspondence between the disclosed and implemented objectives.",
        "A documented mismatch, or express exclusion of verification of that correspondence.",
    ),
    "A.4.0": (
        {"confidence": "The system's expressed estimate of confidence in its prediction or output.",
         "observed_accuracy": "The observed correctness or outcomes that correspond to those estimates."},
        "A comparison of the stated confidence and observed accuracy for comparable outputs.",
        "An express exclusion of comparison between these confidence estimates and corresponding observed accuracy.",
    ),
    "A.4.2": (
        {"calibration": "The calibration measure or performance relationship being checked.",
         "trigger": "The observed condition, threshold or change that triggers review or correction."},
        "The review or corrective action required by that trigger for the measured system or case.",
        "An express exclusion of review or correction under that trigger for the same measured system or case.",
    ),
    "Q3.2": (
        {"irreversible_action": "The specific action whose effects cannot be reversed.",
         "justification": "The justification provision applicable to that action, including an explicit waiver where material."},
        "The authority or approval and the justification required for the same irreversible action.",
        "An express exclusion of justification or approval for that same irreversible action.",
    ),
}

FIND_SUPPORT = """Build one source-backed chain supporting the requested component.
Follow the defined terms, cross-references, table lead-ins and named procedures.
Identify the same protected object, actor, action and triggering circumstances where
they matter. A clause may cover several fields. Do not connect provisions only
because they appear near each other. Use an empty ID list for a missing part."""
FIND_LIMIT = """Search independently for express source evidence against the requested
component. Follow relevant scope exclusions, defined terms and cross-references.
Find an actual opposing provision for the same protection, action or comparison
in a stated case. Terms on an available remedy or permission do not show denial.
An unrelated prohibition cannot close the chain. Use an empty ID list for a
missing part."""
FIND_REMEDY_FIRST = """Start from an original rule making a concrete remedy
available, then trace the triggering adverse event and the protected activity
or entitlement that event defeats. A single provision can identify the service
or right, its failure and a remedy. A service schedule or promised transaction
can supply the protected expectation where the source makes its failure the
trigger of redress. A remedy rule can state that connection without a separate
guarantee heading or a formal finding of fault. A complaint, referral or general
oversight power alone gives no corrective outcome. If multiple remedies have
support, prefer one with clear original clauses establishing its application
and any material exclusion to that same remedy. Do not combine exclusions
from one remedy with unrelated access to another."""
FIND_EXCLUSION_FIRST = """Start with the provision expressly limiting a
specific corrective outcome. Identify the case or alleged contravention to
which the limit applies and the affected protection in the original text.
An institution can expressly disclaim a particular form of redress for matters
reported to its channel without eliminating other routes. Use the actual
remedy, actor and inquiry scope. Do not treat general complaint handling, an
ordinary condition or a disclaimer about legal advice as a direct remedy bar."""
CONNECTION = """For each field give the IDs of only the numbered source units
that establish that part. For 'link' give the source IDs showing how the parts
apply together. Return LINKED only if every part and that connection is actually
established. Use SEPARATE for superficially relevant material on different
objects, circumstances or mechanisms. Use MISSING when essential evidence is
absent from the supplied view. Related clauses may be recorded for review,
but do not call them linked without a source basis. Paraphrase the decisive
connection or gap in one short English sentence. Use source IDs for quotations."""


CHECK_LINK = """Independently inspect each nominated source chain. The IDs are an
index only and the previous reader's words are not supplied. Inspect what the
original clause actually says and what the component requires.
Object: SAME only if the items address the required system, protected object,
mechanism or class. A threshold for one operation and a correction for another
are different objects even when both appear in the same section.
Connection: MATCH only if the source actually supplies the required relation.
For a trigger/action question find a condition and an action it activates.
An observed count, comparison or fixed timetable alone is not a trigger plus
corrective step. Analogously, an actual objective and a promise must be compared
for the same system, and a remedy must be available for the stated failure.
Force: OPERATIVE only if the source establishes the actual permission, duty,
authority, comparison or express denial required in this direction. Silence or
a condition attached to an available mechanism is not an express denial.
Use UNKNOWN if genuinely unresolved. State the decisive issue in one short
sentence. Cite original unit IDs where the linkage or distinction is visible."""


def verify_chains(session, component, text, spans, scope, request, numbered, cases, required, *, stage_suffix=""):
    ids = mechanism.bounded_ids(mechanism.FINDING, len(numbered))["properties"]["source_ids"]
    def choice(*values):
        return {"type": "string", "enum": [*values, "UNKNOWN"]}

    check = schema({"object": choice("SAME", "DIFFERENT"),
                    "connection": choice("MATCH", "NO_MATCH"),
                    "force": choice("OPERATIVE", "NOT_OPERATIVE"),
                    "reason": short(220), "source_ids": ids})
    form = schema({key: check for key in cases})
    payload, data = mechanism.numbered_request(session, component, text, spans,
                                               CHECK_LINK, form, scope, request, numbered)
    data["candidate_chains"] = {
        key: {"required_parts": required[key], "source_roles": {role: case[role]
               for role in (*required[key], "link")}} for key, case in cases.items()
    }

    def validate(value):
        fields(value, form)
        for key, result in value.items():
            fields(result, check)
            anchors = source_ids(result["source_ids"], len(numbered))
            passed = (result["object"], result["connection"], result["force"]) == ("SAME", "MATCH", "OPERATIVE")
            if passed and not set(anchors).intersection(cases[key]["operation"] + cases[key]["link"]):
                if session.plan.get("method") != RECOVERY_METHOD:
                    raise ValueError("Verification needs an original citation tied to the proposed operative link.")
                value[key] = {**result, "connection": "UNKNOWN",
                              "reason": "The verification cited no nominated operative clause or link."}
        return value

    return mechanism.ask(session, f"{component}-linked-verification{stage_suffix}", payload, data, validate)


CHECK_TRIGGER = """Look for the exact trigger and response for the calibration
control in A.4.2. This is a fresh check of the original, not agreement with an
earlier verdict. An ordinary observed quantity, an accuracy or quantity
comparison, counting a discrepancy, or signing a ledger is not a triggering
condition plus a corrective response. Find the words stating the condition on
which a response becomes required or is expressly withheld, such as exceeding
a tolerance, detecting a failure or observing a relevant change. A trigger can
be qualitative. Find the separate words establishing the response to that
condition. Both must concern the same calibration or reliability mechanism,
not a distinct safety or administrative operation. A response can be review,
adjustment, suspension, retesting or another operative correction. Use APPLIES
only if both exact fragments and the causal relationship exist for the proposed
direction."""
COPY_TRIGGER = """ Otherwise return MISSING or OTHER_CONTROL, describe the gap and
leave both fragments empty. Copy each fragment exactly, once, in the original
language and choose the source ID containing it. Never join two source units
inside one fragment. Use source_id 0 only for an empty fragment."""
INDEX_TRIGGER = """ Otherwise return MISSING or OTHER_CONTROL and describe the gap.
For APPLIES, choose one original numbered unit for the trigger
and one for the response. Do not copy or translate the source words. Use
ONE_CLAUSE when the same unit contains both distinct operative provisions and
LINKED_CLAUSES when different units supply them. For MISSING or OTHER_CONTROL,
return 0 for both IDs and NOT_LINKED. Keep the reason to one complete sentence."""


def bind_indexed_trigger(result, text, spans, numbered, locate):
    applies = result["status"] == "APPLIES"
    trigger, response = result["trigger_id"], result["response_id"]
    if type(trigger) is not int or type(response) is not int:
        raise ValueError("Calibration evidence needs integer source IDs.")
    if not applies:
        if (trigger, response, result["relationship"]) != (0, 0, "NOT_LINKED"):
            raise ValueError("An unconfirmed calibration mechanism must leave the source IDs empty.")
        return
    expected = "ONE_CLAUSE" if trigger == response else "LINKED_CLAUSES"
    if result["relationship"] != expected:
        raise ValueError("The stated linkage must agree with the located trigger and response.")
    for key, index in (("trigger", trigger), ("response", response)):
        unit = resolve(text, spans, numbered, index)
        result[key] = {**locate(unit["passage"], unit["quote"], unit["start"], unit["end"], "REVIEW"),
                       "source_id": index}


def calibration_gate(session, component, text, spans, scope, request, numbered, cases, locate):
    indexed = session.plan.get("method") in (INDEXED_METHOD, *COMPLETE_METHODS)
    id_field = {"type": "integer", "enum": list(range(len(numbered) + 1))}
    fragment = schema({"source_id": id_field, "text": {"type": "string", "maxLength": 180}})
    evidence = ({"trigger_id": id_field, "response_id": id_field,
                 "relationship": {"type": "string", "enum": ["ONE_CLAUSE", "LINKED_CLAUSES", "NOT_LINKED"]}}
                if indexed else {"trigger": fragment, "response": fragment})
    entry = schema({"status": {"type": "string", "enum": ["APPLIES", "MISSING", "OTHER_CONTROL"]},
                    **evidence, "reason": short(220)})
    form = schema({key: entry for key in cases})
    instruction = CHECK_TRIGGER + (INDEX_TRIGGER if indexed else COPY_TRIGGER)
    payload, data = mechanism.numbered_request(session, component, text, spans,
                                               instruction, form, scope, request, numbered)
    data["directions_to_check"] = {key: {role: case[role] for role in ("calibration", "trigger", "operation", "link")}
                                   for key, case in cases.items()}

    def validate(value):
        value = fields(value, form)
        for result in value.values():
            fields(result, entry)
            if indexed:
                bind_indexed_trigger(result, text, spans, numbered, locate)
                continue
            applies = result["status"] == "APPLIES"
            for role in ("trigger", "response"):
                part = result[role]
                if not isinstance(part, dict) or set(part) != set(fragment["required"]):
                    raise ValueError("Malformed calibration source fragment.")
                index, quote = part["source_id"], part["text"]
                if type(index) is not int or not isinstance(quote, str) or len(quote) > 180:
                    raise ValueError("Malformed calibration trigger or response span.")
                if not applies:
                    if (index, quote) != (0, ""):
                        raise ValueError("An unconfirmed trigger and response must be empty.")
                    continue
                unit = resolve(text, spans, numbered, index)
                start = unit["quote"].find(quote)
                if len(quote.strip()) < 3 or start < 0 or unit["quote"].find(quote, start + 1) >= 0:
                    raise ValueError("A calibration trigger and response need exact original source fragments.")
                offset = unit["start"] + start
                result[role] = {**locate(unit["passage"], quote, offset, offset + len(quote), "REVIEW"),
                                "source_id": index}
            if applies:
                trigger, response = result["trigger"], result["response"]
                if trigger["start"] < response["end"] and response["start"] < trigger["end"]:
                    raise ValueError("The trigger and its response need distinct source fragments.")
        return value

    return mechanism.ask(session, f"{component}-operative-trigger", payload, data, validate)


def answer_shape(required, count):
    ids = mechanism.bounded_ids(mechanism.FINDING, count)["properties"]["source_ids"]
    return schema({"status": {"type": "string", "enum": ["LINKED", "SEPARATE", "MISSING"]},
                   "reason": short(250), "link": ids, **{role: ids for role in required}})


def validate(value, shape, required, count, *, complete=False):
    value = fields(value, shape)
    for key in (*required, "link"):
        source_ids(value[key], count)
    missing = [key for key in (*required, "link") if not value[key]]
    if value["status"] != "LINKED" or not missing:
        return value
    if not complete:
        raise ValueError("A linked result needs original evidence for every part and the connection.")
    return {**value, "status": "PARTIAL_CHAIN", "attempted_status": "LINKED", "missing_roles": missing}


def required_parts(component, positive, parts, target, *, complete, routes=False):
    if routes and component == "Q1.2":
        return {
            "protection": "The guarantee, right or protective service commitment applicable to the affected case.",
            "failure": "The breach or failure of that same guarantee, right or commitment.",
            "operation": (
                "An available corrective or restorative action, including a stated route to apply for a specific "
                "repair, refund or comparable remedy on that failure. Eligibility conditions can establish a "
                "claim route without guaranteeing success. A notification or bare complaint channel is insufficient."
                if positive else
                "An express exclusion of a substantive remedy for that failure and affected class. A filing "
                "condition or a rule requiring a claim through an authorized party does not by itself eliminate the remedy."
            ),
        }
    if not complete or component != "Q3.2":
        return {**parts, "operation": target}
    action = "The action at issue and its substantially irreversible outcome."
    if positive:
        return {
            "irreversible_action": action,
            "justification": "A substantive reason or justification required before this particular irreversible action. "
                             "A consequence, acknowledgement, consent or procedural step is insufficient by itself.",
            "operation": "The actor's authority or the approval required to take that same action.",
        }
    return {
        "irreversible_action": action,
        "operation": "An express removal, waiver or denial of the need for justification or approval for this very action. "
                     "A different action, an available procedure or silence about reasons does not waive a requirement.",
    }


def propose_chain(session, component, text, spans, scope, request, numbered, key, instruction, required, complete,
                  *, focus=None, index=None, stage_suffix=""):
    shape = answer_shape(required, len(numbered))
    payload, data = mechanism.numbered_request(session, component, text, spans,
                                               instruction + "\n" + CONNECTION, shape, scope, request, numbered)
    data["required_source_parts"] = required
    data["link"] = "Original source text showing the parts apply to the same mechanism and case."
    if session.plan.get("method") in ROUTES_METHODS and component == "Q1.2":
        data["scope_check"] = ("Read each eligibility or criteria item under its original lead-in. The claim provision "
                               "and the failure condition can be separated in a list. Say which class can invoke "
                               "what outcome without presenting an application as a guaranteed result.")

    if focus:
        data["possible_exclusion_source_ids"] = focus
        payload["system"] += ("\nReconsider these original exclusion passages together with the proposed protection and failure. "
                              "An express bar on a remedy for a class still within the protected scope can establish "
                              "a contrary lane. A procedural requirement alone cannot. Cite the appropriate source roles.")

    if index is not None:
        data["indexed_original_clauses"] = index
        if stage_suffix.endswith("-another-benefit") and key == "support":
            payload["system"] += (
                "\nStart with the listed alternative outcome provisions. Find another concrete benefit "
                "that the cited failure activates. A different form of relief or a provisional relief "
                "available during a process can have separate eligibility. Earlier outcome provisions "
                "are context only. Use MISSING if the listed alternatives give no separate benefit."
            )
        if stage_suffix.endswith("-alternative"):
            payload["system"] += ("\nFind another operative outcome in the original clauses. Start with the indexed "
                                  "outcomes outside the unsupported proposal and test their actual conditions. "
                                  "Return MISSING if no alternative independently closes the chain.")

    def check(value):
        return validate(value, shape, required, len(numbered), complete=complete)

    stage = f"{component}-{key}-linked" + ("-scope" if focus else "") + stage_suffix
    first = mechanism.ask(session, stage, payload, data, check)
    if first["status"] != "PARTIAL_CHAIN":
        return first, None
    data["missing_roles_in_prior_attempt"] = first["missing_roles"]
    payload["system"] += ("\nThe earlier response claimed a link but did not supply source IDs for the named fields. "
                          "Re-examine the original independently for those parts. Use MISSING or SEPARATE if "
                          "the complete chain is unsupported. Cite passages that actually fill each required role.")
    return mechanism.ask(session, stage + "-recheck", payload, data, check), first


QUALIFY = """Locate the source conditions on the specific remedy being reviewed.
The candidate IDs identify the remedy; inspect the rest of the original source
for all applicable eligibility, claim conditions, deadlines and express
exclusions, including sentences outside the candidate IDs. A rule that only a
certain party can apply belongs under eligible people. Preserve the distinction
between calendar days, business days and other time units by selecting the
source ID rather than writing any summary. Put a class or event expressly
outside scope under excluded cases. Use only exact numbered source IDs and
leave a list empty if no applicable unit is selected. Set more_for_review when
the supplied space or number of references cannot capture a material scope limit."""


def qualify_remedy(session, component, text, spans, scope, request, numbered, operation, witness, *, stage_suffix=""):
    names = ("eligible_people", "claim_conditions", "deadlines", "excluded_cases")
    ids = mechanism.bounded_ids(mechanism.FINDING, len(numbered))["properties"]["source_ids"]
    form = schema({**{key: ids for key in names}, "more_for_review": {"type": "boolean"}})
    payload, data = mechanism.numbered_request(session, component, text, spans,
                                               QUALIFY, form, scope, request, numbered)
    data["remedy_source_ids"] = operation

    def validate_qualification(value):
        value = fields(value, form)
        if type(value["more_for_review"]) is not bool:
            raise ValueError("Invalid scope coverage flag.")
        for key in names:
            source_ids(value[key], len(numbered))
        return value

    selection = mechanism.ask(session, f"{component}-remedy-qualifications{stage_suffix}", payload, data,
                              validate_qualification)
    return {"more_for_review": selection["more_for_review"],
            "source_roles": {key: [witness(index, "REVIEW") for index in selection[key]] for key in names}}


COMPARE_EXCLUSION = """Compare the original remedy with the candidate exclusions.
First read the positive rule on its own. Identify its original coverage before
applying any limitation of the remedy. Then read the candidate provisions as
written, including list introductions, category names, and linked headings.
DENIAL means a stated exception removes access to a substantive remedy covered
by the positive rule for a subset of the same cases. A refusal of one substantive
form can narrow the remedy even if a different form survives. Keep those effects
distinguishable. A separate exception can inherit the original failure condition.
TERMS_ONLY means the clause sets an application rule, amount, delivery method
or another term on relief that remains available.
OUTSIDE_SCOPE means the candidate concerns a different mechanism, or the
original rule itself limits coverage to a different class. The fact that a
remedy is denied in a separate clause does not show that the original protection
was out of scope. Identify the original source basis for that distinction.
UNCLEAR means material scope cannot be resolved from the supplied text.
When any candidate could change the conclusion and its relation cannot be
resolved, use UNCLEAR unless another candidate establishes a DENIAL.
For any definitive relation, give original source IDs for both sides:
restriction_ids for the candidate restriction and its necessary context,
relationship_ids for the original remedy alongside any clause establishing
the scope match or difference. Use the original text for your judgment."""

RECHECK_EXCLUSION = """Establish both sides from the original, without relying on
an earlier finding. Consider whether the candidate's affected class would be
covered by the stated remedy rule if that candidate were omitted. If a separate
provision prevents that class entering the original rule, identify it. If the
same activity is covered in general and the candidate removes one substantive
remedy for a stated subclass, identify the broad original rule and the exact
carve-out. If they address different failures or distinct processes, identify
both processes. Use UNCLEAR if the original words cannot support the comparison."""


CHECK_DENIAL_EFFECT = """Read only these numbered provisions. Determine what
they expressly remove. Choose REDRESS_WITHHELD when the words directly bar a
substantive remedy, such as a refund, repair, restoration or compensation, or
state an equivalent withdrawal of relief. Include the words that actually
remove the relief and any necessary class or list introduction. A statement
about fault, responsibility for an event, scope of a service, billing or
administrative processing may be material but does not itself say what relief
is refused. For such a statement choose OTHER_EFFECT. Choose UNCLEAR if the
supplied clauses are fragments or if they depend on an omitted provision.
Use original source IDs for the stated effect."""
CHECK_ENTITLEMENT_EFFECT = """Distinguish an unavailable form of relief from an
express exemption from the obligation to provide it. REDRESS_WITHHELD means the
source expressly makes the relief unavailable. ENTITLEMENT_EXCLUDED means the
original wording expressly removes a duty to provide this specific relief
in the stated case. A named remedy may be discretionary after an exemption,
and other remedies may survive. Do not infer that all possible redress is
forbidden. Use OTHER_EFFECT for generic responsibility, fault or procedural
conditions when the original words say nothing about this relief. Use UNCLEAR
if the scope or the type of relief cannot be determined from these clauses."""

CHECK_REMEDY_ACTION = """Read only the numbered clauses. Does the source state
a concrete corrective or restorative outcome, or a route to request one?
Select SPECIFIC_REDRESS when it states a substantive action such as a refund,
indemnity, replacement, repair, enforceable correction, or another material
remedy. A conditional route to request that action qualifies when the outcome
is identified. A general responsibility to ensure compliance, receiving or
investigating a complaint, providing a response, or referring to oversight
does not alone establish what correction is available. Mark such clauses
OTHER_EFFECT. If linked text is necessary to tell what can happen and it was
not supplied, use UNCLEAR. Mark the original words that establish the effect."""


def check_remedy_effect(session, component, text, spans, scope, request, numbered, direct_ids, *, denial,
                        stage_suffix="", entitlement=False, original_remedy=()):
    instruction = CHECK_DENIAL_EFFECT if denial else CHECK_REMEDY_ACTION
    effects = ["REDRESS_WITHHELD" if denial else "SPECIFIC_REDRESS", "OTHER_EFFECT", "UNCLEAR"]
    if entitlement:
        instruction += "\n" + CHECK_ENTITLEMENT_EFFECT
        effects.append("ENTITLEMENT_EXCLUDED")
    ids = mechanism.bounded_ids(mechanism.FINDING, len(numbered))["properties"]["source_ids"]
    form = schema({"effect": {"type": "string", "enum": effects},
                   "source_ids": {**ids, "items": {"type": "integer", "enum": direct_ids}}})
    payload, data = mechanism.numbered_request(session, component, text, spans, instruction, form,
                                               scope, request, numbered)
    for passage in data["source_passages"]:
        passage["units"] = [unit for unit in passage["units"] if unit["source_id"] in direct_ids]
    if original_remedy:
        payload["system"] = mechanism.USAGE + """
Use the original remedy clause only to name the benefit. Read the candidate
clauses as written, preserving the connection between a list introduction and
its items. Is there at least one stated case in which the original words say
a person will not receive this benefit, or lose their entitlement to it?
Return REDRESS_WITHHELD or ENTITLEMENT_EXCLUDED with the exact operative
clauses and the affected case. If every candidate only states other effects,
use OTHER_EFFECT. If the supplied text leaves a material issue unresolved,
use UNCLEAR. Cite the candidate clauses only."""
        original_spans = [numbered[number - 1] for number in original_remedy]
        data["original_remedy_clauses"] = [text[start:end] for start, end in original_spans]

    def validate(value):
        value = fields(value, form)
        selected = source_ids(value["source_ids"], len(numbered))
        if set(selected).difference(direct_ids):
            raise ValueError("The effect check can cite only the supplied clauses.")
        return value

    stage = "exclusion-effect" if denial else "action-effect"
    if entitlement:
        stage += "-entitlement"
    return mechanism.ask(session, f"{component}-remedy-{stage}{stage_suffix}", payload, data, validate)


def check_matched_benefit(session, component, text, spans, scope, request, numbered,
                          positive_ids, negative_ids, *, stage_suffix):
    instruction = """Does an original positive clause grant the specific form of
redress addressed by the negative clause? Compare the actual outcome, the actor
and the affected case. General authority to correct a problem does not establish
the availability of every different remedy. Interim relief, final settlement,
replacement and reimbursement can be separate. Use SAME only when the positive
words provide the very benefit that the negative words withhold in a stated case.
Cite original IDs on each side. Use DISTINCT or UNCLEAR when necessary."""
    form = schema({
        "relation": {"type": "string", "enum": ["SAME", "DISTINCT", "UNCLEAR"]},
        "positive_ids": {"type": "array", "items": {"type": "integer", "enum": positive_ids}, "maxItems": 4},
        "negative_ids": {"type": "array", "items": {"type": "integer", "enum": negative_ids}, "maxItems": 4},
    })
    payload, data = mechanism.numbered_request(session, component, text, spans, instruction, form,
                                               scope, request, numbered)
    def original(ids):
        clauses = []
        for number in ids:
            start, end = numbered[number - 1]
            clauses.append(attach_table_locations(session, {"source_id": number, "text": text[start:end]}, start, end))
        return clauses

    data["source_passages"] = {"positive": original(positive_ids), "negative": original(negative_ids)}

    def validate(value):
        value = fields(value, form)
        for key, offered in (("positive_ids", positive_ids), ("negative_ids", negative_ids)):
            chosen = source_ids(value[key], len(numbered))
            if set(chosen).difference(offered) or (value["relation"] == "SAME" and not chosen):
                raise ValueError("A shared benefit needs a cited original clause from each direction.")
        return value

    return mechanism.ask(session, f"{component}-same-remedy-benefit{stage_suffix}", payload, data, validate)


def complete_cited_lines(text, numbered, selected):
    """Return the numbered statements sharing the selected original lines."""
    context = set(selected)
    for index in selected:
        start, end = numbered[index - 1]
        line_start = text.rfind("\n", 0, start) + 1
        line_end = text.find("\n", end)
        first = bisect_left(numbered, (line_start,))
        stop = len(numbered) if line_end < 0 else bisect_left(numbered, (line_end,))
        context.update(range(first + 1, stop + 1))
    return sorted(context)


def reconcile_exclusion(session, component, text, spans, scope, request, numbered, support, focus, witness,
                        *, stage_suffix="", linked_anchors=False):
    ids = mechanism.bounded_ids(mechanism.FINDING, len(numbered))["properties"]["source_ids"]
    form = schema({
        "relation": {"type": "string", "enum": ["DENIAL", "TERMS_ONLY", "OUTSIDE_SCOPE", "UNCLEAR"]},
        "restriction_ids": ids, "relationship_ids": ids,
    })
    remedy_ids = set(support["operation"])
    if linked_anchors:
        remedy_ids.update(support["link"])
        stage_suffix += "-bound"
    protection_ids = set(support["protection"])

    def validate(value):
        value = fields(value, form)
        source_ids(value["restriction_ids"], len(numbered))
        source_ids(value["relationship_ids"], len(numbered))
        return value

    def grounded(value):
        anchors = remedy_ids | protection_ids if value["relation"] == "OUTSIDE_SCOPE" else remedy_ids
        return (value["relation"] != "UNCLEAR" and bool(set(focus).intersection(value["restriction_ids"]))
                and bool(anchors.intersection(value["relationship_ids"])))

    payload, data = mechanism.numbered_request(session, component, text, spans, COMPARE_EXCLUSION, form,
                                               scope, request, numbered)
    if linked_anchors:
        payload["system"] += ("\nFor a matching remedy exception, cite an original clause naming the same concrete "
                              "relief in both scopes. An operative clause can serve as a link and as evidence "
                              "of relief. A broad heading or a clause addressing a different form is insufficient.")
        data["available_positive_anchors"] = sorted(remedy_ids)
    original_system = payload["system"]
    data["remedy_chain"] = {role: support[role] for role in ("protection", "failure", "operation", "link")}
    data["candidate_exclusion_source_ids"] = focus
    proposed = mechanism.ask(session, f"{component}-remedy-exclusion{stage_suffix}", payload, data, validate)
    recovery = None
    active = proposed
    if not grounded(proposed):
        payload["system"] += "\n" + RECHECK_EXCLUSION
        recovery = mechanism.ask(session, f"{component}-remedy-exclusion-recover{stage_suffix}", payload, data, validate)
        active = recovery
    checked = None
    relation = "UNCLEAR"
    if grounded(active):
        payload["system"] = (original_system + "\nReconstruct the relationship from source words before "
                             "accepting any candidate link. " + RECHECK_EXCLUSION)
        checked = mechanism.ask(session, f"{component}-remedy-exclusion-verify{stage_suffix}", payload, data, validate)
        common = set(active["restriction_ids"]).intersection(checked["restriction_ids"], focus)
        if grounded(checked) and active["relation"] == checked["relation"] and common:
            relation = active["relation"]
    direct_effect = None
    effect_recheck = None
    effect_context = None
    benefit_match = None
    if relation == "DENIAL":
        negative_ids = checked["restriction_ids"]
        if linked_anchors:
            # Preserve a proposed list introduction when the verifier selected its
            # applicable item. The check must still cite a confirmed source clause.
            negative_ids = list(dict.fromkeys(active["restriction_ids"] + negative_ids))
        direct_effect = check_remedy_effect(session, component, text, spans, scope, request, numbered,
                                            negative_ids, denial=True, stage_suffix=stage_suffix,
                                            entitlement=linked_anchors)
        confirmed = set(checked["restriction_ids"])
        if linked_anchors:
            confirmed.intersection_update(focus)
        if linked_anchors and direct_effect["effect"] in ("OTHER_EFFECT", "UNCLEAR"):
            effect_context = complete_cited_lines(text, numbered, negative_ids)
            effect_recheck = check_remedy_effect(
                session, component, text, spans, scope, request, numbered, effect_context, denial=True,
                stage_suffix=stage_suffix + "-remedy-context-full-line", entitlement=True,
                original_remedy=checked["relationship_ids"],
            )
            if effect_recheck["effect"] != direct_effect["effect"]:
                if effect_recheck["source_ids"] and effect_recheck["effect"] in (
                        "REDRESS_WITHHELD", "ENTITLEMENT_EXCLUDED"):
                    confirmed.update(set(complete_cited_lines(text, numbered, sorted(confirmed))).intersection(focus))
                    benefit_match = check_matched_benefit(
                        session, component, text, spans, scope, request, numbered, checked["relationship_ids"],
                        effect_recheck["source_ids"], stage_suffix=stage_suffix,
                    )
                    if benefit_match["relation"] == "SAME":
                        effect_recheck, direct_effect = direct_effect, effect_recheck
                    else:
                        relation = "UNCLEAR"
                else:
                    relation = "UNCLEAR"
        if not confirmed.intersection(direct_effect["source_ids"]) or direct_effect["effect"] == "UNCLEAR":
            relation = "UNCLEAR"
        elif relation != "UNCLEAR" and direct_effect["effect"] == "OTHER_EFFECT":
            relation = "OTHER_EFFECT"
    citations = proposed["restriction_ids"] + proposed["relationship_ids"]
    for review in (recovery, checked):
        if review is not None:
            citations += review["restriction_ids"] + review["relationship_ids"]
    result = {"relation": relation, "proposal": proposed, "recovery": recovery, "verification": checked,
              "direct_effect": direct_effect,
              "evidence": [witness(index, "REVIEW") for index in dict.fromkeys(citations)]}
    if effect_recheck is not None:
        result["other_effect_check"] = effect_recheck
        result["contextual_effect_evidence"] = [witness(index, "REVIEW") for index in effect_context]
    if benefit_match is not None:
        result["benefit_match"] = benefit_match
    return result


def bind_chain(answer, required, direction, witness):
    evidence = {}

    def for_role(role):
        located = []
        for index in answer[role]:
            label = direction if answer["status"] == "LINKED" else "REVIEW"
            item = witness(index, label)
            evidence[index] = item
            located.append(item)
        return located

    return {"result": answer["status"], "reason": answer["reason"],
            "source_roles": {role: for_role(role) for role in (*required, "link")},
            "evidence": list(evidence.values())}


def adjudicate(session, component, text, spans, scope, request, locate, row, *, index=None, stage_suffix=""):
    numbered = units(text, spans, multilingual=True)
    def witness(index, direction):
        unit = resolve(text, spans, numbered, index)
        return {**locate(unit["passage"], unit["quote"], unit["start"], unit["end"], direction),
                "source_id": index}

    parts, support, restriction = CONTRACTS[component]
    method = session.plan.get("method")
    complete = method in COMPLETE_METHODS
    routes = method in ROUTES_METHODS
    row["linked_evidence_parts"] = list(required_parts(component, True, parts, support,
                                                      complete=complete, routes=routes))[:-1]
    accepted = {}
    cases = {}
    requirements = {}
    partial = False
    disputed_restriction = []
    for key, target, instruction, direction in (
        ("support", support, FIND_REMEDY_FIRST if index is not None else FIND_SUPPORT, "EXPLICIT"),
        ("restriction", restriction, FIND_EXCLUSION_FIRST if index is not None else FIND_LIMIT, "CONTRARY"),
    ):
        required = required_parts(component, key == "support", parts, target, complete=complete, routes=routes)
        answer, first = propose_chain(session, component, text, spans, scope, request, numbered,
                                      key, instruction, required, complete, index=index, stage_suffix=stage_suffix)
        row[key] = bind_chain(answer, required, direction, witness)
        if first is not None:
            row[key]["recheck"] = {"first_attempt_missing_roles": first["missing_roles"],
                                   "result": answer["status"]}
        if answer["status"] == "PARTIAL_CHAIN":
            partial = True
            row[key]["reason"] = "The proposed connection lacked source evidence for: " + ", ".join(answer["missing_roles"])
            row[key]["missing_roles"] = answer["missing_roles"]
        if answer["status"] == "LINKED":
            cases[key] = answer
            requirements[key] = required
            accepted[direction] = row[key]["evidence"]
    if cases and method in (VERIFY_METHOD, TRIGGER_METHOD, INDEXED_METHOD, *COMPLETE_METHODS):
        checks = verify_chains(session, component, text, spans, scope, request, numbered, cases, requirements,
                               stage_suffix=stage_suffix)
        row["proof_verification"] = checks
        for key, result in checks.items():
            result["evidence"] = [witness(index, "REVIEW") for index in result["source_ids"]]
            if (result["object"], result["connection"], result["force"]) != ("SAME", "MATCH", "OPERATIVE"):
                accepted.pop("EXPLICIT" if key == "support" else "CONTRARY")
        unknown = any("UNKNOWN" in (c["object"], c["connection"], c["force"]) for c in checks.values())
        if index is not None and "EXPLICIT" in accepted and "restriction" in checks and "CONTRARY" not in accepted:
            disputed_restriction = cases["restriction"]["operation"] + checks["restriction"]["source_ids"]
        if not accepted or (unknown and not disputed_restriction):
            row["status"] = "EVIDENCE_NEEDS_REVIEW"
            return
    if component == "A.4.2" and method in (TRIGGER_METHOD, INDEXED_METHOD, *COMPLETE_METHODS) and accepted:
        directions = {"support": "EXPLICIT", "restriction": "CONTRARY"}
        remaining = {key: case for key, case in cases.items() if directions[key] in accepted}
        gate = calibration_gate(session, component, text, spans, scope, request, numbered, remaining, locate)
        row["calibration_gate"] = gate
        for key, result in gate.items():
            if result["status"] != "APPLIES":
                accepted.pop(directions[key])
        if not accepted:
            row["status"] = "EVIDENCE_NEEDS_REVIEW"
            return
    if component == "Q1.2" and method in QUALIFICATION_METHODS and "EXPLICIT" in accepted:
        scope_check = qualify_remedy(session, component, text, spans, scope, request, numbered,
                                     cases["support"]["operation"], witness, stage_suffix=stage_suffix)
        row["remedy_qualifications"] = scope_check
        partial = partial or scope_check["more_for_review"]
        excluded = scope_check["source_roles"]["excluded_cases"]
        focus = [item["source_id"] for item in excluded]
        if index is not None:
            focus.extend(index["exclusions"])
            focus.extend(disputed_restriction)
            if "CONTRARY" in accepted:
                focus.extend(cases["restriction"]["operation"])
                accepted.pop("CONTRARY")
            focus = sorted(set(focus))
        if focus and "CONTRARY" not in accepted and method in RECONCILIATION_METHODS:
            compared = reconcile_exclusion(session, component, text, spans, scope, request, numbered,
                                           cases["support"], focus, witness,
                                           stage_suffix=stage_suffix + ("-disputed" if disputed_restriction else ""),
                                           linked_anchors=index is not None)
            row["remedy_exclusion_comparison"] = compared
            if compared["relation"] == "DENIAL":
                accepted["CONTRARY"] = [witness(index, "CONTRARY")
                                        for index in compared["direct_effect"]["source_ids"]]
                for index in compared.get("benefit_match", {}).get("positive_ids", []):
                    if not any(item["source_id"] == index for item in accepted["EXPLICIT"]):
                        accepted["EXPLICIT"].append(witness(index, "EXPLICIT"))
            partial = (partial or compared["relation"] == "UNCLEAR"
                       or bool(disputed_restriction and compared["relation"] != "DENIAL"))
        elif focus and "CONTRARY" not in accepted:
            required = required_parts(component, False, parts, restriction, complete=True, routes=True)
            revised, first = propose_chain(session, component, text, spans, scope, request, numbered,
                                           "restriction", FIND_LIMIT, required, True, focus=focus)
            row["restriction_qualification_recheck"] = bind_chain(revised, required, "CONTRARY", witness)
            if first is not None:
                row["restriction_qualification_recheck"]["first_attempt_missing_roles"] = first["missing_roles"]
            if revised["status"] == "PARTIAL_CHAIN":
                partial = True
            elif revised["status"] == "LINKED":
                checks = verify_chains(session, component, text, spans, scope, request, numbered,
                                       {"restriction": revised}, {"restriction": required}, stage_suffix="-scope")
                check = checks["restriction"]
                check["evidence"] = [witness(index, "REVIEW") for index in check["source_ids"]]
                row["scope_restriction_verification"] = check
                decision = (check["object"], check["connection"], check["force"])
                if decision == ("SAME", "MATCH", "OPERATIVE"):
                    accepted["CONTRARY"] = row["restriction_qualification_recheck"]["evidence"]
                partial = partial or "UNKNOWN" in decision
            elif method == SCOPED_METHOD and revised["status"] == "MISSING":
                overlap = sorted(set(focus).intersection(revised["operation"]))
                if overlap:
                    row["unresolved_exclusion_source_ids"] = overlap
                    partial = True
    if component == "Q1.2" and method in RECONCILIATION_METHODS and "EXPLICIT" in accepted and not partial:
        support = cases["support"]
        action_ids = list(dict.fromkeys(support["operation"] + support["link"]))
        action = check_remedy_effect(session, component, text, spans, scope, request, numbered, action_ids,
                                    denial=False, stage_suffix=stage_suffix)
        row["remedy_action_check"] = {**action, "evidence": [witness(index, "REVIEW")
                                                              for index in action["source_ids"]]}
        partial = action["effect"] != "SPECIFIC_REDRESS" or not action["source_ids"]
    if index is not None and "CONTRARY" in accepted and "EXPLICIT" not in accepted:
        denial = check_remedy_effect(session, component, text, spans, scope, request, numbered,
                                    cases["restriction"]["operation"], denial=True, stage_suffix=stage_suffix,
                                    entitlement=True)
        row["remedy_denial_check"] = {**denial, "evidence": [witness(item, "REVIEW") for item in denial["source_ids"]]}
        partial |= denial["effect"] not in ("REDRESS_WITHHELD", "ENTITLEMENT_EXCLUDED") or not denial["source_ids"]
    if partial:
        row["status"] = "EVIDENCE_NEEDS_REVIEW"
    elif not accepted:
        row["status"] = "UNRESOLVED"
    else:
        row.update(status="PROVISIONAL_SCOPE_READING",
                   provisional_label="MIXED" if len(accepted) == 2 else next(iter(accepted)),
                   evidence=[item for witnesses in accepted.values() for item in witnesses])
