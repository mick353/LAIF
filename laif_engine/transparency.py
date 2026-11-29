"""Read what a transparency provision requires its subject to communicate."""
import re

EXPLANATION = "explanations of decisions or outputs"
UNCERTAINTY = "uncertainty and limitations"
ACCESS = "access for affected people"

PERSON = (r"(?:affected (?:people|parties|persons?|individuals?)|people affected|"
          r"you|consumers?|complainants?|applicants?|claimants?|recipients?|residents?|users?|individuals?|patients?|"
          r"interested persons?|persons?|interested part(?:y|ies)|customers?|famil(?:y|ies)|(?:those|anyone|someone) (?:affected|whose))")
REASONS = r"(?:reasons?|explanations?|(?:written |meaningful )?account|statement of (?:grounds|reasons)|grounds|justification)"
DECISION = r"(?:decisions?|determinations?|outcomes?|rulings?|outputs?|predictions?|claims?|applications?|refusals?|denials?|orders?|results?|adverse actions?|exemptions?)"
DELIVERY = (r"(?:give|provide|send|supply|furnish|issue|deliver|communicate|disclose|"
            r"explain|state|tell|inform|say|show|identify|specify|describe|include|contain|"
            r"set (?:out|forth)|lay out|indicate|notify|make available|write to|withhold|conceal)")
DUTY = re.compile(
    r"\b(?P<force>must not(?!\s+only\b)|shall not(?!\s+only\b)|must never|shall never|may not|need not|(?:is|are) not (?:obliged|required|obligated) to|"
    r"must|shall|(?:is|are) (?:required|obliged|obligated|bound) to|(?:has|have) to|"
    r"will|should|could|may|ought to)(?:,\s*(?:on|at|for|within|subject to|in|upon)\b[^,;]{1,100},)?\s+(?:not only |also |always |promptly |clearly |prominently |expressly |specifically )?", re.I)
DELIVERY_HEAD = re.compile(rf"^{DELIVERY}\b", re.I)
RECEIPT_HEAD = re.compile(r"^(?:be able to (?:request and )?|be (?:given|provided with|sent)|"
                          r"receive|obtain|get|have access to)\b", re.I)
REASON = re.compile(rf"\b{REASONS}\b", re.I)
OUTCOME = re.compile(rf"\b{DECISION}\b", re.I)
RECIPIENT = re.compile(rf"\b{PERSON}\b", re.I)
WHY = re.compile(r"\b(?:why\b.{0,70}\b(?:appl(?:y|ies)|refus\w*|deni\w*|grant\w*|reject\w*|approv\w*|decid\w*|select\w*)|"
                 r"how\b.{0,60}\b(?:reach\w*|arriv\w* at|decid\w*|made|determined))\b", re.I)
VARIABILITY = re.compile(r"\b(?:uncertain\w*|confidence|how (?:sure|certain|reliable)|margin of error|range of (?:plausible|possible) (?:outcomes|values))\b", re.I)
LIMITATION = re.compile(r"\b(?:limitations?|limits?|errors?|accuracy|leaves? out|cannot (?:account for|take into account)|"
                        r"(?:missing|omitted) (?:data|factors)|could be wrong)\b", re.I)
ENTITLEMENT = re.compile(rf"\b(?:{PERSON}|anyone|someone|those)(?:\s+(?:whose|who|against whom|affected by)\s+"
                         r"(?:[\w'-]+\s+){0,8}?[\w'-]+)?\s+"
                         r"(?P<force>(?:is|are|shall be|must be) (?:not )?entitled to|(?:has|have) (?:no|a|the) right to)\s+"
                         r"(?:(?:request|obtain|receive|get|access|ask for)\s+)?"
                         rf"(?:(?:a|an|the|their|written|copy|of|statement|brief|specific)\s+){{0,5}}{REASONS}\b", re.I)
NOTICE_CONTENT = re.compile(
    r"\b(?:notices?|letters?|(?:written )?decisions?|rulings?|statements? of reasons)\b"
    r"(?:(?!\b(?:could|should|may|need not|must not|shall not|if|whether|and the)\b)[^.;]){0,70}?"
    r"(?:shall|must|(?:is|are) required to)\s+(?:also\s+)?"
    r"(?:include|contain|specify|set out|state|be accompanied by)\b", re.I)
CASE_GROUNDS = re.compile(
    r"\b(?:specific (?:reasons?|grounds?)|(?:reasons?|grounds?|basis)\s+(?:therefor|for|of|on which)|"
    r"why\b[^.;]{0,42}\b(?:denied|refused|rejected|determined|exemption applies)|"
    r"(?:elements?|requirements?|conditions?|criteria) (?:not (?:met|satisfied)|which (?:were|are) not met))\b", re.I)
