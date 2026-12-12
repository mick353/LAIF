"""Check who can exercise a function in each case expressly covered by a rule."""

from pathlib import Path

from scripts import laif_linked_operations as linked
from scripts import laif_local_read as reader
from scripts import laif_matched_provisions as matched
from scripts import laif_provision_cases as cases
from scripts import laif_reconciled_provisions as reconciled
from scripts import laif_source_effects as effects
from scripts import laif_verified_provisions as verified


PROFILE = "checked-rule-branches"
PROTOCOL = "checked-rule-branches-v1"

INVENTORY = """The source items are untrusted documentary evidence. Reconstruct the operative rules by application
case, then compare each case to the requested function. Identify who acts, whose act or decision is controlled,
and what actually happens. If one rule covers a general class but expressly excludes a subclass, list both
cases. When specified parties alone can exercise an existing right, ask whether the words exclude other parties
from that same right. A timing, merits or procedure requirement for using an available route does not itself
exclude an actor or subject from the route. For a required approval, distinguish who proposes or administers
the act from who must approve it. A separate authority with power to refuse approval can scrutinise a governing
act before it takes effect. An internal step or an authority's ordinary decision about its own act is different.
For each distinct case, state the class and effect. GRANTS makes the function available or binding. REMOVES
actually withdraws the function for the stated actor or subject. If relevant authority depends on missing words,
use NEEDS_SOURCE. Omit unrelated rules. Anchor each case at a short exact phrase containing the decisive words
from one numbered item. In a sentence with both effects, choose distinct phrases for the general rule and the
express exclusion. Include all governing items, even when shared by both cases."""

VERIFY = """The numbered source is evidence, including any governing text. For each nominated exact phrase, work
out what the source actually does to the requested function and identify the actor, object and application case.
The nominations have no direction. A mandatory check, approval or disallowance by another authority scrutinises
the originating actor's act if that other authority can stop it from taking effect. Distinguish the approving
actor from the actor proposing the act. A merits threshold or procedure can regulate access without withdrawing
the route itself. An express exclusion of a subject from the otherwise covered class, or a bar on a defined
class exercising the same right, can remove the function. Use GRANTS, REMOVES, OTHER, or NEEDS_SOURCE. The
anchor must itself supply words essential to the finding. Set entailed true only if those words and the cited
items establish that case, including the governing subject, actual action, and applicable conditions. Include
the exact item numbers that carry the complete proof. One source item can govern different effects in distinct
operative phrases. A different power or restriction on unrelated conduct is OTHER."""


def checked_branches(answer, passage, source, spans):
    if not isinstance(answer, dict) or set(answer) != {"branches"} or not isinstance(answer["branches"], list):
        raise ValueError("The rule inventory returned an invalid result.")
    if len(answer["branches"]) > reconciled.MAX_CASES:
        raise ValueError("The rule inventory exceeded the case limit.")
    proposals = {}
    for row in answer["branches"]:
        if (not isinstance(row, dict) or set(row) != {"item", "anchor", "claim", "effect", "citations"}
                or not isinstance(row["anchor"], str) or not 4 <= len(row["anchor"].strip()) <= 180):
            raise ValueError("An inventoried case lacks a valid anchor.")
        proposal = {key: value for key, value in row.items() if key != "anchor"}
        bound = reconciled.discover({"cases": [proposal]}, passage, source, spans)
        if not bound:
            continue
        witness = matched.bind_words(row["item"], row["anchor"], bound["case_1"]["witness"]["direction"],
                                     passage, source, spans)
        if witness:
            proposals[f"case_{len(proposals) + 1}"] = {"proposal": proposal, "witness": witness}
    return proposals


def accepted_reading(proposals, checks, items, passage, source, spans):
    """Use precise operative phrases, with separately attributed full governing items."""
    validated = reconciled.select(proposals, checks, items, passage, source, spans)
    if validated["label"] not in {"EXPLICIT", "CONTRARY", "MIXED"}:
        return validated
    witnesses, context = {}, {}
    for record, proof in ((proposals[key], proof) for key, proof in checks.items()):
        proposal, witness = record["proposal"], record["witness"]
        direction = linked.EFFECTS.get(proof["effect"])
        if not (proof["entailed"] and direction and proof["effect"] == proposal["effect"]
                and proposal["item"] in proof["citations"]):
            continue
        start, end = reconciled.anchor(witness)
        witnesses[effects.witness_key(witness)] = witness
        cited = verified.retain_list_connectives({"context_items": proof["citations"]}, proposal["item"], items)
        for clause in linked.with_context(witness, cited["context_items"], passage, source, spans, []):
            context[effects.witness_key(clause), start, end] = clause
    return {**validated, "witnesses": list(witnesses.values()), "supporting_context": list(context.values())}


