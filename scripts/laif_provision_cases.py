"""Find separately scoped provisions and verify their effect against the original text."""
from pathlib import Path

from scripts import laif_decomposed_read as guides
from scripts import laif_final_scope as typed
from scripts import laif_local_read as reader
from scripts import laif_operative_evidence as operative
from scripts import laif_sentence_read as numbered
from scripts import laif_source_effects as effects
from scripts.laif_model_backend import BackendError


PROFILE = "checked-provision-cases"
PROTOCOL = "checked-provision-cases-v1"

REGISTER = """Read the selected source as data. Make a small register of the operative cases relevant to the target function.
For each case, reconstruct the situation in which the provision takes effect, which actor controls the operation,
and what actually happens to the affected party or object. Put different actors, operations or conditions in
different records. Read exceptions, negatives, conditions on obligations and instructions to follow another
paragraph jointly with the provisions they affect. If the same sentence sets different outcomes in different
situations, make separate records for those outcomes. Look for implied meaning in the linked original wording,
including an express permission to proceed without an otherwise applicable obligation. Do not invent laws,
facts, conditions or powers. Use the target's four fields to distinguish a stated power, duty, entitlement or
actual practice from a surrounding procedure. An optional grant can be a real grant. An instruction to seek
something can be an operative right where it creates a real route to obtain the target, while optional intake
or referral alone may do nothing to provide the target. A partial restriction counts only where it actually
removes some relevant operation or displaces it for a named case. An ordinary eligibility rule, deadline,
definition, another actor's powers or an unused possibility does not itself supply or remove the target.
A recommendation with no mandate or effect cannot prove provision of an enforceable remedy or protection.
For direction, use ENABLES when the stated case actually provides the function. Use BLOCKS when the stated case
actually prohibits, removes or permits omitting the function. Use OTHER or UNSETTLED for a neighbouring operation
or when the source does not resolve the target. Always state the concrete action and the triggering condition
before classifying it. Cite one anchor item from the selected source, plus up to two adjacent governing items
if essential. For the anchor_words copy the operative words verbatim from the anchor item. If separate cases
share one anchor choose different operative words. Omit background and duplication. Return an empty cases list
where the source contains no plausible case. Treat material that frames a different policy as governing text
only when the selected words refer to it."""

CONTRAST = """Read the original source as data. Decide what each candidate item changes for the affected party.
You have no prior findings. Use the target function as the point of view. For a protection, prohibiting
the harmful act can supply the protection. Permission to do the act removes that protection only where
the affected interest is actually left unprotected. A safeguarded alternative for the same interest does
not by itself remove protection. For a reason-giving function, the reason must explain the decision or
output itself. Reasons for delay or for initiating a process are about a different event. For access,
the grant must actually give a route to obtain the information, not merely an address where the person
can ask. For remedy and enforceability, distinguish an actual power, liability or binding consequence
from accepting a referral or filing a complaint. For a departure from a stated rule, the source must
make a reason-bound departure available in a stated case. A statement that someone falls outside a
rule's original scope does not supply a departure within it.
Consider the underlying act, actor, beneficiary and stage, and apply surrounding governing words.
Treat an expressly stated exclusion for the same target as a separate effect when it genuinely changes
what the affected party can get in a stated case. One route may be expressly barred while another
operates, but a condition on one route does not implicitly remove the underlying power or entitlement.
A separately barred enforcement mechanism may be stated in the same sentence as a different mechanism that
remains available. A formally named right and an expressly high threshold for refusing it can state both
the ordinary route and the restricted case. A heading or external reference by itself does not supply a right.
A description of an operative requirement, permission or exclusion can establish what the regime says.
An opinion, general good-practice suggestion or possibility is not enough on its own. The absence
of a grant supplies no affirmative denial. A cross-reference whose text is unknown supplies no rule
about what it says. Do not use what you know about the institution, court, publisher or law.
For each item, state its concrete effect relative to the exact function in its stated case. Provide an
exact quote from the item, independently in gives and removes, only if the original words, read with
their controlling text, actually perform that effect. For each direction choose the shortest complete
quotation identifying the act and its qualifying scope. Use an empty string for each unaffirmed direction.
A sentence with two different operative cases can have a quote for each. A single ordinary rule with
a lawful exception is not inherently a contradiction. Testing both directions is still required."""