OWES = re.compile(rf"\b(?:owes?|owe)\s+(?:(?:each|every|the|an?|any)\s+)?{PERSON}\b"
                  rf"(?:(?!\b(?:but|while|whether)\b)[^;,.]){{0,60}}\b{REASONS}\b", re.I)
PASSIVE = re.compile(rf"^(?P<item>(?:(?:written|the|a|an|specific|clear|individual|statement of)\s+)*"
                     rf"{REASONS}\b[^;,.]{{0,80}}?)\s+(?:must|shall)\s+(?P<no>not )?be "
                     r"(?:given|provided|sent|supplied|furnished|made available|communicated)\b", re.I)
# The complement of a documentary or instructional duty can name an action
# without assigning it. Stop before a new relative clause or purpose changes
# the object being delivered (a course, a log, a tally, etc.).
INDIRECT_OBJECT = re.compile(
    r"\b(?:syllab\w*|training|refresher|brochure|slide deck|manual|course|handbook|lesson|"
    r"agenda|leaflet|template|request log|statistics (?:on|about|of)|tally|survey)\b", re.I)
EMBEDDED = re.compile(r"\b(?:whether|statistics on|a list of requests|a count of|the number of|"
                      r"how often|how many|the importance of|statistics about|the process for|the procedure for|"
                      r"(?:the )?(?:timetable|deadline|cost|budget) for|that (?:no|nobody|no one)\b|"
                      r"how to|how (?:staff|personnel|trainees) (?:should|could|can))\b", re.I)
NEW_PREDICATE = re.compile(r"(?:,\s*(?:but|whereas|while|although)\b|\b(?:but|whereas)\b|"
                           r"\s+and\s+(?=(?:an? |the )?[\w'-]+ (?:must|shall|may|is required to)\b))", re.I)
EMBEDDED_SUBJECT = re.compile(r"\b(?:asks?(?: that)?|request(?:s|ed)? that|proposal|propose[sd]?|"
                              r"recommends?|consider(?:s|ed)?|whether|if|assuming|suppos(?:e|ing)|"
                              r"would|could)\b[^,;:]*$", re.I)

# A duty to furnish an account can be framed as a required, demonstrable
# capability. A general ability to generate text does not impose that duty.
ACCOUNT_CAPABILITY = re.compile(
    r"^be able to (?:demonstrate,\s*(?:on|upon) request (?:by|from) [^,;]{1,65},\s*"
    r"that (?:the |its |their )?(?:system|service|operator) can )?"
    r"(?:produce|give|provide|supply)(?:,\s*(?:on|upon) request,)?\s+"
    r"(?:a|an|the) (?:(?:meaningful|comprehensible|understandable|written|clear) )?"
    rf"(?:account|explanation)\s+(?:of (?:the )?(?:basis|grounds|reasons?)\b[^.;]{{0,50}}?\b|"
    rf"for (?:(?:each|any|the|every|an?) )?){DECISION}\b", re.I)
REQUESTER = re.compile(
    rf"\b(?:on|upon) request (?:by|from) (?:(?:an?|the) [\w-]+ or )?"
    rf"(?:(?:the|an?|any|each) )?{PERSON}\b", re.I)
FAITHFUL_ACCOUNT = re.compile(r"^(?:(?:accurately|faithfully|reliably) )?(?:reflect|represent|describe) "
                              rf"(?:the )?(?:(?:actual|true|underlying) )?(?:basis|grounds) (?:of|for) "
                              rf"(?:(?:the|each|that|this|its|an?) )?{DECISION}\b", re.I)


def _reading(label, negative=False, weak=False):
    action = {
        EXPLANATION: "giving an account of how a decision was reached",
        UNCERTAINTY: "communicating uncertainty and limitations",
        ACCESS: "giving affected people access to reasons",
    }[label]
    if negative:
        return "CONTRARY_REQUIREMENT", f"The passage removes or prohibits the duty of {action}."
    if weak:
        return "QUALIFIED_MENTION", f"The passage describes {action} in discretionary or advisory terms."
    return "EXPLICIT_REQUIREMENT", f"The operative wording requires or grants {action}."


