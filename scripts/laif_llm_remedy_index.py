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
more than one role. Mark overflow if distinct materially different clauses
could not be included. Leave a role empty if that block does not supply it."""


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
    try:
        spans = complete_line_context(text, sorted(anchors), min(budget, 7000))
    except ValueError:
        row["status"] = "EVIDENCE_EXCEEDS_CONTEXT"
        return [], {}
    if not spans:
        row["status"] = "EVIDENCE_EXCEEDS_CONTEXT"
        return [], {}
    numbered = {interval: index for index, interval in enumerate(units(text, spans, multilingual=True), 1)}
    if any(interval not in numbered for interval in anchors):
        row["status"] = "EVIDENCE_EXCEEDS_CONTEXT"
        return [], {}
    return spans, {key: sorted(numbered[interval] for interval in selected[key]) for key in ROLES}
