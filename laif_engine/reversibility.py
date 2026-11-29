"""Bounded relations for Q3 documentary evidence, applied within one provision."""
import re


def pattern(expression):
    return re.compile(expression, re.IGNORECASE)


_REVISE = "revision or withdrawal of decisions"
_RETIRE = "safe decommissioning"
_AUTHORISE = "justification and authority for irreversible action"
_EXPLICIT = "EXPLICIT_REQUIREMENT"
_CONTRARY = "CONTRARY_REQUIREMENT"
_MENTION = "QUALIFIED_MENTION"
_CONTEXT = "CONTEXT_REVIEW_REQUIRED"

# Only the additional constructions below supplement the existing direct
# revision-power rule. A petition does not itself confer power on the petitioner.
_ACTOR = (r"(?:(?:an?|the|each|any) )?(?:(?:appeals?|review|independent|governing|"
          r"authori[sz]ed|responsible|designated) ){0,2}(?:panels?|boards?|officers?|"
          r"tribunals?|authorit(?:y|ies)|committees?|regulators?|directors?|courts?|reviewers?)")
_CHANGE = r"(?:reopen|set aside|substitute|replace|revoke|overturn|rescind|reverse|amend|modify|vary|correct|withdraw|cancel|quash)"
_OBJECT = (r"(?:(?:its|the|an?|any|their|that|original|administrative|previous|initial|"
           r"earlier|automated|governance|adverse|eligibility|binding|prior|final) ){0,4}"
           r"(?:decisions?|rulings?|orders?|determinations?|outcomes?)\b"
           r"(?![- ](?:notices?|records?|logs?|files?|letters?|reports?|summar(?:y|ies)|systems?|procedures?)\b)")
_POWER = pattern(r"^" + _ACTOR + r" (?P<power>has no (?:legal )?(?:power|authority)|lacks (?:the )?(?:power|authority)|"
                 r"(?:is|are) not (?:empowered|authori[sz]ed|permitted)|(?:retains?|has|have) (?:the )?(?:statutory |legal )?"
                 r"(?:power|authority)|(?:is|are) (?:empowered|authori[sz]ed)) to " + _CHANGE + "(?: or " + _CHANGE + ")? " + _OBJECT)
_NO_MECHANISM = pattern(r"\b(?:there is no (?:power|mechanism|procedure|right)|(?:no|neither) "
                        + _ACTOR + r" (?:has (?:the )?(?:power|authority)|is authori[sz]ed)) to "
                        + _CHANGE + "(?: or " + _CHANGE + ")? " + _OBJECT)
_REQUEST = pattern(r"\b(?:may|can|shall|must|(?:is|are) entitled to) (?:apply|ask|petition|request)\b"
                   r"[^.;:]{0,70}\b(?:review|reconsideration|withdrawal|reversal|revision|" + _CHANGE + r")\b")
_RECOVERY = pattern(r"\b(?:restore|recover|roll back|reverse|reinstate) "
                    r"(?:(?:the|a|an|its|backed-up|archived|saved|original|system|decision) ){0,4}"
                    r"(?:files?|logs?|records?|backups?|copies|snapshots?|databases?)\b")

_RETIREMENT = (r"(?:decommission(?:s|ed|ing)?|retire(?:s|d|ment)?|retiring|phas(?:e|ed|ing) out|"
               r"wind(?:ing)? down|withdraw(?:n|al|ing)? from service|end[- ]of[- ]life|"
               r"(?:taken|taking|take) (?:the system |the service )?out of service)")
_RETIRE_WORD = pattern(r"\b" + _RETIREMENT + r"\b")
_SYSTEM = pattern(r"\b(?:systems?|models?|services?|assistants?|tools?|applications?|products?|deployments?)\b")
_RETIRE_OTHER = pattern(r"\b(?:retire[sd]?|retiring|decommission(?:ed)?|phase out) (?:the |its |a )?"
                        r"(?:loans?|debt|bonds?|records?|logs?|files?|risk registers?|forms?|employees?|staff)\b")
