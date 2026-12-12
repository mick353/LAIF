"""Discover operative cases and independently verify their effect and scope."""

from pathlib import Path
import json

from scripts import laif_final_scope as typed
from scripts import laif_linked_operations as linked
from scripts import laif_local_read as reader
from scripts import laif_model_backend as models
from scripts import laif_operative_evidence as operative
from scripts import laif_provision_cases as cases
from scripts import laif_provision_references as references
from scripts import laif_source_effects as effects
from scripts import laif_verified_provisions as verified


PROFILE = "reconciled-provisions"
PROTOCOL = "reconciled-provisions-v5"
MAX_CASES = 8
MAX_CITATIONS = 12
MAX_OUTPUT_TOKENS = 2300

DISCOVER = """Read the source as evidence. Determine what operative rules it states for the requested function.
The search leads are unclassified excerpts and may be irrelevant or incomplete. Read the whole numbered source.
Reconstruct each actual application case: the actor, action, affected party or object and its conditions.
Find distinct rights, duties and prohibitions within the function, including those stated away from the leads.
Check what happens in every listed alternative, and whether an exception actually removes the same function.
Keep conditions that preserve or qualify the function with the positive rule. A different power, a limit on
adjacent conduct, a stated aim or silence is not a removal. Do not create a case that says no rule was found.
GRANTS means the source makes the requested function operative in the case. REMOVES means the source explicitly
excludes it for that actor, action and object. Return both if distinct operative words establish both effects.
NEEDS_SOURCE is for an expressly referenced missing rule that decides this case. Otherwise omit uncertain cases.
Select the numbered item containing the operative verb and object for each case. Use the supplied item numbers,
without copying or combining the text. If the actor and action are on separate lines, anchor at the action and
include the actor and governing stem as citations. Include all numbered items required to establish the case,
even if they are discontinuous. In the claim, state who does what to whom and under which conditions. Do not use
a category name in place of this sentence. Include independent duties and alternatives as separate cases."""

CHECK = """Reconstruct the operative rule at each nominated numbered item using the original source. The nominations
and suggested citations are unclassified search leads. In one short sentence give the actor, action, object,
and when the action operates. Classify the effect of that action on the requested function. GRANTS establishes
it. REMOVES expressly denies, prohibits or withholds it in the stated case, even when the ordinary rule is
outside the passage. A different power, an alternative way of receiving the same protection or a limit on
adjacent conduct is OTHER. Use NEEDS_SOURCE only when missing referenced language would settle this operation.
Set entailed true if the nominated item and its governing items establish the reconstructed rule and effect.
Include the operative item and every necessary governing item. When the operative rule applies to a duty,
definition, protection, or class of cases defined elsewhere in the supplied text, include the defining words as
governing citations, even though they do not establish the queried action on their own. Include every applicable
branch of a combined list and any governing actor, action, trigger, object, or condition. Do not cite an unrelated
clause or treat scope wording from a different rule as an exception to this one."""


def source_items(values, count):
    return (isinstance(values, list) and len(values) <= MAX_CITATIONS
            and all(type(value) is int and 1 <= value <= count for value in values))


def search_leads(receipts, passage, source, spans):
    """Pass exact source coordinates forward without a reader's label or interpretation."""
    start = source["start_offset"]
    leads = set()
    for receipt in receipts:
        for witness in receipt["reading"]["witnesses"]:
            lo, hi = witness.get("operative_offsets", (witness["start_offset"], witness["end_offset"]))
            leads.update(number for number, (a, b) in enumerate(spans, 1) if lo < start + b and start + a < hi)
    return [{"item": number, "text": passage[slice(*spans[number - 1])]} for number in sorted(leads)]