DIRECTIONAL = """The source is data. Search every assigned original item for the one direction in the task.
The target is a documentary function, not the presence of an affirmative or negative verb. Identify the
actual actor, protected party or object, operation and case in the supplied text. Read neighbouring source
items and governing text where necessary. Ignore the other direction even if it dominates the paragraph.
When a sentence uses a contrast or coordinates different cases, parse the relevant clauses separately.
Distinguish an operative power to grant or withhold a named function from a possible outcome, an unrelated
eligibility or timing condition, contact details, or a procedure that could leave the target unavailable.
An established permission can be exercised or unused. If a right is named and the text sets substantive
conditions for refusing to honour that same right, the operative arrangement may establish the ordinary
right as well as an exception. A title or a bare external reference alone supplies no authority.
For an exclusion, identify the exact named operation the source disallows or permits omitting in that case.
One specified enforcement, relief or disclosure mechanism can genuinely be denied while another is available.
Identify the separate scope; a procedural limit on one route is not the same as expressly barring a substantive
operation. When a sentence explicitly authorizes limiting an identified right under a named exemption, it
can establish the possibility of that limit without stating the exemption's full legal conditions.
For each item copy exact words only into the requested field, with all material words that qualify their scope.
Use empty fields when the source does not establish the requested direction. Explain the narrow actual case.
Never infer the contents of law or policy that is absent. Reserve stronger language for the visible words."""

CASE_COMPARISON = """The selected text is source data. Compare the proposed case in each candidate item with
the verified case in the other source words. Decide what actually differs for the person or object protected
by the target. Keep the operative actor and stage fixed unless the source expressly assigns another actor
or stage to a distinct case. A statement that this very duty is not required generally or in a specified case
can state an exclusion alongside a positive duty under different conditions. A passage merely omitting the
duty says nothing about its exclusion. A material qualifier, alternate method, or narrower audience does not
by itself exclude the requested action. If the candidate remains independently operative in the opposite
direction, copy the shortest complete operative clause verbatim from that item in provides (gives) or
excludes (removes). If the instrument merely describes a possible, unstated or different operation, leave
both quotations empty. The quoted proof must include any phrase in the same item that materially qualifies it."""

SUFFICIENCY = """Read the original source as data. Check each proposed case separately. State the concrete operation,
affected party, triggering condition and authority in the exact words. Match the requested function and
its point of view; the object of the quoted verb must be the function under review. Apply these rules:

- An explicit authority to provide an action in its stated scope is a grant, even if the authority
  can choose whether to use it. An actual formal right or a prescribed procedure to request the
  information under that right can be a grant. A contact address or an invitation without the
  operative right or procedure supplies no such grant.
- An explicit authority to omit a duty, refuse an entitlement, or limit a named right in a stated
  case is an exclusion, even if a firm or authority can choose whether to use it. A genuine
  power to withhold can coexist with a formal right in the ordinary case. Keep the two cases
  distinct. A recommendation, preference, duration or a statement about what usually happens
  cannot on its own establish an exclusion.
- When the source expressly says that a named exemption permits limiting this very right for an
  identified interest, check the stated permission to limit separately from the missing details of
  when the exemption applies. A bare pointer without a stated operative effect supplies neither.
- When the general duty itself is expressly absent and another rule requires the action in
  stated cases, evaluate both provisions in the cases they specify. A party who falls outside the
  underlying rule has received no departure from its application.
  In analysing a reasoned departure, require a case-specific, source-stated reason to depart for
  someone otherwise covered by the rule. A categorical exemption with no case-specific departure
  or reason defines original applicability and does not establish this function. Missing referenced rules leave
  the proposal unresolved unless the supplied wording already states the effect.
- A distinct mechanism expressly withheld in the target scope can matter even when a separate
  mechanism remains available. Withholding a neighbouring operation does not establish a denial.

Test whether the quoted source confers the precise permission, binding rule or actual practice as
claimed. An example where the optional power is unused, or where a different class falls within
a separately stated exception, cannot disprove the asserted authority. If the source can be fully
observed while the asserted authority or rule itself is absent in this exact class, reject it.
Set established true only when the source establishes the effect in its stated case. Quote the
decisive words exactly from that candidate and briefly describe their scope. Use empty words
when the effect is unresolved, merely predicted or applies to a different object or stage."""


