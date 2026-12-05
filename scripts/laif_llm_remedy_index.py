"""Keep remedy, eligibility and exclusion clauses in a separate source index."""
from __future__ import annotations

from scripts import laif_llm_mechanism_check as mechanism
from scripts.laif_llm_citation_ids import units
from scripts.laif_llm_claim_scope import fields, source_ids
from scripts.laif_llm_evidence_audit import schema
from scripts.laif_llm_passages import blocks, complete_line_context


ROLES = ("outcomes", "exclusions", "scope")
INSTRUCTION = """Index original clauses by their effect on corrective relief.
In outcomes, select clauses that identify a specific substantive remedy or a
route to request it. Include orders that can restore a right, as well as
payments, restoration, replacement, repair or equivalent corrective action.
Skip complaint intake, notification or generic oversight unless the provision
also states what can be corrected. Search separately for express exclusions of
substantive relief. Include a stated exception to only one form of relief even
when other relief remains. In scope, include original protective commitments,
affected classes, failure conditions and headings that govern selected rules.
Source IDs are original citations, not paraphrases. A source unit can serve
more than one role. Several rates, examples or filing details for the same
rule are not separate remedies. Mark overflow only if a distinct material
remedy or exclusion could not be represented. Leave a role empty if that
block does not supply it."""
RANK = """Select a compact working set from this original source index.
Start with a specific corrective outcome linked to a documented failure.
When a restriction removes access to that same kind of relief in a stated
case, keep the positive and opposing provisions together. Prefer the original
condition and operative words over generic summaries. Include eligibility and
scope needed to understand those provisions. If several mechanisms appear,
prefer the one for which the relationships are clearest. Preserve a distinct
alternative if the passages give a separate, substantive corrective outcome.
Do not pair relief under one remedy with a denial of a different remedy.
Mark overflow when an omitted original provision could materially change the
scope of the selected findings. Cite only the original IDs supplied here."""


def rank_index(session, component, text, selected, request, budget, row):
    candidates = sorted(set().union(*selected.values()))
    # A long source may already have more indexed material than a single safe request.
    # Leave that limit explicit rather than quietly dropping any part of the index.
    if sum(len(text[a:b].encode("utf-8")) for a, b in candidates) > budget:
        return None
    identifiers = {interval: number for number, interval in enumerate(candidates, 1)}
    offered = {key: sorted(identifiers[interval] for interval in selected[key]) for key in ROLES}
    form = schema({
        **{key: {"type": "array", "items": {"type": "integer", "enum": offered[key]}, "maxItems": 4}
           if offered[key] else {"type": "array", "items": {"type": "integer"}, "maxItems": 0}
           for key in ROLES},
        "overflow": {"type": "boolean"},
    })
    payload = request(session, component, text, [], mechanism.USAGE + "\n" + RANK, form,
                      scope="Original clauses indexed across all source blocks")
    data = {"roles": offered, "source_units": [{"source_id": number, "text": text[a:b]}
                                               for (a, b), number in identifiers.items()]}

    def validate(value):
        value = fields(value, form)
        if type(value["overflow"]) is not bool:
            raise ValueError("Invalid ranked remedy coverage flag.")
        for key in ROLES:
            source_ids(value[key], len(candidates))
            if set(value[key]).difference(offered[key]):
                raise ValueError("A ranked clause must belong to the offered source role.")
        return value

    result = mechanism.ask(session, f"{component}-remedy-index-rank", payload, data, validate)
    row["remedy_index"]["selection"] = {key: [candidates[index - 1] for index in result[key]] for key in ROLES}
    row["remedy_index"]["overflow"] |= result["overflow"]
    return {key: {candidates[index - 1] for index in result[key]} for key in ROLES}


def decision_view(text, selected, budget):
    anchors = set().union(*selected.values())
    if not anchors:
        return [], {}
    try:
        spans = complete_line_context(text, sorted(anchors), min(budget, 7450))
    except ValueError:
        return [], {}
    numbered = {interval: index for index, interval in enumerate(units(text, spans, multilingual=True), 1)}
    if not set(numbered).issuperset(anchors):
        return [], {}
    return spans, {key: sorted(numbered[interval] for interval in selected[key]) for key in ROLES}


def index(text, budget, session, component, request, row):
    split_budget = min(budget, 4600)
    source_blocks = blocks(text, split_budget)
    selected = {role: set() for role in ROLES}
    overflow = False
    for number, span in enumerate(source_blocks, 1):
        source_units = units(text, [span], multilingual=True)
        ids = mechanism.bounded_ids(mechanism.FINDING, len(source_units))["properties"]["source_ids"]
        form = schema({**{key: ids for key in ROLES}, "overflow": {"type": "boolean"}})
        payload, data = mechanism.numbered_request(
            session, component, text, [span], INSTRUCTION, form,
            f"Original block {number} of {len(source_blocks)}", request, source_units,
        )

        def validate(value):
            value = fields(value, form)
            if type(value["overflow"]) is not bool:
                raise ValueError("Invalid remedy index coverage flag.")
            for key in ROLES:
                source_ids(value[key], len(source_units))
            return value

        result = mechanism.ask(session, f"{component}-remedy-index-{number}", payload, data, validate)
        row["blocks_examined_for_evidence"] += 1
        overflow |= result["overflow"]
        for key in ROLES:
            selected[key].update(source_units[index - 1] for index in result[key])

    row["remedy_index"] = {key: sorted(selected[key]) for key in ROLES}
    row["remedy_index"]["overflow"] = overflow
    anchors = set().union(*selected.values())
    if not anchors:
        row["status"] = "EVIDENCE_EXCEEDS_SELECTION_LIMIT" if overflow else "UNRESOLVED"
        return [], {}
    spans, numbered = decision_view(text, selected, budget)
    if not spans:
        ranked = rank_index(session, component, text, selected, request, min(9000, budget), row)
        if ranked:
            spans, numbered = decision_view(text, ranked, budget)
        if not spans:
            row["status"] = "EVIDENCE_EXCEEDS_CONTEXT"
    return spans, numbered