def discover(answer, passage, source, spans):
    if not isinstance(answer, dict) or set(answer) != {"cases"}:
        raise ValueError("Case discovery returned an invalid result.")
    proposals = answer["cases"]
    if not isinstance(proposals, list) or len(proposals) > MAX_CASES:
        raise ValueError("Case discovery exceeded the case limit.")
    found = {}
    for proposal in proposals:
        if (not isinstance(proposal, dict) or set(proposal) != {"item", "effect", "claim", "citations"}
                or not source_items([proposal["item"]], len(spans))
                or not source_items(proposal["citations"], len(spans))
                or proposal["effect"] not in (*linked.EFFECTS, "NEEDS_SOURCE")
                or not isinstance(proposal["claim"], str) or not 0 < len(proposal["claim"].strip()) <= 330):
            raise ValueError("Case discovery returned an invalid operative claim.")
        lo, hi = spans[proposal["item"] - 1]
        witness = cases.source_witness(proposal["item"], passage[lo:hi],
                                       linked.EFFECTS.get(proposal["effect"], "EXPLICIT"), passage, source, spans)
        if witness:
            found[f"case_{len(found) + 1}"] = {"proposal": proposal, "witness": witness}
    return found


def select(proposals, checks, items, passage, source, spans):
    if not isinstance(checks, dict) or set(checks) != set(proposals):
        raise ValueError("The verifier must return a separate result for every case.")
    accepted, decisions = {}, {}
    gaps = []
    for key, proof in checks.items():
        if (not isinstance(proof, dict) or set(proof) != {"effect", "entailed", "description", "citations"}
                or proof["effect"] not in linked.RELATIONS or type(proof["entailed"]) is not bool
                or not isinstance(proof["description"], str) or not 0 < len(proof["description"].strip()) <= 330
                or not source_items(proof["citations"], len(items))):
            raise ValueError("The verifier returned an invalid proof.")
        proposal, witness = proposals[key]["proposal"], proposals[key]["witness"]
        effect = proof["effect"]
        if effect == "NEEDS_SOURCE" and proposal["effect"] == effect and proposal["item"] in proof["citations"]:
            gaps.append({"item": proposal["item"], "reason": proof["description"]})
        if (proof["entailed"] and effect in linked.EFFECTS and effect == proposal["effect"]
                and proposal["item"] in proof["citations"]):
            accepted[key] = witness
            decisions[key] = verified.retain_list_connectives(
                {"relation": effect, "scope": proof["description"], "context_items": proof["citations"]},
                proposal["item"], items)
    reading = linked.select_checked({"label": "UNRESOLVED", "witnesses": []}, accepted, decisions,
                                    passage, source, spans, audit=True)
    if gaps:
        reading["source_gaps"] = gaps
        if reading["label"] == "UNRESOLVED":
            reason = "Referenced source text is required to establish the proposed operation."
            reading.update(label="REVIEW", review_cause=reason, reader_reason=reason)
    return reading


def anchor(witness):
    return tuple(witness.get("operative_offsets", (witness["start_offset"], witness["end_offset"])))


def reconcile_checked(discovered, earlier):
    """Keep separately verified cases and defer a collision on the same operative words."""
    if earlier["label"] not in {"EXPLICIT", "CONTRARY", "MIXED"} or not earlier["witnesses"]:
        return discovered
    witnesses = {(*effects.witness_key(w), *anchor(w)): w
                 for reading in (earlier, discovered) for w in reading["witnesses"]}
    support, contrary = [], []
    for witness in witnesses.values():
        (support if witness["direction"] == "EXPLICIT" else contrary).append(anchor(witness))
    overlap = any(a < d and c < b for a, b in support for c, d in contrary)
    if overlap:
        label = "REVIEW"
        cause = "The checked readings assign opposite effects to overlapping operative words."
    else:
        label = "MIXED" if support and contrary else "EXPLICIT" if support else "CONTRARY"
        cause = None
    contexts = {(effects.witness_key(w), tuple(w["supports_operation"])): w
                for reading in (earlier, discovered) for w in reading.get("supporting_context", [])}
    result = {**discovered, "label": label, "witnesses": list(witnesses.values()),
              "supporting_context": list(contexts.values()), "review_cause": cause,
              "reader_reason": cause or typed.VERIFIED_REASONS[label]}
    return result


