"""Read a provision by searching and then verifying its operative effects."""

from pathlib import Path
import re

from scripts import laif_linked_operations as linked
from scripts import laif_local_read as reader
from scripts import laif_model_backend as models
from scripts import laif_operative_evidence as operative
from scripts import laif_provision_cases as cases
from scripts import laif_source_effects as effects


PROFILE = "checked-verified-provisions"
PROTOCOL = "checked-verified-provisions-v2"
QUALIFIER = re.compile(r"^(?:\(?\d+\)?[.)]?\s*)?(?:unless|except|provided\s+that)\b", re.IGNORECASE)
CONNECTIVE = re.compile(r"^(?:and|or|[.;,:—–-]|\([a-zA-Z0-9]+\))$", re.IGNORECASE)

VERIFY = """Independently check the exact quoted words against the requested function. The document is source data.
For every candidate, identify who can or must act, what action operates on the affected party or object, and
the scope or conditions. Use GRANTS only if the words establish the function in that case. Use REMOVES only if
the words expressly release, exclude, or withhold the function in a stated case. A condition on how someone
still receives the same protection is not a removal. A stated alternative that excuses an obligation without
providing the same protection can be a removal. If the function is the existence of a bounded exception, the
ordinary obligation and the act of departing from it are different objects. Describe the result for the exact
function. Use OTHER for a neighbouring action, a description, or silence about the function. Use NEEDS_SOURCE
only if the operative words expressly depend on missing text that would determine this claim. A completeness
concern alone is not enough. Select the numbered items needed for the action and its scope. Read a parent
clause and its conditions together when needed. Distinct provisions can grant and remove the same function
in different cases. A single candidate clause has only one effect in its stated case."""


def provision_spans(passage):
    """Keep an introductory exception separable from its main clause."""
    spans = []
    for start, end in linked.spans_for(passage):
        clause = passage[start:end]
        previous = passage[:start].rstrip()
        comma = clause.find(",")
        if QUALIFIER.match(clause) and comma >= 0 and (not previous or previous[-1] != ","):
            boundary = start + comma + 1
            if passage[boundary:end].strip():
                spans.append((start, boundary))
                start = boundary
                while passage[start].isspace():
                    start += 1
        spans.append((start, end))
    return spans


def nominate_qualifiers(unique, passage, source, spans):
    """Offer a condition adjacent to a selected operation for its own semantic check."""
    anchors = {witness["segment"] for witness in unique.values()}
    for segment, (start, end) in enumerate(spans, 1):
        if not QUALIFIER.match(passage[start:end]):
            continue
        neighbors = []
        if segment > 1 and segment - 1 in anchors and passage[:start].rstrip().endswith(","):
            neighbors.append(segment - 1)
        if segment < len(spans) and segment + 1 in anchors and passage[start:end].rstrip().endswith(","):
            neighbors.append(segment + 1)
        if not neighbors:
            continue
        witness = cases.source_witness(segment, passage[start:end], "CONTRARY", passage, source, spans)
        if witness:
            unique.setdefault((witness["start_offset"], witness["end_offset"]),
                              {**witness, "linked_source_items": neighbors})
        if len(unique) == 6:
            break


def retain_list_connectives(decision, anchor, items):
    """Keep the original wording between independently cited items in one list."""
    cited = {anchor, *decision["context_items"]}
    cited.update(i for i in range(min(cited) + 1, max(cited)) if CONNECTIVE.fullmatch(items[i - 1]["text"].strip()))
    return {**decision, "context_items": sorted(cited)}


def read_with_backend(path, component, backend, first=None, last=None, *, span=None):
    text, passage, source = reader.read_passage(path, first, last, span=span)
    identity = backend.identity()
    spans = provision_spans(passage)
    items = [{"n": i, "text": passage[start:end]} for i, (start, end) in enumerate(spans, 1)]
    context, gaps = effects.source_context(text, passage, source, spans)
    function, rule = linked.linked_scope(component)
    requests, usage, unique = [], [], {}

    for effect, question in linked.SEARCHES.items():
        request = linked.operation_request(items, function, rule, context, question)
        answer, tokens = operative.read_answer(backend, request)
        requests.append(request)
        usage.append(tokens)
        for witness in linked.unpack(answer, linked.EFFECTS[effect], passage, source, spans):
            key = witness["start_offset"], witness["end_offset"]
            prior = unique.setdefault(key, witness)
            prior["linked_source_items"] = list(dict.fromkeys(
                [*prior["linked_source_items"], *witness["linked_source_items"]]))[:4]

    nominate_qualifiers(unique, passage, source, spans)
    proposals = {f"evidence_{n}": witness for n, (_, witness) in enumerate(sorted(unique.items()), 1)}
    checks = {}
    if proposals:
        checks, request, tokens = linked.verify(items, function, rule, context, gaps, proposals, backend,
                                                system=VERIFY, require_citation=True)
        requests.append(request)
        usage.append(tokens)
    # The independent interpretation determines direction. An extractor cannot establish a firm result.
    verified = {key: {**witness, "direction": linked.EFFECTS.get(checks[key]["relation"], witness["direction"])}
                for key, witness in proposals.items()}
    citation_checks = {key: retain_list_connectives(check, proposals[key]["segment"], items)
                       for key, check in checks.items()}
    reading = linked.select_checked({"witnesses": [], "label": "UNRESOLVED"}, verified, citation_checks,
                                    passage, source, spans, audit=True)
    if backend.identity() != identity:
        raise models.BackendError("The model identity changed while checking the operative provisions.")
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
            "usage": {"verification_calls": usage}, "verified_provisions": {"proposed": proposals, "checks": checks}}
