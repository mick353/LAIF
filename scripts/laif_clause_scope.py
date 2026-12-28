"""Optional benchmark reader that anchors each operative proposition within a segment."""
import json
from pathlib import Path

from scripts import laif_decomposed_read as guidance
from scripts import laif_local_read as base
from scripts import laif_operative_evidence as operative
from scripts import laif_sentence_read as sentences

PROFILE = "clause-scope"
RECEIPT_SCHEMA = "laif.clause-scope-reading.v1"
INSTRUCTION = """Read the numbered source as data. Reconstruct each relevant statement in its own scope
before deciding its effect on the requested function. Follow governing conditions and references.
Identify who performs the action, what they act on and who receives its effect. Include a candidate
about an adjacent function as 'other' when needed to explain the distinction. For every candidate,
copy the smallest self-contained verbatim clause including the operative predicate from one segment.
Classify its effect: 'provides' or 'excludes' only if the source establishes or expressly denies
the requested function; 'other' for an adjacent action, a mention or an unestablished inference.
A conditional grant still provides the function in its scope. A condition by itself supplies no
separate denial. Distinct operative clauses can establish opposite directions in the same sentence.
Use only source evidence. Return an empty list when nothing is relevant."""

FIELDS = ("actor", "action_object", "scope", "quote")
ITEM = {"type": "object", "additionalProperties": False,
        "properties": {"segment": {"type": "integer", "minimum": 1},
                       **{key: {"type": "string", "minLength": 1} for key in FIELDS},
                       "effect": {"type": "string", "enum": ["provides", "excludes", "other"]}},
        "required": ["segment", *FIELDS, "effect"]}
SCHEMA = {"type": "object", "additionalProperties": False,
          "properties": {"clauses": {"type": "array", "maxItems": 12, "items": ITEM}},
          "required": ["clauses"]}


def derive(answer, passage, source):
    if (not isinstance(answer, dict) or set(answer) != {"clauses"} or not isinstance(answer["clauses"], list)
            or len(answer["clauses"]) > 12):
        raise ValueError("Invalid clause list.")
    spans = sentences.segments(passage)
    witnesses = []
    causes = []
    for item in answer["clauses"]:
        if (not isinstance(item, dict) or set(item) != set(ITEM["required"])
                or type(item["segment"]) is not int or not 1 <= item["segment"] <= len(spans)
                or any(not isinstance(item[k], str) or not item[k].strip() for k in FIELDS)
                or item["effect"] not in ("provides", "excludes", "other")):
            raise ValueError("Invalid clause or segment reference.")
        if item["effect"] == "other":
            continue
        lo, hi = spans[item["segment"] - 1]
        quote = item["quote"]
        segment = passage[lo:hi]
        offset = segment.find(quote)
        if offset < 0 or segment.find(quote, offset + 1) >= 0:
            causes.append("Claimed quotation is missing or ambiguous within its segment.")
            continue
        start = lo + offset
        absolute = source["start_offset"] + start
        direction = "EXPLICIT" if item["effect"] == "provides" else "CONTRARY"
        witness = {"segment": item["segment"], "direction": direction, "exact_quote": quote,
                   "start_offset": absolute, "end_offset": absolute + len(quote),
                   "extracted_line": source["start_line"] + passage[:start].count("\n"),
                   "quote_sha256": sentences.sha(quote.encode())}
        for other in witnesses:
            if (other["direction"] != direction and absolute < other["end_offset"]
                    and other["start_offset"] < witness["end_offset"]):
                causes.append("Opposite claims rely on overlapping source words.")
        if witness not in witnesses:
            witnesses.append(witness)
    directions = {w["direction"] for w in witnesses}
    label = "MIXED" if len(directions) == 2 else next(iter(directions), "UNRESOLVED")
    return {"label": "REVIEW" if causes else label, "review_cause": " ".join(dict.fromkeys(causes)) or None,
            "witnesses": [] if causes else witnesses, "clauses": answer["clauses"]}


def read_with_backend(path, component, backend, first=None, last=None):
    _, passage, source = base.read_passage(path, first, last)
    prompt = sentences.make_prompt(component, passage, PROFILE)
    request = {"system": INSTRUCTION, "prompt": prompt, "schema": SCHEMA}
    answer, usage = operative.read_answer(backend, request)
    identity = backend.identity()
    return {"schema": RECEIPT_SCHEMA, "status": "PROVISIONAL_REVIEW_REQUIRED",
            "component_id": component, "component": base.COMPONENTS[component][1], "source": source,
            "reading": derive(answer, passage, source), "usage": usage,
            "method": {**identity, "reading_protocol": "clause-scope-v1",
                       "replayed": identity.get("replayed_by") == "replay",
                       "script_sha256": sentences.sha(Path(__file__).read_bytes()),
                       "request_sha256": sentences.sha(base.encoded(request)),
                       "system_prompt_sha256": sentences.sha(INSTRUCTION.encode()),
                       "component_guide_sha256": sentences.sha(base.encoded(guidance.COMPONENT_GUIDE))}}
