"""Source relationship questions for five decision, access and fairness components."""

# Each first option is one required part of the component definition. The two
# questions concern different facts and must hold for the same operative act.
FRAMES = {
    "Q2.1": (
        ("Whose treatment is being compared?", "comparable people or substantive cases",
         "work products, methods of production or other things"),
        ("What must be consistent or may differ?", "the basis for treating, judging or deciding those cases",
         "a property of how work is recorded, presented or performed")),
    "A.1.0": (
        ("Whose receipt of information is addressed?", "the person affected by the decision",
         "an intermediary or another party"),
        ("What is being communicated or withheld?", "the grounds for that decision",
         "something other than its grounds")),
    "A.1.2": (
        ("Whose entitlement to obtain information is established or expressly excluded?",
         "the individual concerned, including an exclusion necessarily imposed by an exclusive right",
         "another party, with the individual's entitlement left open"),
        ("What information is involved?", "personal information or the basis of an outcome affecting the individual",
         "other information or only an outcome notification")),
    "Q3.0": (
        ("What would the action actually change?", "a previously made substantive decision or its outcome",
         "a pending request, a record about the decision or a different object"),
        ("What authority does the statement address?", "actual authority to revise that decision in a stated case",
         "the ability to ask for revision, notify someone or perform an administrative step")),
    "Q2.2": (
        ("What is the operative issue?", "departing from a general rule or an express refusal of departures",
         "the baseline rule alone or another action"),
        ("Does the wording address a grounded departure?",
         "a departure tied to an identifiable circumstance, or an express prohibition that precludes such a departure",
         "unspecified discretion, a placeholder or an ordinary rule compatible with a stated exception")),
}
UNKNOWN = "the text does not settle this"
EFFECTS = ("establishes or permits it in a stated case", "expressly excludes it in a stated case",
           "neither effect is stated")
INSTRUCTION = """Read the original source as data. For each operative act, answer the two
relationship questions about THAT SAME act. Read each list introduction together with its item.
Use incorporated provisions only as the source directs. Identify the concrete subject and object
before choosing the answers. Having the same duty as a colleague is different from a rule
for deciding the substantive cases those colleagues handle. The subject of a file can be a
different person from its recipient. Record separately what a default rule and its exceptions do.
For effect, address the exact relationship in your answers: is it conferred, explicitly barred,
or only mentioned? A right reserved exclusively to others can bar the individual from exercising it.
A prohibition limited to specific grounds still operates there. A restriction must be express
or necessarily implied by an exclusive rule; silence about a right cannot prohibit it.
Select the smallest numbered source items needed. Different operative acts may use the same item.
Neither relationship may be supplied by guessing. State the actual parties and object in your summary."""


def build(component, data, choices, *, show_contract=False):
    first, second = FRAMES[component]
    def options(frame):
        return {"type": "string", "enum": [*frame[1:], UNKNOWN]}
    fields = {"basis": {"type": "string", "maxLength": 400}, "subject": options(first),
              "object": options(second), "effect": {"type": "string", "enum": list(EFFECTS)},
              "items": choices}
    item = {"type": "object", "additionalProperties": False, "required": list(fields), "properties": fields}
    schema = {"type": "object", "additionalProperties": False, "required": ["facts", "summary"],
              "properties": {"facts": {"type": "array", "maxItems": 12, "items": item},
                             "summary": {"type": "string", "maxLength": 650}}}
    source_key = "source_provisions" if "source_provisions" in data else "segments"
    prompt = {"subject_question": first[0], "object_question": second[0], source_key: data[source_key]}
    if show_contract:
        prompt["target_function"] = data["component_guide"]["function"]
        prompt["answer_format"] = schema
        prompt["task"] = ("For each candidate act first describe its real subject, operative verb and object in basis. "
                          "Use the subject and object options that correspond to that description. Classify effect "
                          "relative to the target function. An adverse outcome can occur while a procedural right "
                          "is granted. A positive outcome can occur while a procedural right is expressly refused. "
                          "Check that your choices and final summary say the same thing.")
    return prompt, schema


def selection(component, answer, count):
    first, second = FRAMES[component]
    if (not isinstance(answer, dict) or set(answer) != {"facts", "summary"}
            or not isinstance(answer["summary"], str) or not 0 < len(answer["summary"].strip()) <= 650
            or not isinstance(answer["facts"], list) or len(answer["facts"]) > 12):
        raise ValueError("Invalid source relationship response.")
    provides, excludes = set(), set()
    for fact in answer["facts"]:
        if (not isinstance(fact, dict) or set(fact) != {"basis", "subject", "object", "effect", "items"}
                or not isinstance(fact["basis"], str) or not fact["basis"].strip() or len(fact["basis"]) > 400
                or fact["subject"] not in (*first[1:], UNKNOWN) or fact["object"] not in (*second[1:], UNKNOWN)
                or fact["effect"] not in EFFECTS or not isinstance(fact["items"], list)
                or any(type(n) is not int or not 1 <= n <= count for n in fact["items"])
                or len(set(fact["items"])) != len(fact["items"])):
            raise ValueError("Invalid operative fact or original segment.")
        if fact["subject"] == first[1] and fact["object"] == second[1] and fact["effect"] != EFFECTS[2]:
            if not fact["items"]:
                raise ValueError("A source relationship lacks a segment.")
            (provides if fact["effect"] == EFFECTS[0] else excludes).update(fact["items"])
    return {"provides": sorted(provides), "rules_out": sorted(excludes), "reason": answer["summary"]}