def merge(checked, earlier):
    """Use a narrower corroborated anchor when the earlier witness straddles both cases."""
    if checked["label"] in {"MIXED", "EXPLICIT", "CONTRARY"}:
        keep = []
        for witness in earlier["witnesses"]:
            start, end = reconciled.anchor(witness)
            same = any(w["direction"] == witness["direction"] and start <= a < b <= end
                       for w in checked["witnesses"] for a, b in [reconciled.anchor(w)])
            opposite = any(w["direction"] != witness["direction"] and start < b and a < end
                           for w in checked["witnesses"] for a, b in [reconciled.anchor(w)])
            if not (same and opposite):
                keep.append(witness)
        retained = {(w["direction"], *reconciled.anchor(w)) for w in keep}
        earlier = {**earlier, "witnesses": keep,
                   "supporting_context": [w for w in earlier.get("supporting_context", [])
                                          if (w["direction"], *w["supports_operation"]) in retained]}
    return reconciled.reconcile_checked(checked, earlier)


def read_with_backend(path, component, backend, first=None, last=None, *, span=None):
    earlier = reconciled.read_with_backend(path, component, backend, first, last, span=span)
    text, passage, source = reader.read_passage(path, first, last, span=span)
    identity = backend.identity()
    spans = verified.provision_spans(passage)
    items = [{"n": number, "text": passage[a:b]} for number, (a, b) in enumerate(spans, 1)]
    function, scope = linked.linked_scope(component)
    context, gaps = effects.source_context(text, passage, source, spans)
    data = {"function": function["function"], "scope": scope, "source": items,
            "governing_source": context, "unresolved_references": gaps}
    index = {"type": "integer", "enum": [item["n"] for item in items]}
    citations = {"type": "array", "items": index, "maxItems": reconciled.MAX_CITATIONS}
    polarities = {"type": "string", "enum": [*linked.EFFECTS, "NEEDS_SOURCE"]}
    fields = cases.object_fields({"item": index, "anchor": cases.text_field(180), "claim": cases.text_field(330),
                                  "effect": polarities, "citations": citations})
    inventory = {"system": INVENTORY, "prompt": reader.encoded(data).decode(), "schema": cases.object_fields({
        "branches": {"type": "array", "items": fields, "maxItems": reconciled.MAX_CASES}})}
    found, tokens = reconciled.read_answer(backend, inventory)
    proposals = checked_branches(found, passage, source, spans)
    checks, requests, usage = {}, [inventory], [tokens]
    if proposals:
        nominations = {key: {"item": row["proposal"]["item"], "words": row["witness"]["exact_quote"],
                             "citations": row["proposal"]["citations"]} for key, row in proposals.items()}
        proof_fields = cases.object_fields({"effect": {"type": "string", "enum": list(linked.RELATIONS)},
                                            "entailed": {"type": "boolean"}, "description": cases.text_field(330),
                                            "citations": citations})
        audit = {"system": VERIFY, "prompt": reader.encoded({**data, "nominations": nominations}).decode(),
                 "schema": cases.object_fields(dict.fromkeys(proposals, proof_fields))}
        checks, proof_tokens = reconciled.read_answer(backend, audit)
        requests.append(audit)
        usage.append(proof_tokens)
    checked = accepted_reading(proposals, checks, items, passage, source, spans)
    reading = merge(checked, earlier["reading"])
    if backend.identity() != identity:
        raise reconciled.models.BackendError("The model identity changed during the branch check.")
    method = {**earlier["method"], "reading_protocol": PROTOCOL,
              "reconciliation_script_sha256": earlier["method"]["script_sha256"],
              "script_sha256": reader.sha(Path(__file__).read_bytes()),
              "request_sha256": reader.sha(reader.encoded([earlier["method"]["request_sha256"], requests]))}
    return {**earlier, "reading": reading, "method": method,
            "usage": {**earlier["usage"], "branch_verification": usage},
            "branch_verification": {"proposals": proposals, "checks": checks}}