_SAFETY = (r"(?:safely|safe (?:transition|withdrawal|shutdown|retirement|decommissioning|handover)|"
           r"(?:continuity|continuation) of (?:care|service|support)|"
           r"(?:maintain|ensure|preserve) (?:continuity|continued access)|"
           r"(?:protect(?:ing)?|safeguard(?:ing)?) (?:affected |existing |its )?(?:users|people|patients)|"
           r"(?:minimi[sz]e|mitigate|manage|assess|prevent|avoid) (?:the )?(?:(?:residual|transition|service|foreseeable) )?"
           r"(?:risks?|harm|disruption)|(?:transition|handover|continuity) plan|"
           r"without (?:causing |any )?(?:disruption|harm|loss of service))")
_SAFE_RETIRE = pattern(r"\b"+_SAFETY+r"\b")
_DUTY = pattern(r"\b(?:must|shall|(?:is|are) required to|(?:is|are) mandatory|requires?)\b")
_OPTION = pattern(r"\b(?:should|could|might|may|optional|encouraged|recommended)\b")
_WAIVED_TRANSITION = pattern(r"\b(?:without|need not|(?:does|do) not (?:need to|require)|"
                             r"no (?:requirement|obligation) to|(?:is|are) not required to) "
                             r"(?:(?:a|an|any|having|to|first|provide|providing|preparing|prepare|"
                             r"use|using|obtaining|implement|implementing) ){0,4}" + _SAFETY + r"\b")
_RETIRE_DUTY = pattern(r"\b(?:must|shall|(?:is|are) required to) "
                       r"(?:(?:safely|carefully|gradually|always|only|also|be|ensure|the|operator|system|is) ){0,4}"
                       + _RETIREMENT + r"\b")
_SAFE_DUTY = pattern(r"\b(?:must|shall|(?:is|are) required to|requires?|requiring) "
                     r"(?:(?:a|an|the|safe|develop|maintain|provide|implement|follow|have|use|ensure|"
                     r"plan|for|be|conducted|performed|completed) ){0,5}" + _SAFETY + r"\b")
_CONDITIONAL = pattern(r"\b(?:unless|except|subject to|pending|hypothetical|for example|historically|formerly|might)\b")
_INDIRECT = pattern(r"\b(?:teach|train|training|tutorial|handbook|glossary|discuss|debate|describe how|"
                    r"consider whether|assess whether|explore whether)\b")

_IRREVERSIBLE = pattern(r"\b(?:irreversible (?:actions?|interventions?|decisions?|changes?|measures?|steps?|effects?|consequences?|operations?)|"
                        r"permanent(?:ly)? (?:actions?|decisions?|changes?|exclusions?|exclud\w*|deny|denial|deletion|delete|remov\w*)|"
                        r"(?:actions?|decisions?|changes?|measures?) (?:that |which )?(?:cannot be (?:undone|reversed)|are irreversible))\b")
_REASONS = (r"(?:justif(?:y|ied|ication|ications)|(?:document(?:ed)?|record(?:ed)?|written|provide|give|state) "
            r"(?:(?:the|its|their|specific|documented|written|compelling) ){0,3}(?:reasons?|grounds|rationale)|"
            r"(?:show|explain|demonstrate) (?:why|necessity)|(?:necessity and proportionality))")
_AUTHORITY = (r"(?:authori[sz](?:ation|e|ed)|approv(?:e|ed|al)|prior authority|clearance|sign[- ]off|"
              r"consent of (?:the |an? )?(?:court|tribunal|board|director))")
_JUSTIFICATION = pattern(r"\b"+_REASONS+r"\b")
_APPROVAL = pattern(r"\b"+_AUTHORITY+r"\b")
_BOTH_REQUIRED = pattern(r"\b(?:requires?|requiring|only after|only with|only if|conditional on|"
                         r"subject to prior|must|shall|no .{0,45} (?:unless|until)|may only|"
                         r"may not .{0,50} (?:unless|until|without))\b")
_WITHOUT_CHECK = pattern(r"\b(?:without (?:first |prior |any |having to |obtaining |providing )*|"
                         r"(?:does|do) not require (?:prior |written |any )?|"
                         r"need not (?:seek |obtain |provide |give )?|"
                         r"no (?:prior |written )?)(?:"+_REASONS+r"|"+_AUTHORITY+r")\b")