def read_relation(component, text):
    """Return a local reading, or None when no operative relationship was parsed."""
    if component == EXPLANATION:
        notice = NOTICE_CONTENT.search(text)
        if (notice and CASE_GROUNDS.search(text[notice.end():]) and not INDIRECT_OBJECT.search(text)
                and not EMBEDDED.search(text[notice.end():])
                and not EMBEDDED_SUBJECT.search(text[:notice.start()])
                and not re.search(r"\b(?:if adopted|could|need not|is optional)\b", text[notice.end():], re.I)):
            return "EXPLICIT_REQUIREMENT", "The required contents include decision-specific grounds. Check the exceptions in the passage."
        entitlement = ENTITLEMENT.search(text)
        if (entitlement and OUTCOME.search(text) and not EMBEDDED_SUBJECT.search(text[:entitlement.start()])
                and not re.search(r"\b(?:no|not|request|ask)\b", entitlement.group(), re.I)):
            return "EXPLICIT_REQUIREMENT", "The affected person's stated entitlement covers the reasons for this decision."
    if component == ACCESS:
        barred = re.search(rf"\b{PERSON}\b(?:\s+[\w'-]+){{0,6}}\s+(?:is|are) prohibited from "
                           rf"(?:seeing|obtaining|receiving|accessing)\s+(?:the |that |their |a )?{REASONS}\b", text, re.I)
        if barred and not EMBEDDED_SUBJECT.search(text[:barred.start()]):
            return "CONTRARY_REQUIREMENT", "The provision bars the affected person from obtaining reasons."
        entitlement = ENTITLEMENT.search(text) or OWES.search(text)
        if entitlement and not EMBEDDED_SUBJECT.search(text[:entitlement.start()]):
            if re.search(r"\b(?:right|entitled) to (?:ask for|request)\b", entitlement.group(), re.I):
                return "QUALIFIED_MENTION", "The person can ask for reasons. Check whether the service must supply them."
            words = entitlement.group().lower().split()
            return _reading(component, negative="no" in words or "not" in words)
    passive = PASSIVE.match(text.lstrip())
    if passive and ((component == ACCESS and RECIPIENT.search(text[passive.end():]))
                    or (component == EXPLANATION and OUTCOME.search(passive["item"]))):
        return _reading(component, negative=bool(passive["no"]))

    duty = DUTY.search(text)
    if not duty:
        return None
    subject = text[:duty.start()]
    promise = duty["force"].lower() == "will"
    if promise and (not re.search(r"\b(?:we|our (?:office|service|team)|the (?:service|office))\s*$", subject, re.I)
                    or re.search(r"\b(?:hope|plan|aim|expect|assume|predict|intend|anticipate)\w*\b", subject, re.I)):
        return None
    if EMBEDDED_SUBJECT.search(subject):
        return None
    predicate = NEW_PREDICATE.split(text[duty.end():], maxsplit=1)[0]
    modal = duty["force"].lower()
    if modal in {"must", "shall", "is required to", "are required to"}:
        if component == EXPLANATION and re.search(r"\b(?:account|explanation)\s*$", subject, re.I) and FAITHFUL_ACCOUNT.match(predicate):
            return "EXPLICIT_REQUIREMENT", "The explanation must describe the actual basis of the output or decision."
        capability = ACCOUNT_CAPABILITY.match(predicate)
        if capability:
            if component == EXPLANATION:
                return "EXPLICIT_REQUIREMENT", "The subject must be able to produce an account tied to the output or decision."
            if component == ACCESS and REQUESTER.search(capability.group()):
                return "EXPLICIT_REQUIREMENT", "An affected person's request triggers the duty to demonstrate the ability to account for the output."
            if (component == UNCERTAINTY and re.match(r"(?:\s+(?:was|were|is|are) (?:generated|made|reached))?"
                                                       r"\s*,?\s*(?:including|setting out|stating)\b", predicate[capability.end():], re.I)
                    and VARIABILITY.search(predicate) and LIMITATION.search(predicate)):
                return "EXPLICIT_REQUIREMENT", "The required account includes the uncertainty and limitations attached to the output."
    receives = RECEIPT_HEAD.match(predicate)
    delivers = DELIVERY_HEAD.match(predicate)
    if not delivers and not receives:
        return None
    # "Disclose the limitations ... after completing training" still imposes a
    # service obligation. Only inspect the object prior to a trailing adjunct.
    obj = re.split(r"\s+(?:after|before|during|instead of|rather than)\s+", predicate, maxsplit=1, flags=re.I)[0]
    if EMBEDDED.search(obj) or INDIRECT_OBJECT.search(obj):
        return None
    reason = REASON.search(obj)
    explains_prior = bool(re.search(r"\b(?:if|when|where|whenever)\s+(?:we|the (?:office|service))\s+"
                                    r"(?:refuse|deny|grant|reject|approve|close)\b[^,;]{0,50},", subject, re.I)
                          and re.match(r"(?:tell|inform|notify)\s+you\s+(?:in writing\s+)?why\b", obj, re.I))
    names_reasons = bool(re.match(r"(?:give|provide|send|tell)\s+you\s+(?:our |the |written )?reasons?\b", obj, re.I)
                         and OUTCOME.search(subject))
    if component == EXPLANATION:
        case_named = OUTCOME.search(obj) or re.search(rf"\b{DECISION}(?: notice| letter)?\s*$", subject, re.I)
        if not (explains_prior or names_reasons or delivers and case_named and (reason or WHY.search(obj) or re.match(
                rf"explain\s+(?:(?:each|every|any|that|this|the|their|its|an?|our|automated|"
                rf"individual|actual|placement|admission|eligibility|final|live|basis of|outcome of)\s+){{0,6}}{DECISION}\b", obj, re.I)
                or (obj.lower().startswith("write to ") and re.search(r"\bto explain\b", obj, re.I)))):
            return None
    elif component == UNCERTAINTY:
        if not (delivers and VARIABILITY.search(obj) and LIMITATION.search(obj)):
            return None
    else:
        # An affected person may be the topic of a report sent to an auditor.
        # Require delivery to the person, a direct indirect object, or the
        # person's own receipt before counting this as access.
        if receives:
            recipient = RECIPIENT.search(subject.rsplit(",", 1)[-1])
        else:
            recipient = re.search(rf"\b(?:to|for|give|send|supply|provide|tell|inform|furnish|notify)\s+"
                                  rf"(?:(?:each|every|an?|the|that|any|all)\s+){{0,2}}{PERSON}\b", obj, re.I)
        # With a leading request condition, "send that person a copy" refers
        # only to the reasons named in that same contiguous condition.
        requested_reasons = bool(re.search(r"\b(?:if|when|whenever|once|upon)\b", subject, re.I)
                                 and RECIPIENT.search(subject) and REASON.search(subject)
                                 and re.search(r"\b(?:ask|request)\w*\b", subject, re.I)
                                 and re.match(r"(?:send|give|provide|supply)\b.+\b(?:copy|reasons)\b", obj, re.I))
        if not (recipient and reason or requested_reasons or explains_prior):
            return None
    if re.search(r"\b(?:no|neither)\s+(?:(?:written|specific)\s+)?(?:reasons?|explanations?|account|grounds)\b", obj, re.I):
        return "CONTEXT_REVIEW_REQUIRED", "Check the scope of the negative wording attached to the reasons."
    if re.match(r"(?:withhold|conceal)\b", obj, re.I):
        if modal not in {"must", "shall", "is required to", "are required to"}:
            return "QUALIFIED_MENTION", "Check whether the service must release or may withhold the information."
        return "CONTRARY_REQUIREMENT", "The operative wording requires the service to withhold the information."
    if promise:
        return "EXPLICIT_REQUIREMENT", "The service expressly undertakes this action. Check whom the commitment covers and whether it is enforceable."
    if modal in {"must not", "shall not", "must never", "shall never"} and re.search(r"\b(?:until|unless|except|before)\b", predicate, re.I):
        return "CONTEXT_REVIEW_REQUIRED", "A qualification limits when the service may communicate the information. Check the full condition."
    return _reading(component, negative=modal.endswith(("not", "never")) or "not required" in modal or "not obliged" in modal or "not obligated" in modal,
                    weak=modal in {"may", "could", "should", "ought to"})