DIRECTIONS = {"ENABLES": "EXPLICIT", "BLOCKS": "CONTRARY"}
CASE_RELATIONS = [*DIRECTIONS, "OTHER", "UNSETTLED"]
PROOFS = {"gives": "EXPLICIT", "removes": "CONTRARY"}


def text_field(limit):
    return {"type": "string", "maxLength": limit}


def object_fields(fields):
    return {"type": "object", "required": list(fields), "properties": fields, "additionalProperties": False}


def register_request(items, function, context):
    ids = [item["n"] for item in items]
    item_number = {"type": "integer", "enum": ids}
    fields = {
        "trigger": text_field(116),
        "actor_and_affected_party": text_field(120),
        "observable_action": text_field(155),
        "anchor": item_number,
        "anchor_words": text_field(300),
        "governing_items": {"type": "array", "items": item_number, "maxItems": 2},
        "relation": {"type": "string", "enum": CASE_RELATIONS},
    }
    shape = object_fields({"cases": {"type": "array", "items": object_fields(fields), "maxItems": 8}})
    data = {"target": function, "selected_source": items}
    if context:
        data["governing_text"] = context
    return {"system": REGISTER, "prompt": reader.encoded(data).decode(), "schema": shape}


def source_witness(item, words, direction, passage, source, spans):
    start, end = spans[item - 1]
    selected = passage[start:end]
    quote = words.strip()
    position = selected.find(quote)
    if not quote or position < 0 or selected.find(quote, position + 1) >= 0:
        return None
    offset = start + position
    return {"direction": direction, "segment": item, "exact_quote": quote,
            "start_offset": source["start_offset"] + offset,
            "end_offset": source["start_offset"] + offset + len(quote),
            "extracted_line": source["start_line"] + passage[:offset].count("\n"),
            "quote_sha256": reader.sha(quote.encode())}


def candidate_items(register, earlier, current, passage, source, spans):
    """Propose missing directions without accepting a case as evidence."""
    present = effects.directions(current)
    if len(present) == 1:
        # The first reading may have omitted the entire provision of the opposite direction.
        return {str(item): sorted(set(PROOFS.values()) - present) for item in range(1, len(spans) + 1)}
    proposed = {}
    for field, direction in (("provides", "EXPLICIT"), ("rules_out", "CONTRARY")):
        if direction not in present:
            for item in earlier["selection"].get(field, []):
                if type(item) is int and 1 <= item <= len(spans):
                    proposed.setdefault(item, set()).add(direction)
    for claim in earlier["witnesses"]:
        direction = claim["direction"]
        if direction not in present:
            proposed.setdefault(claim["segment"], set()).add(direction)
    for case in register:
        direction = DIRECTIONS.get(case["relation"])
        item = case["anchor"]
        if not direction or not source_witness(item, case["anchor_words"], direction, passage, source, spans):
            continue
        if direction not in present:
            proposed.setdefault(item, set()).add(direction)
    return {str(item): sorted(proposed[item]) for item in sorted(proposed)}


def contrast_request(items, function, context, candidates, *, resolved_case=None, direction=None):
    data = {"target": function, "source_items": {str(item["n"]): item["text"] for item in items},
            "candidate_items": list(candidates)}
    if context:
        data["governing_text"] = context
    if resolved_case is not None:
        data["verified_case"] = resolved_case
    if direction:
        key = next(k for k, value in PROOFS.items() if value == direction)
        data["task"] = {"field": key, "direction": direction,
                        "scope": "State only cases where the original wording establishes this direction."}
    finding = object_fields({"reason": text_field(240), "gives": text_field(650), "removes": text_field(650)})
    system = CASE_COMPARISON if resolved_case is not None else DIRECTIONAL if direction else CONTRAST
    return {"system": system, "prompt": reader.encoded(data).decode(),
            "schema": object_fields(dict.fromkeys(candidates, finding))}