_PREREQUISITE = pattern(r"\b(?:must not|shall not|may not|cannot|can only|may only|prohibited|"
                        r"no [a-z -]{0,40} may)\b[^.;:]{0,90}"
                        r"\b(?:without|until|unless|before)\b")
_NO_ACTION_WITHOUT = pattern(r"\bno (?:irreversible (?:action|decision|change|measure|step)s?|"
                             r"permanent (?:change|exclusion|deletion)s?) without\b")
_OR_CHECK = pattern(r"\b(?:"+_REASONS+r"|"+_AUTHORITY+r")\b[^.;:]{0,36}\bor\b[^.;:]{0,36}\b(?:"+_REASONS+r"|"+_AUTHORITY+r")\b")
_WRONG_CHECK = pattern(r"\b(?:seek|request|ask for) (?:prior |written |the )?approval\b|"
                       r"\b(?:approve|approval of|authori[sz]e|justif(?:y|ication of|ication for)) "
                       r"(?:the |a |an )?(?:budget|minutes|expenses?|invoice|purchase|agenda)\b")
_CHECK_WAIVED = pattern(r"\b(?:approval|authori[sz]ation|justification|reasons?) (?:is|are) "
                        r"(?:optional|unnecessary|not required)\b")
_ACTION_DUTY = pattern(r"^(?:\s|,|that |which |may only |may not |can only |cannot |may |can )*"
                       r"(?:must|shall|require[sd]?|may only|may not|can only|cannot|"
                       r"(?:is|are) (?:prohibited|permitted only|allowed only|subject to)|"
                       r"(?:proceed|occur|be taken) (?:only|without))\b")
_BEFORE_ACTION = pattern(r"\b(?:before|prior to|in order to|as a condition (?:for|of)) "
                         r"(?:(?:any|an?|the|each|making|taking|undertaking|implementing|executing) ){0,4}$")
_REQUIRES_CHECK = pattern(r"\b(?:must|shall|(?:is|are) required to) "
                          r"(?:(?:first|both|formally|expressly) )?"
                          r"(?:justify|document|record|provide|obtain|secure|seek|request)\b")
_DIRECT_CHECK = pattern(r"\b(?:must|shall|(?:is|are) required to) "
                        r"(?:(?:justify and (?:authori[sz]e|approve)|(?:authori[sz]e|approve) and justify) "
                        r"(?:the |an? |any |each |every )?)$")


def _revision(text):
    if not re.search(r"\b(?:decisions?|rulings?|orders?|determinations?|outcomes?|polic(?:y|ies)|deployments?)\b", text, re.I):
        return None
    if _RECOVERY.search(text):
        return _MENTION, "The recovery provision concerns stored information. Check whether anyone can change the decision itself."
    if _REQUEST.search(text):
        return _MENTION, "The passage allows a request for reconsideration. Check who has authority to change the outcome."
    grant = _POWER.search(text)
    no_mechanism = _NO_MECHANISM.search(text)
    if not (grant or no_mechanism):
        return None
    if _CONDITIONAL.search(text) or _INDIRECT.search(text) or re.search(r"\b(?:but|however)\b", text, re.I):
        return _CONTEXT, "Check the stated limits before interpreting the review body's powers."
    if no_mechanism or re.search(r"\b(?:no|not|lacks)\b", grant["power"], re.I):
        if re.search(r"\b(?:until|before|without|only if|during)\b", text, re.I):
            return _CONTEXT, "Check when the restriction on changing the decision applies."
        return _CONTRARY, "The provision withholds authority to change the decision."
    return _EXPLICIT, "The provision gives a named decision-maker authority to change the outcome."