def read_linked_relation(criterion, component, text):
    """Bind a required notice for the affected person to what that same notice contains."""
    if criterion != "A.1" or component != ACCESS:
        return None
    first, separator, second = text.partition(". ")
    if not separator or not (re.search(r"\bnotice\b", first, re.I) and RECIPIENT.search(first)):
        return None
    recipient = re.search(rf"\b(?:to|give|send|provide)\s+(?:(?:the|an?|each|any|every)\s+)?{PERSON}\b", first, re.I)
    about_denial = re.search(rf"\bdenial\b[^.;]{{0,100}}\b(?:application|petition|request)\b[^.;]{{0,40}}\bof (?:an? |the )?{PERSON}\b", first, re.I)
    if not (recipient or about_denial):
        return None
    if not re.search(r"\b(?:notice (?:must|shall) be (?:given|sent)|(?:must|shall)(?:, [^,;]{1,55},)? "
                     r"(?:send|give|provide|issue)\b.{0,95}\bnotice)\b", first, re.I):
        return None
    content = re.search(r"\b(?:the|that|this|such) notice (?:must|shall) "
                        r"(?:include|contain|set out|be accompanied by)\b[^.;]{0,70}\b(?:grounds|reasons)\b", second, re.I)
    if not content:
        return None
    if re.search(r"\b(?:not|never|need not|proposed|if adopted)\b", first + " " + second[content.start():], re.I):
        return None
    return "EXPLICIT_REQUIREMENT", "The first sentence requires notice to the affected person. The next specifies the reasons that notice must give. Read the stated exceptions with it."