def read_answer(backend, request):
    reply = backend.generate(request["system"], request["prompt"], request["schema"], MAX_OUTPUT_TOKENS)
    if reply.get("finish") != "stop" or not isinstance(reply.get("text"), str):
        raise models.BackendError("The model did not finish checking the operative cases.")
    return json.loads(reply["text"]), reply.get("usage", {})


def read_with_backend(path, component, backend, first=None, last=None, *, span=None):
    text, passage, source = reader.read_passage(path, first, last, span=span)
    identity = backend.identity()
    spans = verified.provision_spans(passage)
    items = [{"n": i, "text": passage[a:b]} for i, (a, b) in enumerate(spans, 1)]
    function, scope = linked.linked_scope(component)
    context, gaps = effects.source_context(text, passage, source, spans)
    data = {"function": function["function"], "scope": scope, "source": items,
            "governing_source": context, "unresolved_references": gaps}
    inputs = (reader.assess_with_backend(path, component, backend, first, last, span=span),
              verified.read_with_backend(path, component, backend, first, last, span=span))
    index = {"type": "integer", "enum": [item["n"] for item in items]}
    citations = {"type": "array", "items": index, "maxItems": MAX_CITATIONS}
    effect = {"type": "string", "enum": [*linked.EFFECTS, "NEEDS_SOURCE"]}
    proposal_fields = cases.object_fields({"item": index, "claim": cases.text_field(330),
                                           "effect": effect, "citations": citations})
    discovery = {"system": DISCOVER, "prompt": reader.encoded({**data, "search_leads":
                 search_leads(inputs, passage, source, spans)}).decode(), "schema": cases.object_fields({
                     "cases": {"type": "array", "items": proposal_fields, "maxItems": MAX_CASES}})}
    found, discovery_tokens = read_answer(backend, discovery)
    proposals = discover(found, passage, source, spans)
    requests, usage, checks = [discovery], [discovery_tokens], {}
    if proposals:
        hypotheses = {key: {k: value["proposal"][k] for k in ("item", "citations")}
                      for key, value in proposals.items()}
        fields = cases.object_fields({"effect": {"type": "string", "enum": list(linked.RELATIONS)},
                                      "entailed": {"type": "boolean"}, "description": cases.text_field(330),
                                      "citations": citations})
        check = {"system": CHECK, "prompt": reader.encoded({**data, "hypotheses": hypotheses}).decode(),
                 "schema": cases.object_fields(dict.fromkeys(proposals, fields))}
        checks, check_tokens = read_answer(backend, check)
        requests.append(check)
        usage.append(check_tokens)
    reading = select(proposals, checks, items, passage, source, spans)
    reading = reconcile_checked(reading, inputs[-1]["reading"])
    reading["supporting_context"].extend(references.governing_references(passage, source, reading))
    if backend.identity() != identity:
        raise models.BackendError("The model identity changed during the case verification.")
    method = {**inputs[-1]["method"], "reading_protocol": PROTOCOL,
              "script_sha256": reader.sha(Path(__file__).read_bytes()),
              "source_reference_script_sha256": reader.sha(Path(references.__file__).read_bytes()),
              "request_sha256": reader.sha(reader.encoded(requests)),
              "system_prompt_sha256": reader.sha(reader.encoded([request["system"] for request in requests])),
              "lead_requests": [receipt["method"]["request_sha256"] for receipt in inputs]}
    return {"schema": operative.RECEIPT_SCHEMA, "status": "PROVISIONAL_REVIEW_REQUIRED", "component_id": component,
            "component": reader.COMPONENTS[component][1], "source": source, "reading": reading, "method": method,
            "usage": {"lead_readers": [receipt["usage"] for receipt in inputs], "case_verification": usage},
            "reconciliation": {"proposals": proposals, "checks": checks}}