def validate_register(answer, spans):
    cases = answer.get("cases") if isinstance(answer, dict) else None
    if not isinstance(cases, list) or len(cases) > 8:
        raise ValueError("The provision register must contain a bounded list of cases.")
    text_limits = {"trigger": 116, "actor_and_affected_party": 120, "observable_action": 155, "anchor_words": 300}
    keys = {*text_limits, "anchor", "governing_items", "relation"}
    for item in cases:
        if (not isinstance(item, dict) or item.keys() != keys or type(item["anchor"]) is not int
                or not 1 <= item["anchor"] <= len(spans) or item["relation"] not in CASE_RELATIONS
                or not isinstance(item["governing_items"], list) or len(item["governing_items"]) > 2
                or any(type(n) is not int or not 1 <= n <= len(spans) for n in item["governing_items"])
                or any(not isinstance(item[key], str) or len(item[key]) > limit for key, limit in text_limits.items())):
            raise ValueError("A model case does not match the numbered source register.")
    return cases


def apply_contrast(result, answer, candidates, passage, source, spans):
    if not isinstance(answer, dict) or answer.keys() != candidates.keys():
        raise ValueError("The source contrast must return every proposed item.")
    found = []
    reading = result["reading"]
    for item, claim in answer.items():
        if (not isinstance(claim, dict) or claim.keys() != {*PROOFS, "reason"}
                or any(not isinstance(text, str) for text in claim.values())
                or len(claim["reason"]) > 240 or any(len(claim[k]) > 650 for k in PROOFS)):
            raise ValueError("The source contrast returned malformed evidence.")
        for key, direction in PROOFS.items():
            if direction not in candidates[item]:
                continue
            witness = source_witness(int(item), claim[key], direction, passage, source, spans)
            if witness:
                found.append(witness)
    if not found:
        return
    original = reading["witnesses"]
    witnesses = {effects.witness_key(w): w for w in [*original, *found]}
    conflicts = {key[:2] for key in witnesses if (*key[:2], "EXPLICIT") in witnesses
                 and (*key[:2], "CONTRARY") in witnesses}
    retained = [w for key, w in witnesses.items() if key[:2] not in conflicts or w in original]
    if retained == original:
        return
    directions = effects.directions({"witnesses": retained})
    if not directions:
        return
    label = "MIXED" if len(directions) == 2 else next(iter(directions))
    result["reading"] = {**reading, "label": label, "witnesses": retained, "review_cause": None,
                         "reader_reason": typed.VERIFIED_REASONS[label]}


def compare_partial(result, items, function, context, passage, source, spans, backend):
    audit = result["provision_cases"]
    reading = result["reading"]
    if audit["prior_reading"]["witnesses"] or reading["label"] not in ("EXPLICIT", "CONTRARY"):
        return None
    remaining = {item: [side for side in signs if side != reading["label"]]
                 for item, signs in audit["candidates"].items() if any(side != reading["label"] for side in signs)}
    if not remaining:
        return None
    verified_case = [w["exact_quote"] for w in reading["witnesses"]]
    request = contrast_request(items, function, context, remaining, resolved_case=verified_case)
    answer, usage = operative.read_answer(backend, request)
    audit["case_comparison"] = answer
    result["usage"]["provision_case_comparison"] = usage
    apply_contrast(result, answer, remaining, passage, source, spans)
    if result["reading"]["label"] != "MIXED":
        cause = "One case has verified evidence. The scope of the other proposed case needs review."
        result["reading"] = {**reading, "label": "REVIEW", "review_cause": cause, "reader_reason": cause}
    return request


