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
PARTIAL_RANK = """Reduce this portion of a larger source index. Keep the
strongest original passages for concrete corrective outcomes and for express
exclusions, even if the other side of a rule lies in another portion. Keep
nearby governing conditions and distinct affected classes. Prefer operative
clauses over several examples of the same rule. Mark overflow if distinct
material relief or an exclusion cannot be retained for the later joint check.
Use only the supplied original IDs."""


def rank_once(session, component, text, selected, request, *, stage=""):
    candidates = sorted(set().union(*selected.values()))
    identifiers = {interval: number for number, interval in enumerate(candidates, 1)}
    offered = {key: sorted(identifiers[interval] for interval in selected[key]) for key in ROLES}
    form = schema({
        **{key: {"type": "array", "items": {"type": "integer", "enum": offered[key]}, "maxItems": 4}
           if offered[key] else {"type": "array", "items": {"type": "integer"}, "maxItems": 0}
           for key in ROLES},
        "overflow": {"type": "boolean"},
    })
    instruction = PARTIAL_RANK if stage else RANK
    payload = request(session, component, text, [], mechanism.USAGE + "\n" + instruction, form,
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

    result = mechanism.ask(session, f"{component}-remedy-index-rank{stage}", payload, data, validate)
    return {key: {candidates[index - 1] for index in result[key]} for key in ROLES}, result["overflow"]


def ranking_groups(text, selected, budget):
    groups = []
    current = set()
    size = 0
    for start, end in sorted(set().union(*selected.values())):
        width = len(text[start:end].encode("utf-8"))
        if width > budget:
            return []
        if current and (size + width > budget or len(current) == 72):
            groups.append(current)
            current, size = set(), 0
        current.add((start, end))
        size += width
    if current:
        groups.append(current)
    return [{role: selected[role].intersection(group) for role in ROLES} for group in groups]


def rank_index(session, component, text, selected, request, budget, row):
    record = row["remedy_index"]
    limit = 2
    for level in range(1, limit + 1):
        groups = ranking_groups(text, selected, budget)
        if not groups:
            return None
        if len(groups) == 1:
            break
        merged = {key: set() for key in ROLES}
        local_spans = []
        for number, group in enumerate(groups, 1):
            ranked, overflow = rank_once(session, component, text, group, request, stage=f"-group-{level}-{number}")
            local_spans.append({key: sorted(ranked[key]) for key in ROLES})
            record["overflow"] |= overflow
            for key in ROLES:
                merged[key].update(ranked[key])
        record.setdefault("ranked_groups", []).append(local_spans)
        if all(merged[key] == selected[key] for key in ROLES):
            return None
        selected = merged
    if len(ranking_groups(text, selected, budget)) != 1:
        return None
    ranked, overflow = rank_once(session, component, text, selected, request)
    record["selection"] = {key: sorted(ranked[key]) for key in ROLES}
    record["overflow"] |= overflow
    return ranked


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


def tighter_view(text, budget, session, component, request, row):
    record = row["remedy_index"]
    limit = min(budget, 5100)
    original = record.get("selection", record)
    selected = {role: set(original[role]) for role in ROLES}
    spans, numbered = decision_view(text, selected, limit)
    if spans or "selection" in record:
        return spans, numbered

    ranked = rank_index(session, component, text, selected, request, limit, row)
    return decision_view(text, ranked, limit) if ranked else ([], {})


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
        if not overflow and len(source_blocks) == 1 and source_units:
            locate_channel_limit(session, component, text, source_blocks, request, source_units, row)
        return [], {}
    spans, numbered = decision_view(text, selected, budget)
    if not spans:
        ranked = rank_index(session, component, text, selected, request, min(9000, budget), row)
        if ranked:
            spans, numbered = decision_view(text, ranked, budget)
        if not spans:
            row["status"] = "EVIDENCE_EXCEEDS_CONTEXT"
    return spans, numbered

def locate_channel_limit(session, component, text, spans, request, numbered, row):
    instruction = """Identify only an express limit on the remedy this actor can
provide through the process described. Search for the specific corrective action
the actor is barred from taking or says it lacks authority to take on a person's
behalf. Another actor or route may still provide redress. Intake of a complaint,
silence, refusal to give advice and ordinary filing conditions do not establish
a limit on a corrective action. Cite the original numbered clauses, including
the actor or channel if needed. Return an empty list if no such wording appears."""
    ids = mechanism.bounded_ids(mechanism.FINDING, len(numbered))["properties"]["source_ids"]
    form = schema({"source_ids": ids})
    payload, data = mechanism.numbered_request(session, component, text, spans, instruction,
                                               form, "Explicit remedy limit within this channel", request, numbered)

    def validate(value):
        value = fields(value, form)
        source_ids(value["source_ids"], len(numbered))
        return value

    result = mechanism.ask(session, f"{component}-remedy-channel-limit", payload, data, validate)
    if result["source_ids"]:
        row["remedy_channel_spans"] = [numbered[index - 1] for index in result["source_ids"]]
        row["status"] = "EVIDENCE_NEEDS_REVIEW"

def matching_exclusions(session, component, text, request, remedy_spans):
    """Search original text specifically for a limit on one verified benefit."""
    block_budget = 4000
    # This second targeted search is bounded independently of the first index.
    if len(text.encode("utf-8")) > 2 * block_budget:
        return []
    instruction = """Find original provisions expressly withholding the same
concrete benefit identified in the remedy clauses. Look for a stated case in
which the entitlement, the provider's duty to grant it, or the remedy itself
is expressly removed. A governing list introduction can carry that effect into
its items. Include both if needed. Keep the actual actor, benefit and affected
case together. Do not nominate general fault disclaimers, limits on a different
benefit, or conditions on how to apply. Return no IDs if absent from this block."""
    found = set()
    for number, span in enumerate(blocks(text, block_budget), 1):
        numbered = units(text, [span], multilingual=True)
        if not numbered:
            continue
        ids = mechanism.bounded_ids(mechanism.FINDING, len(numbered))["properties"]["source_ids"]
        form = schema({"source_ids": ids})
        payload, data = mechanism.numbered_request(session, component, text, [span], instruction, form,
                                                   "Original block examined for a specific remedy limit",
                                                   request, numbered)
        data["original_remedy_clauses"] = [text[start:end] for start, end in remedy_spans]

        def validate(value):
            value = fields(value, form)
            source_ids(value["source_ids"], len(numbered))
            return value

        result = mechanism.ask(session, f"{component}-source-matching-exclusions-{number}", payload, data, validate)
        found.update(numbered[index - 1] for index in result["source_ids"])
    return sorted(found)
