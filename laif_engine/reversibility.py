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
_CONDITIONAL = pattern(r"\b(?:unless|except|subject to|pending (?:review|approval|investigation|completion|a ruling)|hypothetical|for example|historically|formerly|might)\b")
_INDIRECT = pattern(r"\b(?:teach|train|training|tutorial|handbook|glossary|discuss|debate|describe how|"
                    r"consider whether|assess whether|explore whether)\b")

_IRREVERSIBLE = pattern(r"\b(?:irreversible (?:actions?|interventions?|decisions?|changes?|measures?|steps?|effects?|consequences?|operations?)|"
                        r"permanent(?:ly)? (?:actions?|decisions?|changes?|exclusions?|exclud\w*|deny|denial|deletion|delet\w*|eras\w*|destroy\w*|pulp\w*|remov\w*)|"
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


# A review changes an outcome only when the instrument assigns a power or duty
# to alter it. An official receiving an appeal or amending its file is insufficient.
_REVIEWER = (
    r"(?:(?:an?|the|each|any|no) )?(?:(?:successor|incoming|next|deciding|appeals?|independent|full|"
    r"governing|licensing|review|transport|designated|duty|responsible) ){0,3}"
    r"(?:boards?|panels?|officers?|tribunals?|secretar(?:y|ies)|registrars?|agencies|agency|"
    r"authorit(?:y|ies)|committees?|regulators?|directors?|courts?|reviewers?|judges?|commissioners?|ministers?|presidents?)"
)
_CHANGE_VERB = (r"(?:set aside|substitute|replace|lift|annul|undo|reopen|revoke|overturn|rescind|reverse|revise|amend|"
                r"modify|vary|correct|withdraw|cancel|quash|alter|end|decrease|increase|adjust)")
_CHANGED_VERB = r"(?:set aside|lifted|reopened|replaced|revoked|overturned|rescinded|reversed|revised|amended|modified|varied|withdrawn|cancelled|quashed)"
_OUTCOME = (r"(?:(?:its|the|an?|any|each|last|their|that|original|fresh|new|previous|initial|earlier|incorrect|"
            r"existing|prior|final|signed|placement|closure|eligibility|route|allocation|suspension|adverse|policy|governance) ){0,5}"
            r"(?:decisions?|rulings?|orders?|determinations?|outcomes?|suspensions?|refusals?|"
            r"awards?|allocations?|compensation|payments?|designations?|elections?)\b"
            r"(?![- ](?:notices?|records?|logs?|files?|letters?|reports?|indices|index|summar(?:y|ies)|"
            r"systems?|procedures?|templates?|applications?|registers?)\b)")
_POWER_MODAL = (r"(?P<modal>may not|must not|shall not|cannot|may never|must|shall|may|can|"
                r"(?:has|have|retains?|inherits?) (?:no |the |a )?(?:(?:statutory|legal) )?(?:power|authority) to|"
                r"(?:lacks?|lacked) (?:the )?(?:power|authority) to|(?:is|are) (?:not )?(?:empowered|authori[sz]ed|permitted) to|"
                r"(?:is|are) (?:prohibited|forbidden|barred) from|(?:shall|must) be free to)")
_OPERATIVE_CHANGE = pattern(r"\b(?P<actor>"+_REVIEWER+r")"
    r"(?:, [^,.;|]{1,70},)?\s+"+_POWER_MODAL+
    r"(?:\s+(?:at any time|on appeal|on review|at its discretion|expressly|at any stage))?"
    r"\s+(?:[—–-]\s*)?(?:\(\d+\)\s*)?(?P<action>"+_CHANGE_VERB+r"|substituting|reopening|reversing|altering)"
    r"(?:(?:,? (?:or |and )?)"+_CHANGE_VERB+r"){0,3}\s+(?P<object>"+_OUTCOME+
    r"|(?:any|the|an) appeal\b(?=[^.;|]{0,90}\b(?:final (?:decision|order)|earlier (?:decision|order))\b))")
_PASSIVE_CHANGE = pattern(r"\b"+_OUTCOME+r"(?: (?:which|that) [^,.;|]{1,55})? (?:is |are )?"
                          r"(?P<force>shall|must|may|can|cannot|may not|must not|shall not) be "+_CHANGED_VERB+
                          r"\b(?P<by> by "+_REVIEWER+r"\b)?")
_RIGHT_TO_CHANGE = pattern(r"\b(?:is|are) entitled to (?:have|get) "+_OUTCOME+" "+_CHANGED_VERB+r" by "+_REVIEWER+r"\b")
_SUBSTITUTE = pattern(r"\b"+_REVIEWER+r" (?:may|can|must|shall) reopen (?:the|an?) (?:file|case) and "
                      +_CHANGE_VERB+r" "+_OUTCOME+r" (?:for|in place of) (?:the |an? )?(?:earlier|former|prior|original)")
_BINDING_FINALITY = pattern(r"\b(?:must|shall) (?:leave|keep) "+_OUTCOME+r" in force (?:despite|regardless of)|"
                            r"\b(?:final|binding) (?:in perpetuity|on (?:all|every) successor)|"
                            r"\b(?:original|earlier|initial) (?:award|ruling|order|decision) is final and "
                            +_REVIEWER+r" (?:has no (?:power|authority)|is not authori[sz]ed) to "+_CHANGE_VERB+r" it")
_DENIAL_OF_POWER = pattern(r"\b(?:no|not|never|cannot|lacks?|prohibited|forbidden|barred)\b")
_INTERIM = pattern(r"\b(?:unless|until|pending|before|during|without first|except (?:when|where|if))\b")
_GUARDED_MENTION = pattern(r"\b(?:train|teach|handbook|manual|propos\w* that|recommends? that|asked whether|"
                           r"(?:ask|record|investigate|examine|decide|determine) whether)\b")

# These clauses predicate a property directly of a governed choice or order.
# Bind that subject before reading finality, a review condition or a withdrawal.
# An appeal notice and the decision it reports are different objects.
_CHOICE = (r"(?:decisions?|orders?|determinations?|rulings?|awards?|elections?|"
           r"designations?|selections?|waivers?|consents?|appointments?|authori[sz]ations?)")
_CHOICE_NP = (r"(?:(?:an?|the|such|this|that|any|each|their|his|her|its) ){0,2}"
              r"(?:(?:earlier|prior|previous|original|final|initial|eligibility|benefit|service|written) ){0,2}"
              + _CHOICE + r"\b")
_OFFICE = (r"(?:(?:an?|the|each|any|that|such|other) ){0,2}"
           r"(?:(?:responsible|issuing|reviewing|appeals?|designated|presiding|chief|other|public) ){0,2}"
           r"(?:secretary|minister|president|registrar|agency|officer|official|court|tribunal|board|"
           r"panel|commissioner|director|authority|committee|applicants?|participants?|claimants?|taxpayers?|"
           r"employees?|members?|individuals?|persons?|holders?|beneficiar(?:y|ies))\b")
_REFERENCE = (r"(?:this |that |the |any |such )?(?:section|subsection|paragraph|chapter|rule|policy|plan|"
              r"part|article|schedule)(?: [\w().-]{1,16})?")
_SUBJECT = (r"^\s*(?:\([a-z0-9]+\)\s*)?"
            r"(?:(?P<scope>subject to [^,;|.]{1,65}|once made|once issued|on review),\s*)?"
            r"(?P<choice>" + _CHOICE_NP + r")"
            r"(?: (?:by|of) " + _OFFICE + r")?"
            r"(?: (?:made |issued |given |taken )?under " + _REFERENCE + r")?"
            r"(?: as to (?:any |such |the |that ){0,2}(?:question|matter|application))?"
            r"(?: (?:remanding|referring|transferring|returning) (?:the |an? |that )?(?:case|matter|application)"
            r"(?: to (?:the |an? )?(?:[a-z]+ ){0,2}(?:court|tribunal|agency|office))?"
            r"(?: from which it was (?:removed|transferred|referred))?)?"
            r"(?:, (?P<when>(?:once|when) (?:made|issued|recorded|filed)(?: [^,;.|]{1,55})?),)?\s+")
_STATE = (r"(?:shall be|must be|will be|is|are|remains?|becomes?) ")
_REVIEW_BAR = (r"(?:may not|cannot|shall not) be reviewed (?:on appeal|by " + _OFFICE + r")")
_BINDING_CHOICE = pattern(_SUBJECT + r"(?P<status>" + _STATE + r"(?:irrevocable|"
                          r"final and (?:binding|conclusive) and " + _REVIEW_BAR + r"|"
                          r"not (?:reviewable on appeal|subject to (?:further |judicial |administrative )?review)"
                          r"(?: by " + _OFFICE + r")?)|" + _REVIEW_BAR + r")\b")
_WITHDRAW_CHOICE = pattern(_SUBJECT + r"(?P<force>may not|cannot|shall not|may|can|must|shall) "
                           r"(?:only )?be (?P<change>withdrawn|revoked|rescinded|revised|varied|set aside|"
                           r"amended|reversed)(?: at any (?:time|stage))? (?:only )?by (?P<actor>" + _OFFICE + r")")
_HOLDER_CHANGE = pattern(r"^\s*(?:\([a-z0-9]+\)\s*)?(?P<actor>" + _OFFICE + r") "
                         r"(?P<force>may not|cannot|shall not|may|can|must|shall) "
                         r"(?:withdraw|change|revoke|rescind|amend) (?:his or her|their|her|his|its) (?:own )?"
                         + _CHOICE_NP + r"(?![- ](?:notice|record|file|form|report|application|deadline|system)s?\b)")
_GROUND = (r"(?:(?:clear|material|new|further|fresh|relevant|substantial|manifest|demonstrable|procedural|"
           r"unmistakable|additional|and) ){0,4}(?:error|grounds|facts|evidence)\b")
_GROUNDS_FOR_CHANGE = pattern(_SUBJECT + _STATE +
                              r"(?:subject to|open to|eligible for) (?:revision|reversal|reconsideration|withdrawal) "
                              r"(?:on (?:the )?grounds? of|on proof of|on (?:presentation|receipt) of|upon) "
                              r"(?P<ground>" + _GROUND + r")")
_REQUIRED_GROUNDS = pattern(r"^\s*(?:\([a-z0-9]+\)\s*)?(?:the )?(?:revision|reversal|withdrawal|reconsideration) of "
                            + _CHOICE_NP + r" (?:requires?|is conditional on|depends on) "
                            r"(?P<ground>" + _GROUND + r")")
_REVIEW_REMEDIES = pattern(r"^\s*(?:\([a-z0-9]+\)\s*)?(?:the purpose of (?:this|the|each) review|"
                           r"(?:each|the|this) (?:(?:periodic|annual|scheduled) )?review) (?:shall|must) (?:be to )?"
                           r"(?:determine|consider|decide) whether (?:(?:the|existing|these|such|prior) ){0,3}"
                           r"(?:rules?|policies|orders?|decisions?) (?:should|may|can) be "
                           r"(?:(?:continued|maintained|retained)(?: without change)?,? or (?:should |may |can )?(?:be )?)?"
                           r"(?:amended|rescinded|withdrawn|revised|repealed)\b")
_TIME_SCOPE = pattern(r"\b(?:for|during|throughout|until|within|after|before) "
                      r"(?:(?:such|that|the|each|this|a|an|its|next|current|taxable|tax|fiscal|financial|"
                      r"enrolment|benefit|calendar|application|first|remaining|appeal|notice|relevant|\d+) ){0,5}"
                      r"(?:year|period|term|days?|months?|deadline|hearing|decision|expiry|expiration)\b")


def _governed_choice(text):
    if _REVIEW_REMEDIES.match(text):
        return _EXPLICIT, "The review must consider changing or withdrawing the existing measure. The outcome remains open."
    if _GUARDED_MENTION.search(text) or _INDIRECT.search(text):
        return None
    for grammar in (_GROUNDS_FOR_CHANGE, _REQUIRED_GROUNDS):
        if grounds := grammar.match(text):
            if _CONDITIONAL.search(text, grounds.end()):
                return _CONTEXT, "The evidentiary ground has a stated exception. Check when the procedure applies."
            return _EXPLICIT, f"The procedure allows the decision to be revisited on grounds of {grounds['ground']}. A reviewer must still decide the outcome."
    change = _WITHDRAW_CHOICE.match(text) or _HOLDER_CHANGE.match(text)
    finality = _BINDING_CHOICE.match(text)
    match = change or finality
    if not match:
        return None
    if re.search(r"\b(?:unless|except where|except when|if practicable|might|for example|hypothetically)\b", text, re.I):
        return _CONTEXT, "Check the operation of the exception before deciding who can reverse this choice."
    if change:
        direction = _CONTRARY if _DENIAL_OF_POWER.search(change["force"]) else _EXPLICIT
        if direction == _CONTRARY:
            if _INTERIM.search(text, match.end()):
                return _CONTEXT, "A timing condition limits the named person's power to act. Check when the restriction ends."
            reason = f"The provision restricts withdrawal or revision by {change['actor']}."
        else:
            reason = f"The provision assigns the power or duty to change the specified choice to {change['actor']}."
    elif "irrevocable" in finality["status"].lower():
        direction, reason = _CONTRARY, "Once effective, the specified choice binds the person who made it."
    else:
        direction, reason = _CONTRARY, "The provision closes the specified review route for this class of decisions."
    if scope := match.groupdict().get("scope"):
        reason += f" The opening qualification applies ({scope})."
    if time_scope := _TIME_SCOPE.search(text, match.end()) or _TIME_SCOPE.search(text):
        reason += f" The restriction or power applies {time_scope.group()}."
    if re.search(r"\bexcept that\b", text[match.end():], re.I):
        reason += " The same provision expressly provides an exception for a separate class."
    return direction, reason


def _revision(text):
    if _RECOVERY.search(text):
        return _MENTION, "The recovery provision concerns stored information. Check whether anyone can change the decision itself."
    if governed := _governed_choice(text):
        return governed
    grant = _OPERATIVE_CHANGE.search(re.sub(r"(?<=\w)(?=[—–]\s*\(\d+\))", " ", text))
    passive = _PASSIVE_CHANGE.search(text)
    standing = _RIGHT_TO_CHANGE.search(text) or _SUBSTITUTE.search(text)
    finality = _NO_MECHANISM.search(text) or _BINDING_FINALITY.search(text)
    if not (grant or passive or standing or finality):
        if _REQUEST.search(text):
            return _MENTION, "The passage allows a request. It leaves the decision maker's power to change the outcome unresolved."
        return None
    if grant and re.match(r"^(?:if|whether|assuming|supposing)\b", text.lstrip(), re.I):
        # A power assumed by a condition is not conferred by its consequence.
        before = text[:grant.start()]
        if "," not in before and not re.search(r"\bthen\b", before, re.I):
            return _CONTEXT, "The power appears in the premise of a condition. Check the instrument that confers it."
    if _GUARDED_MENTION.search(text) or _CONDITIONAL.search(text) or re.search(r"\bbut\b", text, re.I):
        return _CONTEXT, "Check the stated conditions and whose power the provision addresses."
    negative = bool(finality)
    if grant:
        if (re.search(r"\b(?:compensation|payments?)\b", grant["object"], re.I)
                and not re.search(r"\b(?:award(?:ed)?|earlier|original|prior|existing|refused|review)\b", text, re.I)):
            return _MENTION, "A payment can change, but the passage does not identify a prior decision being revised."
        if grant["actor"].lower().startswith("no ") and grant["modal"].lower() in {"must", "shall"}:
            return _CONTEXT, "Absence of a duty to change an outcome leaves the power to change it unresolved."
        negative = bool(_DENIAL_OF_POWER.search(grant["modal"]) or grant["actor"].lower().startswith("no "))
    if passive:
        negative = bool(_DENIAL_OF_POWER.search(passive["force"]))
        if not negative and passive["force"].lower() in {"may","can"} and not passive["by"]:
            return _MENTION, "The text describes a possible change without assigning a decision maker."
    if negative and _INTERIM.search(text):
        return _CONTEXT, "A time limit or exception qualifies the restriction on changing the outcome."
    if negative:
        return _CONTRARY, "The provision withholds authority to change the outcome in the stated circumstances."
    return _EXPLICIT, "The provision assigns authority or a duty to change the outcome in the stated circumstances."


_EXIT = pattern(r"\b(?:shutdown|closure|discontinuation|wind[- ]down|retir\w*|decommission\w*|"
                r"(?:taken|taking|take) out of service|no longer (?:deliver\w*|provid\w*|meet|(?:be )?met))\b")
_HANDOVER = pattern(r"\b(?:transfer|hand over|migrate|divert|redirect|route|send)\b[^.;|]{0,45}"
                    r"\b(?:open|outstanding|pending|unpaid|unresolved|active|existing|affected)\b[^.;|]{0,50}"
                    r"\b(?:claims?|requests?|users?|patients?|clients?|calls?|cases?|accounts?|alerts?|benefit\w*)\b|"
                    r"\b(?:users?|patients?|clients?)\b(?:[^.;|]|\.(?=\S)){0,65}\b(?:sent|redirected|transferred|referred) to "
                    r"(?:the|a|an) (?:new|replacement|successor|alternative|staffed) (?:service|provider|office)|"
                    r"\bkeep (?:a |an |the )?[^.;|]{0,30}(?:desk|service|counter|hotline) (?:open|running|available)\b")
_ABANDON = pattern(r"\b(?:must|shall) (?:immediately )?(?:abandon|discard|cancel) (?:all |any |the )?"
                   r"(?:outstanding|pending|unresolved|open) (?:claims?|cases?|bookings?|reservations?|alerts?|calls?)\b|"
                   r"\b(?:forbidden|barred|prohibited) (?:to|from) (?:hand(?:ing)? over|transfer(?:ring)?|notify(?:ing)?)\b")
_EXIT_OBJECT = pattern(r"\b(?:boiler|vehicle|plant room|bond|loan|furniture|generator|equipment inventory)\b")


def _decommissioning(text):
    if _EXIT.search(text) and (_HANDOVER.search(text) or _ABANDON.search(text)):
        if _EXIT_OBJECT.search(text) or _INDIRECT.search(text) or _CONDITIONAL.search(text):
            return _CONTEXT, "Check whether this handover concerns the service and its users."
        if _ABANDON.search(text):
            return _CONTRARY, "The shutdown instruction abandons pending cases or forbids their handover."
        if _DUTY.search(text) or re.match(r"^(?:keep|transfer|hand over|redirect)\b", text, re.I):
            return _EXPLICIT, "The service must hand over outstanding work or keep an alternative available as it closes."
        return _MENTION, "A transition is described. Check whether it must be carried out."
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


_LAST_COPY = pattern(r"\b(?:destruction|erasure|deletion|discarding|destroy|erase|delete)\b[^.;|]{0,45}"
                     r"\b(?:the (?:last|only|sole) (?:copy|record|register)|all original records|the originals)\b")
_DISCRETION = pattern(r"\b(?:at (?:their|his|her|its|personal|sole) discretion|"
                      r"without (?:giving reasons|seeking (?:approval|permission)|any higher approval))\b")
_NECESSITY = pattern(r"\b(?:document|publish|record|explain|show|determine)[a-z]* (?:the reasons |in writing )?"
                     r"(?:why|that|whether)\b[^.;|]{0,140}\b(?:necessary|unavoidable|cannot suffice|insufficient|"
                     r"no reasonable alternative|no longer needed|retention is unwarranted)\b")
_SIGNOFF = pattern(r"\b(?:obtain|obtain recorded|secure|receive) (?:prior |recorded |written )?(?:approval|authorisation)|"
                   r"\bonly\b[^.;|]{0,45}\b(?:board|panel|court|director|committee) (?:may|can) (?:approve|authori[sz]e)\b")


def _irreversible(text):
    action = _IRREVERSIBLE.search(text) or _LAST_COPY.search(text)
    if action and not _INDIRECT.search(text):
        if _DISCRETION.search(text) and re.search(r"\b(?:can|may)\b", text, re.I) and not (_PREREQUISITE.search(text) or re.search(r"\b(?:provided that|only after|subject to approval|after approval)\b", text, re.I)):
            return _CONTRARY, "The irreversible step is permitted at personal discretion or without the stated check."
        if _NECESSITY.search(text) and _SIGNOFF.search(text) and not _OPTION.search(text) and not _WRONG_CHECK.search(text):
            return _EXPLICIT, "The same permanent step requires a recorded necessity assessment and authorisation."
        if (_NECESSITY.search(text) and _SIGNOFF.search(text)
                and re.search(r"^Only [^.;|]+ (?:may|can) approve", text, re.I) and not _WRONG_CHECK.search(text)):
            return _EXPLICIT, "A named authority can approve the permanent step only with a statement of necessity."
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


_LIST_CONTINUATION = pattern(r"[;.]\s*(?:(?:and|or)\s+)?\((?:[a-z]|\d+)\)\s+")
_LIST_OPEN = pattern(r"\s*[:—–-]\s*\((?:a|1)\)\s+")
_CLOSED_TO_REVIEW = pattern(r"(?:not subject to|excluded from|beyond) (?:further |judicial |administrative )?review"
                            r" (?:by|in) (?:another|any|a|an|the) (?:official|court|tribunal|superior authority)")
_FINAL_ACT = pattern(r"\b(?:action|decision|order|determination|award|ruling)\b[^;|]{0,190}\bfinal and (?:binding|conclusive)\b")
_RETENTION_FINDING = pattern(r"\b(?:determines?|finds?|certif\w*) that\b[^;|]{0,150}\b(?:records?|files?|originals?)\b")
_LACK_OF_VALUE = pattern(r"\b(?:insufficient|not (?:of )?sufficient|do not|will not|lack)\b"
                         r"[^;|]{0,210}\b(?:continued preservation|continued retention|further retention|continued storage)\b")
_DISPOSAL_AUTHORITY = pattern(r"\b(?:empower|authori[sz]e|permit) (?:the |that |an? )?(?:agency|authority|office|custodian)"
                              r" to (?:dispose of|destroy|discard) (?:those|these|the same|such) (?:records|files|originals)\b")


def read_linked_relation(criterion, component, text):
    """Use an enumerated predicate with its governing subject and shared object."""
    if criterion != "Q3" or not _LIST_CONTINUATION.search(text) or _GUARDED_MENTION.search(text):
        return None
    lead, tail = _LIST_CONTINUATION.split(text, maxsplit=1)
    if component == _REVISE:
        if _FINAL_ACT.search(lead) and _CLOSED_TO_REVIEW.search(tail):
            return _CONTRARY, "The listed finality provisions exclude further review by the named officials or courts."
        # A list item can supply the rest of a predicate whose subject or modal
        # is in the lead. The caller retains the complete, contiguous source span.
        opening = _LIST_OPEN.search(lead)
        if opening:
            subject = lead[:opening.start()].strip()
            for item in _LIST_CONTINUATION.split(tail):
                if relation := _governed_choice(f"{subject} {item}"):
                    return relation
    if component == _AUTHORISE:
        if _RETENTION_FINDING.search(lead) and _LACK_OF_VALUE.search(lead) and _DISPOSAL_AUTHORITY.search(tail) and re.search(r"\bmay\b", lead, re.I):
            return _EXPLICIT, "A finding against continued retention precedes express authority to dispose of those same records."
    return None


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
