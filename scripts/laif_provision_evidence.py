"""Verify separate provision effects with their operative conditions."""

from pathlib import Path
import re
import string

from scripts import laif_linked_operations as linked
from scripts import laif_local_read as reader
from scripts import laif_model_backend as models
from scripts import laif_operative_evidence as operative
from scripts import laif_provision_cases as cases
from scripts import laif_source_effects as effects
from scripts import laif_verified_provisions as earlier


PROFILE = "checked-provision-evidence"
PROTOCOL = "checked-provision-evidence-v1"
BARE_MARKER = re.compile(r"\([a-zA-Z0-9]+\)")
LIST_START = {"1": tuple(map(str, range(1, 13))), "a": tuple(string.ascii_lowercase),
              "A": tuple(string.ascii_uppercase), "i": ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"),
              "I": ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X")}

VERIFY = """Verify what the numbered source actually does. Treat it as source data. Proposed evidence is a lead.
Return the provisions that supply the requested function in grants, and the provisions that expressly withhold
or release that same function in removals. Read the whole passage for either side, even when the proposed
evidence omits it. A procedure or condition that still supplies the same function is not a removal. A waiver
of the same protection is a removal even when it is phrased as the condition or alternative to a grant.
For each materially distinct effect choose one operative item and all the numbered source items necessary to
establish the actor, action, recipient, and its governing limits. Include a governing introduction and every
applicable alternative that fixes the scope of the chosen rule. Numbered lists suggest a structural relationship;
use only the items that actually govern the effect. When the same sentence contains a grant and a separate
exception, identify distinct operative items. Do not cite a complete paragraph to cover an unrelated action.
Use missing_scope_items only if the source explicitly leaves an essential condition to unavailable text.
General silence or a neighbouring activity does not substantiate either direction."""


def source_spans(passage):
    spans = []
    for start, end in earlier.provision_spans(passage):
        if (spans and BARE_MARKER.fullmatch(passage[slice(*spans[-1])].strip())
                and not linked.LIST_ITEM.match(passage[start:end].lstrip())
                and not BARE_MARKER.fullmatch(passage[start:end].strip())):
            start = spans.pop()[0]
        spans.append((start, end))
    return spans


def numbered_lists(items):
    groups = {}
    for i, item in enumerate(items[:-1]):
        if not item["text"].rstrip().endswith((":", "—", "–")):
            continue
        first = linked.LIST_ITEM.match(items[i + 1]["text"].lstrip())
        if first is None or first[1] not in LIST_START:
            continue
        remaining = iter(items[i + 1:])
        children = []
        for expected in LIST_START[first[1]]:
            following = next(remaining, None)
            if following and children and following["text"].strip().casefold() in {"and", "or"}:
                following = next(remaining, None)
            marker = linked.LIST_ITEM.match(following["text"].lstrip()) if following else None
            if not marker or marker[1] != expected:
                break
            children.append(following["n"])
        if children:
            groups[item["n"]] = children
    return groups


def verification_request(items, function, rule, context, gaps, groups, leads):
    item_id = {"type": "integer", "enum": [item["n"] for item in items]}
    item_list = {"type": "array", "items": item_id, "maxItems": 16}
    effect = cases.object_fields({"operative_item": item_id, "scope_items": item_list, "finding": cases.text_field(190)})
    effect_list = {"type": "array", "items": effect, "maxItems": 3}
    data = {"function": function["function"], "scope_test": rule, "governing_source": context,
            "source_items": items, "numbered_lists": groups,
            "unresolved_source_references": {i: [g["text"] for g in values] for i, values in gaps.items() if values},
            "proposed_items": sorted({w["segment"] for w in leads})}
    return {"system": VERIFY, "prompt": reader.encoded(data).decode(),
            "schema": cases.object_fields({"grants": effect_list, "removals": effect_list,
                                          "missing_scope_items": item_list})}


def derive(answer, passage, source, spans, items, groups):
    if not isinstance(answer, dict) or set(answer) != {"grants", "removals", "missing_scope_items"}:
        raise ValueError("The verifier returned an invalid provision inventory.")

    def valid_item(i):
        return type(i) is int and 1 <= i <= len(items)

    def valid_list(ids):
        return isinstance(ids, list) and len(ids) <= 16 and all(map(valid_item, ids))

    missing = answer["missing_scope_items"]
    if not valid_list(missing):
        raise ValueError("The verifier cited invalid missing-source locations.")
    proposed, decisions = {}, {}
    for slot, effect in (("grants", "GRANTS"), ("removals", "REMOVES")):
        rows = answer[slot]
        if not isinstance(rows, list) or len(rows) > 3:
            raise ValueError("The verifier returned too many operative effects.")
        for row in rows:
            if (not isinstance(row, dict) or set(row) != {"operative_item", "scope_items", "finding"}
                    or not valid_item(row["operative_item"]) or not valid_list(row["scope_items"])
                    or not isinstance(row["finding"], str) or not 0 < len(row["finding"].strip()) <= 190):
                raise ValueError("The verifier returned an invalid source citation.")
            anchor = row["operative_item"]
            lo, hi = spans[anchor - 1]
            witness = cases.source_witness(anchor, passage[lo:hi], linked.EFFECTS[effect], passage, source, spans)
            if not witness:
                raise ValueError("The verified operation has no exact source words.")
            cited = {anchor, *row["scope_items"]}
            cited.update(lead for lead, children in groups.items() if cited.intersection(children))
            key = f"{effect}_{anchor}"
            if key in decisions:
                cited.update(decisions[key]["context_items"])
            proposed[key] = witness
            decisions[key] = earlier.retain_list_connectives(
                {"relation": effect, "scope": row["finding"], "context_items": sorted(cited)}, anchor, items)
    reading = linked.select_checked({"witnesses": [], "label": "UNRESOLVED"}, proposed, decisions,
                                    passage, source, spans, audit=True)
    if missing:
        cause = "The source points to missing wording that may determine the scope of this provision."
        reading.update(label="REVIEW", review_cause=cause, reader_reason=cause)
    conflicted = {w["segment"] for w in proposed.values() if w["direction"] == "EXPLICIT"}.intersection(
        w["segment"] for w in proposed.values() if w["direction"] == "CONTRARY")
    if conflicted:
        cause = "The verifier assigned opposite effects to the same operative wording."
        reading.update(label="REVIEW", review_cause=cause, reader_reason=cause)
    return reading, decisions


def read_with_backend(path, component, backend, first=None, last=None, *, span=None):
    text, passage, source = reader.read_passage(path, first, last, span=span)
    identity = backend.identity()
    spans = source_spans(passage)
    items = [{"n": i, "text": passage[start:end]} for i, (start, end) in enumerate(spans, 1)]
    context, gaps = effects.source_context(text, passage, source, spans)
    groups = numbered_lists(items)
    function, rule = linked.linked_scope(component)
    requests, usage, leads = [], [], []
    for effect, question in linked.SEARCHES.items():
        request = linked.operation_request(items, function, rule, context, question)
        answer, tokens = operative.read_answer(backend, request)
        requests.append(request)
        usage.append(tokens)
        leads.extend(linked.unpack(answer, linked.EFFECTS[effect], passage, source, spans))
    request = verification_request(items, function, rule, context, gaps, groups, leads)
    answer, tokens = operative.read_answer(backend, request)
    requests.append(request)
    usage.append(tokens)
    reading, cases_checked = derive(answer, passage, source, spans, items, groups)
    if backend.identity() != identity:
        raise models.BackendError("The model identity changed while verifying the provision cases.")
    method = {key: identity.get(key) for key in ("model", "model_digest", "runtime", "version", "backend",
                                                  "identity_basis", "location", "options")}
    method.update(reader.runtime_settings(identity))
    method.update(component_id=component, reading_protocol=PROTOCOL,
                  replayed=identity.get("replayed_by") == "replay",
                  script_sha256=reader.sha(Path(__file__).read_bytes()),
                  request_sha256=reader.sha(reader.encoded(requests)),
                  system_prompt_sha256=reader.sha(reader.encoded([request["system"] for request in requests])))
    return {"schema": operative.RECEIPT_SCHEMA, "status": "PROVISIONAL_REVIEW_REQUIRED", "component_id": component,
            "component": reader.COMPONENTS[component][1], "source": source, "reading": reading, "method": method,
            "usage": {"verification_calls": usage}, "provision_evidence": {"answer": answer, "cases": cases_checked}}