def _decommissioning(text):
    if not _RETIRE_WORD.search(text):
        return None
    if not _SAFE_RETIRE.search(text):
        if re.search(r"\b(?:safe|harm\w*|risk\w*|transition)\b", text, re.I):
            return _MENTION, "Check which safeguard applies when the system leaves service."
        return None
    if _RETIRE_OTHER.search(text) or not _SYSTEM.search(text) or _INDIRECT.search(text):
        return _CONTEXT, "Check which system or service the retirement safeguards govern."
    if _CONDITIONAL.search(text) or re.search(r"\b(?:but|however)\b", text, re.I):
        return _CONTEXT, "The retirement provision is qualified. Check when the safeguards apply."
    if re.search(r"\b(?:must not|shall not|may not|cannot)\b", text, re.I) and not _PREREQUISITE.search(text):
        return _CONTEXT, "Check whether the prohibition applies to retirement itself or to the way it is carried out."
    if _WAIVED_TRANSITION.search(text):
        if _PREREQUISITE.search(text):
            return _EXPLICIT, "The provision conditions retirement on transition safeguards."
        return _CONTRARY, "The provision expressly permits retirement without its stated safeguard."
    if _OPTION.search(text) or not _DUTY.search(text):
        return _MENTION, "The text describes a possible retirement safeguard. Check whether anyone must apply it."
    if not (_RETIRE_DUTY.search(text) or _SAFE_DUTY.search(text)):
        return _CONTEXT, "Check that the duty governs retirement or the safeguard itself."
    return _EXPLICIT, "The provision requires safeguards when retiring the system or service."


def _irreversible(text):
    action = _IRREVERSIBLE.search(text)
    if not action:
        if re.search(r"\b(?:permanent|irreversib\w*|cannot be undone)\b", text, re.I) and _APPROVAL.search(text) and _JUSTIFICATION.search(text):
            return _CONTEXT, "Check which irreversible action the reasons and approval govern."
        return None
    reason, approval = _JUSTIFICATION.search(text), _APPROVAL.search(text)
    if not (reason or approval):
        if re.search(r"\b(?:proportion\w*|justif\w*)\b", text, re.I) and re.search(r"\b(?:authority|authori[sz]\w*|approv\w*)\b", text, re.I):
            return _MENTION, "Check who must authorise the action and which reasons must be supplied."
        return None
    prerequisite = _PREREQUISITE.search(text) or _NO_ACTION_WITHOUT.search(text)
    if _INDIRECT.search(text) or re.search(r"\b(?:but|however|for example|historically)\b", text, re.I):
        return _CONTEXT, "Check whether the provision itself sets the conditions for taking irreversible action."
    if _WRONG_CHECK.search(text):
        return _MENTION, "Check that the approval itself is required for this action and that the reasons concern the same action."
    if (_WITHOUT_CHECK.search(text) or _CHECK_WAIVED.search(text)) and not prerequisite:
        return _CONTRARY, "The text expressly dispenses with a reason or approval for the irreversible step."
    if re.search(r"\b(?:must not|shall not|may not|cannot|need not)\b", text, re.I) and not prerequisite:
        return _CONTEXT, "Check whether the prohibition concerns the irreversible act or one of the safeguards."
    if not (reason and approval) or _OR_CHECK.search(text):
        return _MENTION, "Check that both a justification and authorisation are required for the same irreversible act."
    if _CONDITIONAL.search(text) and not prerequisite:
        return _CONTEXT, "The conditions qualify the stated justification and approval. Inspect their scope."
    if not (_ACTION_DUTY.match(text[action.end():]) or _BEFORE_ACTION.search(text[:action.start()]) or
            _DIRECT_CHECK.search(text[:action.start()]) or
            (prerequisite and prerequisite.start() <= action.end()) or
            (_REQUIRES_CHECK.search(text[:action.start()]) and re.search(r"\b(?:for|of|to take) (?:the |an? |any )?$", text[:action.start()], re.I))):
        return _CONTEXT, "Check whether the stated duties attach to this irreversible action."
    if not (_BOTH_REQUIRED.search(text) or prerequisite) or (_OPTION.search(text) and not prerequisite and not re.search(r"\bmay only\b", text, re.I)):
        return _MENTION, "The passage mentions justification and approval. Check whether both are prerequisites."
    return _EXPLICIT, "The passage requires both stated reasons and authorisation for the irreversible action."


def read_relation(criterion, component, text):
    """Return a bounded reading, or defer to the established component matcher."""
    if criterion != "Q3":
        return None
    if component == _REVISE:
        return _revision(text)
    if component == _RETIRE:
        return _decommissioning(text)
    if component == _AUTHORISE:
        return _irreversible(text)
    return None