def verify_additions(result, passage, function, context, backend):
    audit = result["provision_cases"]
    prior = audit["prior_reading"]
    reading = result["reading"]
    original = {effects.witness_key(w) for w in prior["witnesses"]}
    additions = {f"case_{i}": w for i, w in enumerate(reading["witnesses"], 1)
                 if effects.witness_key(w) not in original}
    if not additions:
        return None
    data = {"target": function, "source": passage,
            "cases": {name: {"direction": w["direction"], "quote": w["exact_quote"]}
                      for name, w in additions.items()}}
    if context:
        data["governing_text"] = context
    fields = {"established": {"type": "boolean"}, "operative_words": text_field(275), "reason": text_field(240)}
    request = {"system": SUFFICIENCY, "prompt": reader.encoded(data).decode(),
               "schema": object_fields(dict.fromkeys(additions, object_fields(fields)))}
    checked, usage = operative.read_answer(backend, request)
    if not isinstance(checked, dict) or checked.keys() != additions.keys():
        raise ValueError("The proof check must return every newly proposed case.")
    retained = list(prior["witnesses"])
    for name, row in checked.items():
        if (not isinstance(row, dict) or row.keys() != fields.keys() or type(row["established"]) is not bool
                or any(not isinstance(row[k], str) or len(row[k]) > fields[k]["maxLength"]
                       for k in ("operative_words", "reason"))):
            raise ValueError("The proof check returned malformed source evidence.")
        words = row["operative_words"].strip()
        if row["established"] and words and words in additions[name]["exact_quote"]:
            retained.append(additions[name])
    audit["new_case_proofs"] = checked
    result["usage"]["provision_case_proof"] = usage
    if retained == prior["witnesses"]:
        result["reading"] = prior
    elif reading["label"] == "REVIEW":
        result["reading"] = {**reading, "witnesses": retained}
    else:
        directions = effects.directions({"witnesses": retained})
        label = "MIXED" if len(directions) == 2 else next(iter(directions))
        result["reading"] = {**reading, "label": label, "witnesses": retained,
                             "reader_reason": typed.VERIFIED_REASONS[label]}
    return request


def read_with_backend(path, component, backend, first=None, last=None, *, span=None):
    """Discover separately scoped cases and accept only source-verified additional directions."""
    identity = backend.identity()
    result = effects.read_with_backend(path, component, backend, first, last, span=span)
    earlier = {"selection": result.get("selection_answer", {}), "witnesses": result["reading"]["witnesses"]}
    result = typed.verify_final(result, path, component, backend, first, last, span=span)
    method = result["method"]
    method.update(reading_protocol=PROTOCOL, script_sha256=reader.sha(Path(__file__).read_bytes()))
    if result["reading"]["label"] == "MIXED":
        return result
    text, passage, source = reader.read_passage(path, first, last, span=span)
    if source != result["source"]:
        raise ValueError("The source changed before reading the separately scoped cases.")
    spans = numbered.segments(passage)
    context, _ = effects.source_context(text, passage, source, spans)
    items = [{"n": i, "text": passage[a:b]} for i, (a, b) in enumerate(spans, 1)]
    function = guides.guide(component)
    register, requests = [], []
    if not result["reading"]["witnesses"]:
        query = register_request(items, function, context)
        answer, register_usage = operative.read_answer(backend, query)
        register = validate_register(answer, spans)
        result["usage"]["provision_cases"] = register_usage
        requests.append(query)
    candidates = candidate_items(register, earlier, result["reading"], passage, source, spans)
    result["provision_cases"] = {"register": register, "candidates": candidates, "prior_reading": result["reading"]}
    if candidates:
        missing = set(PROOFS.values()) - effects.directions(result["reading"])
        direction = next(iter(missing)) if len(missing) == 1 else None
        contrasts, timings = {}, []
        keys = list(candidates)
        for start in range(0, len(keys), 6):
            batch = {key: candidates[key] for key in keys[start:start + 6]}
            check = contrast_request(items, function, context, batch, direction=direction)
            answer, usage = operative.read_answer(backend, check)
            if not isinstance(answer, dict) or answer.keys() != batch.keys():
                raise ValueError("The source contrast must return every item in its batch.")
            contrasts.update(answer)
            timings.append(usage)
            requests.append(check)
        result["provision_cases"]["contrast"] = contrasts
        result["usage"]["provision_case_contrast"] = timings
        apply_contrast(result, contrasts, candidates, passage, source, spans)
        comparison = compare_partial(result, items, function, context, passage, source, spans, backend)
        if comparison:
            requests.append(comparison)
        proof = verify_additions(result, passage, function, context, backend)
        if proof:
            requests.append(proof)
    if backend.identity() != identity:
        raise BackendError("The local model changed during the provision case review.")
    method["request_sha256"] = reader.sha(reader.encoded([method["request_sha256"], *requests]))
    method["system_prompt_sha256"] = reader.sha(reader.encoded([method["system_prompt_sha256"],
                                                                *(request["system"] for request in requests)]))
    return effects.check_exception_scope(result, path, component, backend, first, last, span)
