"""Require separate evidence for the parts of a composite LAIF component."""
from __future__ import annotations

from scripts import laif_llm_mechanism_check as mechanism
from scripts.laif_llm_citation_ids import resolve, units
from scripts.laif_llm_claim_scope import fields, short, source_ids
from scripts.laif_llm_evidence_audit import schema


METHOD = mechanism.LINKED_METHOD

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
CONNECTION = """For each field give the IDs of only the numbered source units
that establish that part. For 'link' give the source IDs showing how the parts
apply together. Return LINKED only if every part and that connection is actually
established. Use SEPARATE for superficially relevant material on different
objects, circumstances or mechanisms. Use MISSING when essential evidence is
absent from the supplied view. Related clauses may be recorded for review,
but do not call them linked without a source basis. Paraphrase the decisive
connection or gap in one short English sentence. Use source IDs for quotations."""


def answer_shape(required, count):
    ids = mechanism.bounded_ids(mechanism.FINDING, count)["properties"]["source_ids"]
    return schema({"status": {"type": "string", "enum": ["LINKED", "SEPARATE", "MISSING"]},
                   "reason": short(250), "link": ids, **{role: ids for role in required}})


def validate(value, shape, required, count):
    value = fields(value, shape)
    for key in (*required, "link"):
        source_ids(value[key], count)
    if value["status"] == "LINKED" and (not all(value[key] for key in required) or not value["link"]):
        raise ValueError("A linked result needs original evidence for every part and the connection.")
    return value


def adjudicate(session, component, text, spans, scope, request, locate, row):
    numbered = units(text, spans, multilingual=True)
    parts, support, restriction = CONTRACTS[component]
    row["linked_evidence_parts"] = list(parts)
    accepted = {}
    for key, target, instruction, direction in (
        ("support", support, FIND_SUPPORT, "EXPLICIT"),
        ("restriction", restriction, FIND_LIMIT, "CONTRARY"),
    ):
        required = {**parts, "operation": target}
        shape = answer_shape(required, len(numbered))
        payload, data = mechanism.numbered_request(session, component, text, spans,
                                                   instruction + "\n" + CONNECTION, shape, scope, request, numbered)
        data["required_source_parts"] = required
        data["link"] = "Original source text showing the parts apply to the same mechanism and case."
        answer = mechanism.ask(session, f"{component}-{key}-linked", payload, data,
                               lambda value: validate(value, shape, required, len(numbered)))
        citations = {}

        def for_role(role):
            witnesses = []
            for index in answer[role]:
                unit = resolve(text, spans, numbered, index)
                label = direction if answer["status"] == "LINKED" else "REVIEW"
                witness = {**locate(unit["passage"], unit["quote"], unit["start"], unit["end"], label),
                           "source_id": index}
                citations[index] = witness
                witnesses.append(witness)
            return witnesses

        row[key] = {"result": answer["status"], "reason": answer["reason"],
                    "source_roles": {role: for_role(role) for role in (*required, "link")},
                    "evidence": list(citations.values())}
        if answer["status"] == "LINKED":
            accepted[direction] = row[key]["evidence"]
    if not accepted:
        row["status"] = "UNRESOLVED"
    else:
        row.update(status="PROVISIONAL_SCOPE_READING",
                   provisional_label="MIXED" if len(accepted) == 2 else next(iter(accepted)),
                   evidence=[item for witnesses in accepted.values() for item in witnesses])
