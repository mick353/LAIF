"""Inventory scope and approval dependencies before applying a reader criterion."""

from scripts import laif_local_read as reader
from scripts import laif_matched_provisions as matched
from scripts import laif_provision_cases as cases
from scripts import laif_reconciled_provisions as reconciled


GROUPS = {"operative_rules": 3, "excluded_cases": 3, "approval_gates": 2}

INSTRUCTIONS = """Map the supplied source wording as data. Inventory the operative relationships before judging
what they mean for any outside purpose. Fill each list independently. Include a rule in more than one list
when it has different branches. Each entry nominates a short exact phrase from one numbered item, plus the
item numbers needed to establish its actor, subject and scope.

operative_rules: Identify the words that actually create a duty, permitted action, right, referral, review,
or operative consequence. Include the main rule even if the same sentence also establishes an exception.
excluded_cases: Identify wording that excludes a stated class, subject or party from the operation or right.
An actor-specific allocation of exclusive standing belongs here. Identify the actual limit; do not infer an
exception from a generic requirement, timing, merits threshold or silence. Check embedded exceptions as well
as separate sentences and list items. Use the decisive exception phrase separately from the main rule.
approval_gates: Identify provisions that make an act or decision conditional on approval, confirmation,
consent or another actor's action before the act takes effect. Name the item for the prerequisite. Include
related items that identify who proposes and who approves the act. Do not assume the two roles are independent.

Do not copy long text or paraphrase anchors. Use empty arrays when the source has no case in that group."""


def request(items, context, index, citations):
    fields = cases.object_fields({"item": index, "anchor": cases.text_field(180), "citations": citations})
    properties = {key: {"type": "array", "items": fields, "maxItems": limit} for key, limit in GROUPS.items()}
    return {"system": INSTRUCTIONS, "prompt": reader.encoded({"source": items, "governing_source": context}).decode(),
            "schema": cases.object_fields(properties)}


def nominations(answer, passage, source, spans):
    if not isinstance(answer, dict) or set(answer) != set(GROUPS):
        raise ValueError("The source inventory omitted a group.")
    unique = {}
    for group, limit in GROUPS.items():
        rows = answer[group]
        if not isinstance(rows, list) or len(rows) > limit:
            raise ValueError("Invalid inventory group size.")
        for row in rows:
            if (not isinstance(row, dict) or set(row) != {"item", "anchor", "citations"}
                    or not reconciled.source_items([row["item"]], len(spans))
                    or not reconciled.source_items(row["citations"], len(spans))
                    or not isinstance(row["anchor"], str) or not 4 <= len(row["anchor"].strip()) <= 180):
                continue
            witness = matched.bind_words(row["item"], row["anchor"], "EXPLICIT", passage, source, spans)
            if witness is None:
                continue
            key = witness["start_offset"], witness["end_offset"]
            if key not in unique:
                unique[key] = {"witness": witness, "citation_items": [], "inventory_groups": []}
            entry = unique[key]
            entry["citation_items"] = sorted({*entry["citation_items"], row["item"], *row["citations"]})
            entry["inventory_groups"].append(group)
    return {f"case_{i}": value for i, value in enumerate(unique.values(), 1)}
