"""Clause-level readings of stated coupling and consistency relationships."""
from __future__ import annotations

import re
from dataclasses import dataclass


# The gaps bound arguments within one predicate. Sentence, table and
# independent modal-conjunct boundaries must not join otherwise unrelated duties.
DUTY_WORD = r"(?:must|shall|should|could|might|may)"
NEAR = r"[^.;|]{0,65}?"
FAR = r"[^.;|]{0,130}?"
CONSTRAINT = r"\b(?:restrict(?:s|ed|ion)?|prohibit(?:s|ed|ion)?|ban(?:s|ned)?|bar(?:s|red)?|withhold|withheld|limit(?:s|ed)?|suspend|block|forbid|forbidden|deny|refuse|permit(?:s|ted)?|authori[sz](?:e|es|ed|ation)|allow(?:s|ed)?)\b"
BURDEN = r"\b(?:restrictions?|constraints?|prohibitions?|obligations?|permissions?|suspensions?|penalt(?:y|ies)|lev(?:y|ies)|orders?|charges?|fines?)\b"
INTEREST = r"\b(?:privacy|confidentiality|liberty|dignity|safety|health|rights?|participation|livelihood|discrimination|harassment|identity theft|retaliation|injury)\b"
SAFEGUARD = r"\b(?:protections?|safeguards?|rights?|hearings?|notices?|appeals?|refunds?)\b"
PURPOSE = r"(?:in order to|so as to|to|thereby) (?:protect|preserve|safeguard|secure|prevent|avoid)\b"
CLAIMANT = r"\b(?:affected (?:party|people|person|persons|individuals?)|persons?|residents?|individuals?|applicants?|workers?|patients?|tenants?|customers?|riders?|drivers?|passengers?|claimants?|pupils?|cardholders?|parents?)\b"
RELIEF = r"\b(?:remed(?:y|ies)|redress|appeal|compensation|refund|reimbursement|reconsideration|correction|restoration)\b"
BREACH = r"\b(?:breach(?:ed|es)?|fail(?:s|ed|ure)?|violat(?:e[sd]?|ion)|den(?:y|ied|ial)|miss(?:ed|es)|withheld|overcharg(?:e[sd]?|ing))\b"
REPAIR = r"\b(?:refund|reimburse|compensate|restore|reinstate|reopen|reconsider|repay|correct)\b"
SMALLEST = (r"\b(?:smallest|least[- ](?:staffed|resourced)|single[- ]person|one[- ]person|sole) "
            r"(?:(?:covered|affected|regulated|eligible|licensed) )?"
            r"(?:actors?|organi[sz]ations?|operators?|providers?|business(?:es)?|shops?|clinics?|licensees?|"
            r"traders?|practitioners?|practices?|surger(?:y|ies)|permit holders?|employers?|enterprises?|firms?)\b")
COST = r"\b(?:costs?|burdens?|impacts?|effects?|workloads?|fees?|staff(?:ing)?|resources?|time required|afford(?:ability)?|capacity|feasib(?:le|ility)|can (?:afford|meet|comply|manage))\b"
ASSESS = r"\b(?:assess|consider|test|estimate|evaluate|examine|measure|check|weigh|demonstrate|consult|account for|take into account)\b"
METHOD = r"\b(?:reasoning|rationale|criteria|criterion|standards?|tests?|risk factors?|decision rules?|thresholds?|basis|grounds?)\b"
ACTORS = r"(?:actors?|cases?|situations?|operators?|firms?|agencies|providers?|applications?|applicants?|institutions?|businesses|schools?|clinics?|facilities|lenders?|organi[sz]ations?)"
COMPARABLE = rf"\b(?:(?:comparable|equivalent|similarly situated|like|similar) {ACTORS}|{ACTORS} (?:presenting|with|facing|posing|in) (?:the )?(?:same|equivalent|comparable|similar|identical) (?:risk|circumstances?|situation|danger|conditions?))\b"
UNIVERSAL = r"\b(?:all|every|each|any|across|both|whenever)\b"
WAIVER = r"\b(?:exceptions?|exemptions?|waivers?|departures?|derogations?|deviations?|variations?)\b"
GROUNDS = r"\b(?:grounds?|justification|justif(?:y|ied)|reasons?|risk[- ]based rationale|basis for (?:the|each) (?:exception|waiver|departure))\b"
RECORD = r"\b(?:record(?:s|ed)?|document(?:s|ed)?|publish(?:es|ed)?|shows?|demonstrates?|explains?|provides?|states?|gives?|sets? out)\b"

# A prohibition on disclosure without the subject's consent itself protects
# the subject. A manager approving disclosure is a different relationship.
CONSENT = (r"\b(?:must not|shall not|may not|no [\w'-]+ may) (?:disclose|share|release|publish) "
           rf"{NEAR}(?:personal|medical|home|confidential|identifying) {NEAR}"
           r"(?:without|unless) (?:the |that |their |the affected )?"
           r"(?:person's |claimant's |patient's |resident's |applicant's |individual's )?"
           r"(?:prior |informed |express |written )?consent\b"
           r"(?! (?:of|from|by) (?:the |a |an )?(?:manager|director|agency|operator|board|officer))")
ENFORCEMENT_FORUM = r"(?:court|tribunal|panel|forum|process|appeal route|procedure)"
CONDITIONAL_DENIAL = re.compile(r"\b(?:unless|until|pending|except (?:when|where|if)|without first)\b", re.I)
THIRD_PARTY_REMEDY = re.compile(
    r"\b(?:refund|pay|compensate|reimburse|repay|award)\b[^.;|]{0,45}?"
    r"\b(?:to (?:the )?|the )(?:vendor|insurer|contractor|treasury|equipment supplier)\b", re.I,
)

SUPPORT = "EXPLICIT_REQUIREMENT"
DENIAL = "CONTRARY_REQUIREMENT"
REVIEW = "CONTEXT_REVIEW_REQUIRED"
MENTION = "QUALIFIED_MENTION"

CONSENT_PROHIBITION = re.compile(CONSENT, re.I)
ACCESS_TO_ENFORCEMENT = re.compile(r"\b(?:may|can) (?:enforce|obtain a binding order for)\b", re.I)
ACCESS_TO_REMEDY = re.compile(r"\bmay (?:appeal|claim)\b", re.I)
NEGATED_DUTY = re.compile(r"\b(?:need not|must not|shall not|may not|not (?:be )?required to)\b", re.I)
RIGHTS_OR_POWERS = {
    "a restriction linked to a protected interest": CONSENT_PROHIBITION,
    "equally enforceable protection": ACCESS_TO_ENFORCEMENT,
    "remedy when the protection fails": ACCESS_TO_REMEDY,
}

# Imperatives and explicit grants can express a duty or entitlement without "must".
OPERATIVE = re.compile(r"\b(?:must|shall|required|requires?|entitled|enforceable|has (?:the|a) right|"
                       r"have (?:the|a) right|only (?:when|after|if)|is prohibited|are prohibited|"
                       r"is forbidden|are forbidden|no (?:waiver|exception|exemption) may be granted)\b|^\s*(?:withhold|limit|bar|prohibit|restrict|assess|"
                       r"test|consider|grant|apply|use|refund|reimburse|restore|record|document)\b", re.I)
ADVISORY = re.compile(r"\b(?:should|could|might|recommend\w*|suggest\w*|propos(?:e|es|ing|al)|encourag\w*|"
                      r"aims? to|hopes? to)\b|\bwould (?:require|support|adopt|prohibit|justify|permit|apply|offer|be (?:required|entitled))\b", re.I)
REPORTED = re.compile(r"\b(?:teach|train|study|learn|attend|ask whether|document whether|record whether|investigate whether|check whether the (?:right|protection)|assess whether the (?:right|protection)|"
                      r"discuss whether|debate whether|consider whether to|describe how to|explain how to|"
                      r"training materials?|syllabus|workshop|instructional manual)\b", re.I)
COORDINATE = re.compile(r"(?:,?\s+)(?:and|while|whereas|but)\s+(?=(?:(?:the|an?|each|any|every) )?"
                        r"(?:[\w'-]+ ){0,3}(?:must|shall|should|could|may|has to|is required to)\b)", re.I)


@dataclass(frozen=True)
class Reading:
    supports: re.Pattern
    denies: re.Pattern
    positive: str
    negative: str


def _patterns(*patterns):
    return re.compile("|".join(f"(?:{pattern})" for pattern in patterns), re.I)


RULES = {
    ("Q1", "a restriction linked to a protected interest"): Reading(
        _patterns(
            CONSENT,
            rf"{CONSTRAINT}{NEAR}{PURPOSE}{NEAR}{INTEREST}",
            rf"{PURPOSE}{NEAR}{INTEREST}{NEAR}{CONSTRAINT}",
            rf"{CONSTRAINT}{NEAR}(?:only (?:if|when)|unless){NEAR}{INTEREST}{NEAR}(?:protected|safeguarded|preserved|secured)",
            rf"{CONSTRAINT}{NEAR}(?:only (?:if|when)|unless){NEAR}(?:consent|permission) (?:of|from) {NEAR}{CLAIMANT}",
            rf"{CONSTRAINT}{NEAR}so (?:that )?{NEAR}(?:cannot|can no longer|nobody can|no one can) {NEAR}(?:locate|track|harass|identify|harm|follow) {NEAR}{CLAIMANT}",
        ),
        _patterns(
            rf"{BURDEN}{FAR}(?:need not|does not have to|is not required to) (?:protect|safeguard){NEAR}(?:{INTEREST}|human interest)",
            rf"{CONSTRAINT}{NEAR}(?:even if|regardless of whether){NEAR}{INTEREST}{NEAR}(?:violated|endangered|unprotected|compromised)",
            rf"(?:disclaims? protecting|does not (?:serve|protect)|serves no){NEAR}"
            rf"(?:human|personal|patient|student|resident|worker|individual) interests?{NEAR}(?:limit|ban|{BURDEN})",
        ),
        "The restriction is tied to a stated protection for people.",
        "The text expressly dispenses with protecting the interest when the restriction applies.",
    ),
    ("Q1", "equally enforceable protection"): Reading(
        _patterns(
            rf"{SAFEGUARD}{NEAR}(?:same|equal|equivalent){NEAR}(?:enforceab\w*|binding effect|legal force|remedial force){NEAR}(?:as|to) {NEAR}{BURDEN}",
            rf"{SAFEGUARD}{NEAR}(?:as enforceable as|enforced on the same terms as){NEAR}{BURDEN}",
            rf"(?:enforce|compel){NEAR}{SAFEGUARD}{NEAR}(?:same (?:terms|forum|procedure|tribunal|court)|same way){NEAR}(?:enforc\w*|compel){NEAR}{BURDEN}",
            rf"{CLAIMANT}{NEAR}(?:may|can|is entitled to) (?:enforce|obtain a binding order for){NEAR}{SAFEGUARD}"
            rf"{NEAR}(?:same {ENFORCEMENT_FORUM}|same terms){NEAR}(?:enforc\w*|compel){NEAR}{BURDEN}",
            rf"(?:both|each){NEAR}(?:enforceable right|binding order){FAR}{BURDEN}{NEAR}(?:or|and){NEAR}{SAFEGUARD}",
        ),
        _patterns(
            rf"{SAFEGUARD}{NEAR}(?:cannot be enforced|is unenforceable|is (?:only )?advisory|has (?:no|less) legal force){NEAR}(?:whereas|while|unlike|than){NEAR}{BURDEN}",
            rf"(?:must|can|may) (?:compel|enforce){NEAR}{BURDEN}{FAR}(?:but|whereas|while){NEAR}"
            rf"(?:barred|prohibited) from enforcing{NEAR}{SAFEGUARD}",
            rf"{BURDEN}{NEAR}(?:is binding|can be enforced|is enforceable){NEAR}(?:but|whereas|while){NEAR}{SAFEGUARD}{NEAR}(?:advisory|unenforceable|cannot be enforced)",
            rf"{CLAIMANT}{NEAR}(?:barred|prohibited) from enforcing{NEAR}{SAFEGUARD}{FAR}(?:restriction|freeze|suspension|charge|order)",
        ),
        "The protection and the restriction have expressly comparable enforcement.",
        "The provision gives the paired protection weaker enforcement.",
    ),
    ("Q1", "remedy when the protection fails"): Reading(
        _patterns(
            rf"{BREACH}{NEAR}{SAFEGUARD}{NEAR}(?:have|trigger|give rise to|carry|entitl\w* to){NEAR}{RELIEF}",
            rf"(?:if|when|where|whenever|following|upon|after)\b{NEAR}(?:{BREACH}{NEAR}{SAFEGUARD}|{SAFEGUARD}{NEAR}{BREACH}){FAR}(?:{DUTY_WORD}|is entitled to|has the right to){NEAR}(?:{RELIEF}|{REPAIR})",
            rf"(?:if|when|whenever|once){NEAR}(?:{CLAIMANT}{NEAR}(?:overcharged|wrongly denied)|(?:promised|required) (?:interview|notice|hearing){NEAR}{BREACH}){FAR}(?:must|shall){NEAR}{REPAIR}",
            rf"{CLAIMANT}{NEAR}(?:may appeal|may claim|is entitled to|has the right to){NEAR}(?:{RELIEF}{NEAR})?(?:when|if|following|after|for a breach of){NEAR}(?:{SAFEGUARD}|deni\w*|refus\w*)",
        ),
        _patterns(
            rf"(?:no (?:right to|access to)|no|not entitled to|cannot (?:claim|seek|obtain)){NEAR}{RELIEF}{FAR}(?:when|if|even after|following|for){NEAR}(?:{SAFEGUARD}{NEAR}{BREACH}|{BREACH}{NEAR}{SAFEGUARD})",
            rf"(?:{BREACH}{NEAR}{SAFEGUARD}|{SAFEGUARD}{NEAR}{BREACH}){FAR}(?:no (?:right to|access to)|no|not entitled to|cannot (?:claim|seek|obtain)){NEAR}{RELIEF}",
        ),
        "A failure of the stated protection triggers a remedy for the affected party.",
        "The text expressly withholds relief following the failure.",
    ),
    ("Q2", "consideration of the smallest affected actor"): Reading(
        _patterns(
            rf"{ASSESS}{NEAR}{COST}{NEAR}(?:on|for|to|of) {NEAR}{SMALLEST}",
            rf"{ASSESS}{NEAR}(?:whether|how|if|impact on|effect on|burden on){NEAR}{SMALLEST}{FAR}{COST}",
            rf"{SMALLEST}{NEAR}(?:must|shall) be able to (?:afford|meet|satisfy|comply with){NEAR}"
            rf"(?:fees?|requirements?|dut(?:y|ies)|standards?|burdens?|costs?)\b",
            rf"{ASSESS}{NEAR}{SMALLEST}(?:'s|’s|s'){NEAR}{COST}",
        ),
        _patterns(
            rf"(?:exclude|omit|ignore|disregard){NEAR}{SMALLEST}{NEAR}(?:from|when|in){NEAR}(?:assess\w*|estim\w*|consider\w*|calculat\w*){NEAR}{COST}",
            rf"(?:need not|must not|shall not|is not required to) {ASSESS}{NEAR}(?:{SMALLEST}{NEAR}{COST}|{COST}{NEAR}{SMALLEST})",
        ),
        "The decision maker must examine the burden on the smallest covered actor.",
        "The decision maker is expressly excused from or barred from considering that burden.",
    ),
    ("Q2", "reasoning that applies across comparable actors"): Reading(
        _patterns(
            rf"(?:same|common|identical|consistent|uniform) {METHOD}{NEAR}(?:apply|used|applied|for|across){NEAR}{UNIVERSAL}{NEAR}{COMPARABLE}",
            rf"(?:apply|use|decide|judge){NEAR}(?:same|common|identical|consistent|uniform) {METHOD}{NEAR}(?:for|to|across|in){NEAR}{COMPARABLE}",
            rf"{UNIVERSAL}{NEAR}{COMPARABLE}{FAR}(?:same|common|identical|uniform) (?:(?:risk|governance|evacuation|eligibility|safety|admission) )?{METHOD}",
            rf"(?:same|identical|equivalent){NEAR}(?:risks?|circumstances?){NEAR}"
            rf"(?:decide|judge|assess){NEAR}(?:on that (?:risk|basis) alone|by the same {METHOD}){NEAR}"
            rf"(?:every|all|each){NEAR}{COMPARABLE}",
            rf"(?:every|all|each) {ACTORS} (?:facing|with|posing) the same{NEAR}(?:risk|danger|circumstances?){FAR}(?:use|apply) the same (?:(?:risk|governance|evacuation|eligibility|safety|admission) )?{METHOD}",
        ),
        _patterns(
            rf"{COMPARABLE}{FAR}(?:different|separate|unequal) {METHOD}{NEAR}(?:without (?:grounds|justification)|solely (?:because|on)|based only on)",
            rf"(?:same|identical|equivalent) risks?{FAR}(?:different|separate|unequal) {METHOD}{NEAR}(?:solely because|based only on|without justification)",
            rf"(?:need not|must not|shall not) (?:apply|use) (?:the )?same {METHOD}{NEAR}{COMPARABLE}",
        ),
        "The provision carries the same decision reasoning across comparable cases.",
        "The provision expressly abandons common reasoning in comparable cases.",
    ),
    ("Q2", "justified exceptions"): Reading(
        _patterns(
            rf"{WAIVER}{NEAR}(?:must|shall|requires?|only (?:if|when|after)|conditional on){NEAR}(?:documented {GROUNDS}|{RECORD}{NEAR}{GROUNDS})",
            rf"{DUTY_WORD} {RECORD}(?: (?:in writing|publicly))? (?:the |a )?{GROUNDS} (?:for|behind|supporting|underlying) (?:(?:each|every|any|the|this|a|an|proposed|permitted|requested) ){{0,3}}{WAIVER}",
            rf"(?:for|before|to grant) {NEAR}{WAIVER}{NEAR}(?:must|shall) {RECORD}{NEAR}(?:why|grounds?|reasons?|risk|basis)",
            rf"no {WAIVER}{NEAR}(?:without|unless){NEAR}(?:documented {GROUNDS}|{RECORD}{NEAR}{GROUNDS})",
            rf"{WAIVER}{NEAR}(?:requires?|must (?:have|include|state|rest on)) (?:an? |the )?"
            rf"(?:specific|documented|written|risk[- ]based|principled) {GROUNDS}",
            rf"(?:grant|make|approve){NEAR}{WAIVER}{NEAR}only (?:if|when|after){NEAR}(?:{RECORD}{NEAR}(?:risk|why|{GROUNDS})|justif\w*)",
        ),
        _patterns(
            rf"{WAIVER}{NEAR}(?:without (?:giving |stating |documenting |recording )?(?:any )?{GROUNDS}|need not be justified|requires? no {GROUNDS})",
            rf"(?:need not|must not|shall not|not required to) (?:justify|document|explain|give reasons for){NEAR}{WAIVER}",
            rf"{WAIVER}{NEAR}(?:as of right|automatically){NEAR}(?:regardless of|without considering) (?:risk|the circumstances|the grounds)",
        ),
        "A departure from the ordinary rule depends on stated grounds.",
        "An exception is expressly allowed without substantive reasons.",
    ),
}


# Certain constructions make the grammatical direction clear without "must".
# The verb immediately governed by the prohibition matters. Banning use of an
# impact assessment is different from banning a decision made without one.
FORBID = (r"(?:forbidden|barred|prohibited) (?:to |from )|(?:shall|must|may) not |"
          r"(?:must|shall) (?:never|not) |(?:cannot|need not) ")
SMALL_ENTERPRISE = (rf"(?:{SMALLEST}|\bsmall (?:entities|businesses|enterprises|firms|providers|employers|operators|organisations|organizations)\b|"
                    r"\b(?:one|single)[- ]person [\w-]+(?: groups?| businesses?| operations?)\b)")
FORBIDDEN_BURDEN = _patterns(
    rf"\b(?:{FORBID})(?:assess(?:ing)?|consider(?:ing)?|account(?:ing)? for|weigh(?:ing)?|examin(?:e|ing)){NEAR}"
    rf"(?:{COST}{FAR}{SMALL_ENTERPRISE}|{SMALL_ENTERPRISE}{NEAR}{COST})")
REQUIRED_SMALL_IMPACT = _patterns(
    rf"\b(?:must|shall) (?:also )?(?:contain|include|identify|assess|consider|examine){FAR}(?:alternatives?|options?|measures?){FAR}"
    rf"(?:reduce|minimi[sz]e|mitigate) (?:any |the )?(?:significant )?(?:economic |financial )?(?:burden|impact|cost)s?"
    rf"(?: of (?:the |a )?(?:proposed |new |draft )?(?:rule|measure|policy|standard))? (?:on|for) {SMALL_ENTERPRISE}",
    rf"(?:assess|consider|estimate|weigh|record){NEAR}{COST} (?:on|for) {SMALL_ENTERPRISE}")
IMPARTIAL = _patterns(
    r"\b(?:all|each|every) [^.;|]{1,85}? (?:shall|must) be (?:treated|assessed|judged|evaluated) "
    r"(?:fairly and impartially|impartially|on their merits|on (?:the )?same grounds)\b",
    rf"\b(?:all|every|each){NEAR}{ACTORS}{FAR}(?:same|common|uniform) (?:eligibility |risk |safety )?{METHOD}",
)
PASSIVE_BURDEN = _patterns(
    rf"{COST} (?:on|for|to|of) (?:the |each |a )?{SMALL_ENTERPRISE}{NEAR}(?:shall|must) be "
    r"(?P<negative>excluded|ignored|omitted|disregarded|assessed|evaluated|estimated|examined)\b")
WAIVER_CONDITION = _patterns(
    rf"(?:cannot|(?:must|may|shall) not) (?:grant|approve|permit){NEAR}{WAIVER} (?:unless|until|without){NEAR}"
    rf"(?:{RECORD}{NEAR}{GROUNDS}|documented {GROUNDS})")
INCONSISTENT = _patterns(
    rf"(?:otherwise )?(?:comparable|identical|equivalent) (?:entries|cases|applications|applicants|requests)\b{FAR}"
    rf"(?:incompatible|different|conflicting) (?:{METHOD}|rationales?){NEAR}(?:solely because|without justification|by personal preference)")
RELIEF_AUTHORITY = _patterns(
    rf"(?:court|tribunal|panel|authority|officer){NEAR}(?:finds?|rules?|determines?){NEAR}(?:unlawful|in breach|violated){NEAR}"
    rf"(?:it|the court|the tribunal|the panel) (?:may|can|must|shall) (?:grant|award|order){NEAR}(?:relief|{RELIEF})",
    rf"(?:in (?:case|the event) of|for|if|when){NEAR}(?:{BREACH}{NEAR}{SAFEGUARD}|{SAFEGUARD}{NEAR}{BREACH}){NEAR}"
    rf"(?:the |a |an )?(?:court|tribunal|panel) (?:may|can|must|shall) (?:grant|award|order){NEAR}(?:relief|{RELIEF})")
RELIEF_BARRED = _patterns(
    rf"(?:{SAFEGUARD}{NEAR}{BREACH}|{BREACH}{NEAR}{SAFEGUARD}){FAR}"
    rf"\b(?:no (?:court|board|tribunal|administrator)(?: or [a-z]+)? (?:may|can)|(?:court|tribunal) (?:cannot|may not)) "
    rf"(?:grant|award|order){NEAR}(?:relief|{RELIEF})")
NO_GROUNDS = _patterns(
    r"\b(?:set aside|waive|suspend|disapply) (?:the |an? )?[^.;|]{0,35}(?:rule|condition|requirement)\b"
    r"[^.;|]{0,100}\b(?:owes no|need not give (?:an?|any)|without (?:an?|any)) (?:account|reasons?|justification)\b",
    rf"{WAIVER}{NEAR}(?:without having to (?:explain|justify)|(?:is|are) exempt from (?:giving|recording) (?:reasons?|grounds))")
PROTECTIVE_LIMIT = _patterns(
    rf"\b(?:shall be no|shall not|may not|must not|no [\w'-]+ may) (?:interfer\w*|intrud\w*|disclos\w*|monitor\w*)"
    rf"[^.;|]{{0,160}}?\bexcept\b[^.;|]{{0,170}}?\bnecessary\b[^.;|]{{0,220}}?\b(?:for the (?:protection|prevention) of|in the interests? of)"
    rf"[^.;|]{{0,120}}?{INTEREST}")
# These predicates link the responsible party, the trigger, and the relief.
# Fees payable to the government and reports about a breach do not satisfy them.
PERSON_HARMED = (r"(?:aggrieved|injured|affected|harmed|wronged) (?:applicants?|part(?:y|ies)|persons?|"
                 r"consumers?|claimants?|employees?|workers?|individuals?|residents?|patients?|tenants?|customers?)")
NONCOMPLIANCE = (r"(?:fails? to (?:comply with|observe|perform|meet)|breaches?|violates?|"
                 r"is found (?:in breach of|to have violated))")
DAMAGES = r"(?:damages|compensation|reimbursement|repayment|restitution|restoration|refund)"
COMPENSABLE_LOSS = _patterns(
    rf"\b{NONCOMPLIANCE} (?:a |an |any |the |this )?(?:requirement|obligation|right|duty|safeguard|protection|provision)s?\b"
    rf"[^.;|]{{0,100}}?\b(?:shall|must|will) (?:be liable to (?:the |each |any )?{PERSON_HARMED} for "
    rf"(?:(?:any|the|actual|proven|resulting|punitive) ){{0,3}}{DAMAGES}|"
    rf"(?:(?:compensate|reimburse|repay) (?:the |each |any )?{PERSON_HARMED}))")
DISALLOWED_COMPENSATION = _patterns(
    rf"\b{NONCOMPLIANCE} (?:a |an |any |the |this )?(?:requirement|obligation|right|duty|safeguard|provision)s?"
    rf"[^.;|]{{0,110}}?\b(?:shall not|cannot|must not|may not) be (?:held )?liable to (?:the |any )?{PERSON_HARMED} for "
    rf"(?:(?:any|actual|proven|resulting) ){{0,3}}{DAMAGES}",
    rf"\bno (?:[\w'-]+ ){{1,3}}who {NONCOMPLIANCE} [^.;|]{{0,60}}? (?:shall|can|may) be liable to "
    rf"(?:the |any )?{PERSON_HARMED} for (?:(?:any|actual|proven|resulting) ){{0,3}}{DAMAGES}")
PARTY_HAS_ACTION = _patterns(
    rf"{CLAIMANT} (?:who|whose) [^.;|]{{0,65}}?(?:{SAFEGUARD} (?:was |is |has been )?{BREACH}|"
    rf"{BREACH} (?:a |the |an? |their )?{SAFEGUARD})\b[^.;|]{{0,40}}?\b(?:may|can|is entitled to|has the right to) "
    rf"(?:bring|commence|pursue) (?:an? )?(?:action|claim|proceeding) (?:to recover|for) "
    rf"(?:(?:actual|proven|resulting) )?{DAMAGES}\b")
COLLECTIVE_PARITY = _patterns(
    r"\b(?:either )?in (?:a |an |their |his |her )?individual capacity or as (?:a |an )?member of (?:a |the )?class\b",
    r"\b(?:whether|regardless of whether) (?:the |an? )?[^.;|]{0,35}?(?:files?|acts?|proceeds?|brings? [\w ]+) "
    r"(?:individually|alone) or (?:as part of|as a member of|in) (?:a |the )?(?:class|group)\b")
CORRECTIVE_ORDER = _patterns(
    r"\b(?:in|when|on|upon) (?:granting|awarding) (?:a |any |the |judicial )?(?:relief|redress|remedy)\b"
    r"[^.;|]{0,150}\b(?:court|tribunal|panel|authority) (?:shall|must) (?:order|require|direct)\b"
    r"[^.;|]{0,65}\b(?:corrective action|reinstatement|restitution|restoration|correction|compensation)\b")
CORRECTED_OUTCOME = _patterns(
    r"\b(?:if|when|where) (?:the )?(?:evidence|review|investigation|hearing) "
    r"(?:establishes|confirms|demonstrates|finds) (?:(?:the|an?|material|significant) ){0,2}(?:error|breach|violation)\b"
    r"[^.;|]{0,100}\b(?:decision|award|ruling|payment|order) (?:shall|must) be (?:reversed|revised|reinstated|corrected|restored)\b",
    r"\b(?:reversal|revision|correction|restoration) of (?:a |the |an? )?(?:prior |previous |initial |earlier )?"
    r"(?:decision|award|ruling)\b[^.;|]{0,100}\b(?:error|breach|violation)\b[^.;|]{0,80}"
    r"(?:takes effect from|has the same effect as if|is effective (?:as )?of)\b")
PRIVATE_ROUTE_EXCLUDED = _patterns(
    r"\b(?:this (?:section|provision|requirement)|these (?:provisions|requirements)) (?:shall|must|can|may) "
    r"(?:only be enforced|be enforced exclusively)\b[^.;|]{0,190}\bby (?:the )?(?:(?:public|federal|regulatory|designated|state) )?"
    r"(?:agenc(?:ies|y)|officials?|regulators?|authorit(?:y|ies))\b",
    r"\b(?:no|neither) (?:private |civil )?(?:action|claim|proceeding) (?:may|can|shall) be "
    r"(?:brought|maintained|pursued)\b[^.;|]{0,95}\b(?:breach|violation|noncompliance|failure to comply)\b")
ENFORCEMENT_EXCEPTION = _patterns(
    r"\b(?:deferr\w*|suspend\w*|stay(?:ing)?|withhold\w*) (?:the )?(?:enforcement|application|operation) "
    r"of (?:the |this |a |an? )?(?:rule|order|restriction|sanction)\b[^.;|]{0,120}\bunless (?:the |an? )?"
    r"(?:court|tribunal|board|authority|panel) (?:finds?|determines?|certifies) that (?:continued |further |immediate )?"
    r"(?:enforcement|application|operation)\b[^.;|]{0,70}\b(?:public interest|necessary to|needed to|essential for)\b")
CONDITIONAL_DEPARTURE = _patterns(
    r"\b(?:may|can) (?:terminate|suspend|discontinue|waive|dispense with|omit) (?:an? |the |further )?"
    r"(?:reinvestigation|investigation|inquiry|review|hearing|inspection|requirement)\b[^.;|]{0,135}"
    r"\b(?:only )?(?:if|when|after) (?:the |an? )?(?:agency|officer|board|authority|tribunal|office|panel) "
    r"(?:reasonably |formally |properly )?(?:finds|determines|certifies|demonstrates) that\b"
    r"[^.;|]{0,110}\b(?:frivolous|irrelevant|duplicative|unnecessary|disproportionate|unfounded|"
    r"manifestly excessive|no material risk)\b")
SMALL_SCOPE = (r"(?:a (?:significant|substantial|considerable) (?:number|proportion) of )?(?:such |the |those )?"
               + SMALL_ENTERPRISE)
SMALL_IMPACT = (r"(?:significant |material |disproportionate )?(?:economic |financial |administrative |compliance )?"
                r"(?:impact|burden|cost)s?\b(?: of (?:the |these |those |a )?(?:proposed |new )?"
                r"(?:rules?|duties|polic(?:y|ies)|requirements?|measures?))? (?:on|upon|for) "+SMALL_SCOPE)
CERTIFIED_SMALL_IMPACT = _patterns(
    r"\b(?:(?:shall|do|does|will) not apply|may (?:be waived|be omitted|grant (?:an? )?(?:exemption|waiver)))\b[^.;|]{0,115}\bif\b[^.;|]{0,75}\b(?:certifies|finds|determines) that\b"
    r"[^.;|]{0,170}\b"+SMALL_IMPACT)
REVIEW_SMALL_IMPACT = _patterns(
    r"\b(?:shall|must) (?:prepare|publish|carry out|conduct|undertake)\b[^.;|]{0,135}\b(?:assessment|review|analysis)"
    r" of (?:the |those |any |existing )?(?:rules?|requirements?|polic(?:y|ies)|measures?)\b[^.;|]{0,100}\b"+SMALL_IMPACT,
    r"\b(?:purpose|objective) of (?:the |such |this )?(?:review|assessment|analysis) (?:shall|must) be\b"
    r"[^.;|]{0,235}\b(?:minimi[sz]e|reduce|mitigate) (?:any |the )?"+SMALL_IMPACT)
QUANTITY = (r"(?:\d[\d,]*|(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
            r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|"
            r"sixty|seventy|eighty|ninety|hundred|thousand|and)[ -]?){1,8}")
LOW_VOLUME = (r"(?:not (?:act on |handle |receive |process )?more than|no more than|fewer than|less than|at most|up to) "
              +QUANTITY+r"\s*(?:applications?|transactions?|employees?|staff|submissions?|cases?|accounts?)\b")
REDUCED_PROCEDURE = (r"(?:verbal|oral|simplified|short[- ]form|abbreviated|less frequent|annual) "
                     r"(?:statements?|notices?|notifications?|procedures?|forms?|filings?|reports?)\b")
REGULATED_PARTY = r"(?:creditors?|providers?|firms?|operators?|organi[sz]ations?|employers?|business(?:es)?|offices?|enterprises?)"
VOLUME_ACCOMMODATION = _patterns(
    rf"\b(?:requirements?|duties|obligations?)\b{FAR}(?:may|can) be (?:met|fulfilled|satisfied|discharged) "
    rf"(?:by|through|using) {REDUCED_PROCEDURE}{NEAR}(?:in the case of|by|for|from|where|when) "
    rf"(?:(?:a|an|any|the|small|covered|regulated) ){{0,3}}{REGULATED_PARTY}{NEAR}{LOW_VOLUME}",
    rf"\b{REGULATED_PARTY} (?:with|handling|processing|receiving) {LOW_VOLUME}"
    rf"{NEAR}(?:may|can) (?:use|give|submit|file) (?:an? )?{REDUCED_PROCEDURE}")


PAIRED_ENFORCEMENT = _patterns(
    rf"\b(?:both )?(?:{SAFEGUARD} (?:and|as well as) (?:the |its |corresponding |paired )*{BURDEN}|"
    rf"{BURDEN} (?:and|as well as) (?:the |its |corresponding |paired )*{SAFEGUARD}) "
    r"(?:are|shall be|must be|can be|may be) (?:equally enforceable|enforced on (?:the )?(?:same|identical|equal) terms|"
    r"enforceable (?:in|on|through) (?:the )?(?:same|identical) (?:terms|procedure))\b")
INQUIRY = re.compile(r"\b(?:report|establish|investigate|study|record|check|determine|ask|examine|debate) "
                     r"(?:only )?whether\b|\bif (?:later |subsequently )?adopted\b", re.I)


def _affected_party_reading(component, part):
    """Match the entitlement or duty to its actual beneficiary and condition."""
    if component == "remedy when the protection fails":
        denied = DISALLOWED_COMPENSATION.search(part)
        if denied:
            if CONDITIONAL_DENIAL.search(part):
                return REVIEW, "A condition limits the denial of compensation to the aggrieved party."
            return DENIAL, "The provision bars damages against the stated respondent for this breach."
        if PARTY_HAS_ACTION.search(part):
            return SUPPORT, "A person whose stated safeguard is breached may bring a claim for the specified redress."
        if COMPENSABLE_LOSS.search(part):
            return SUPPORT, "A breach makes the responsible party liable to the aggrieved person for the specified loss."
        if CORRECTIVE_ORDER.search(part):
            return SUPPORT, "If the adjudicator grants relief, it must order corrective action. Relief still depends on that decision."
        if CORRECTED_OUTCOME.search(part):
            return SUPPORT, "Established error requires correction of the earlier outcome or restoration to its earlier effective date."
        if PRIVATE_ROUTE_EXCLUDED.search(part):
            return DENIAL, "Enforcement of this provision is confined to the named public authorities. This finding concerns the private enforcement route."
    if component == "equally enforceable protection" and PAIRED_ENFORCEMENT.search(part):
        return SUPPORT, "The restriction and its paired protection can be enforced on expressly equal terms."
    if component == "consideration of the smallest affected actor":
        if CERTIFIED_SMALL_IMPACT.search(part):
            return SUPPORT, "Using this exemption requires a finding about the rule's impact on the stated small entities."
        if REVIEW_SMALL_IMPACT.search(part):
            return SUPPORT, "The required review addresses effects on the specified small entities."
        volume = VOLUME_ACCOMMODATION.search(part)
        if volume:
            if re.search(r"\bno (?:[\w-]+ ){0,3}$", part[:volume.start()], re.I):
                return REVIEW, "The low-volume procedure is restricted. Check what accommodation is actually available."
            return SUPPORT, "A lower-volume group can satisfy the same requirement through a stated alternative procedure."
    if component == "reasoning that applies across comparable actors":
        if (COMPENSABLE_LOSS.search(part) and COLLECTIVE_PARITY.search(part)
                and not DISALLOWED_COMPENSATION.search(part)):
            return SUPPORT, "The stated liability for the same breach applies to an individual claimant and a member of a class."
    if component == "justified exceptions":
        if ENFORCEMENT_EXCEPTION.search(part):
            return SUPPORT, "Continuing enforcement is an exception which requires the stated finding from the adjudicator."
        if CONDITIONAL_DEPARTURE.search(part):
            return SUPPORT, "The stated departure depends on a substantive finding about the particular matter."
    return None


# Cross-sentence readings below deliberately require a named antecedent and
# an explicit reference to its safeguard, certification or enforcement right.
CLAUSE_BOUNDARY = re.compile(r"(?<=[.;!?])\s+")


# A statutory list can split a single sentence. Require the same affected
# decision or loss in the lead and operative continuation, and its named route
# or benefit. The enumerator alone carries no documentary force.
NUMBERED_ITEM = re.compile(r"\s+(?:and\s+|or\s+)?\((?:[a-z]|\d+|[ivx]{1,4})\)\s+", re.I)
CLAIM_DECISION = _patterns(
    r"\b(?:decision|action|order|determination)\b[^.;|]{0,105}\b(?:allowing or denying|denying|refusing|rejecting) "
    r"(?:a |an |the |their )?(?:payment|benefit|claim|application|entitlement)\b")
OUTSIDE_REVIEW_BAR = _patterns(
    r"\b(?:not subject to review|not reviewable|cannot be reviewed) by (?:another|any other|an external) "
    r"(?:official|authority|tribunal|court)\b",
    r"\b(?:not subject to|excluded from) (?:judicial|external) review\b")
WORKER_LOSS = _patterns(
    r"\b(?:employee|worker|claimant)\b[^.;|]{0,240}\b(?:is |was |has been )?found\b[^.;|]{0,140}"
    r"\b(?:unjustified|wrongful|unwarranted|unlawful)\b[^.;|]{0,140}\b(?:reduction|withdrawal|loss|withholding) "
    r"of (?:all or part of )?(?:their |the |his |her )?(?:pay|wages|benefits)\b")
RESTORE_PAY = _patterns(
    r"\b(?:an? )?amount equal to\b[^.;|]{0,100}\b(?:pay|wages|benefits)\b[^.;|]{0,95}"
    r"\b(?:otherwise|normally|would have)\b[^.;|]{0,35}\b(?:earned|received|paid)\b",
    r"\b(?:lost|foregone|withheld) (?:pay|wages|benefits)\b")


def _linked_redress(text):
    items = NUMBERED_ITEM.split(text)
    if len(items) < 3:
        return None
    # Nested initial markers can produce a short lead. Only the immediately
    # preceding two substantive list elements can bind the final element.
    lead, middle, end = items[-3:]
    if CLAIM_DECISION.search(lead) and re.search(r"\bfinal and (?:binding|conclusive)\b", middle, re.I) and OUTSIDE_REVIEW_BAR.search(end):
        return DENIAL, "The stated payment or benefit decision is final for the external review route named here. Internal reconsideration is a separate question."
    if (WORKER_LOSS.search(lead) and re.search(r"\b(?:is|shall be) entitled,? on correction of (?:the|that|such) [^.;|]{0,45},? to receive\b", middle, re.I)
            and RESTORE_PAY.search(end)):
        return SUPPORT, "When the identified personnel decision is corrected, the affected person is entitled to the stated restoration of pay."
    return None


def read_linked_relation(criterion, component, text):
    if criterion == "Q1" and component == "remedy when the protection fails":
        return _linked_redress(text)
    clauses = CLAUSE_BOUNDARY.split(text)
    if not 2 <= len(clauses) <= 3:
        return None
    first, second = clauses[:2]
    if criterion == "Q1" and component == "equally enforceable protection":
        entitled = re.search(r"^((?:[\w\x27-]+ ){0,4}[\w\x27-]+) (?:can|may) (?:enforce|compel performance of) (?:the |a |an )?(?:promised |paired )?(safeguard|protection|right)\b", first, re.I)
        barred = re.search(r"^((?:[\w\x27-]+ ){0,4}[\w\x27-]+) (?:have|has) no standing to enforce (?:that|the same) (safeguard|protection|right)\b", second, re.I)
        if entitled and barred and entitled[2].casefold() == barred[2].casefold() and entitled[1].casefold() != barred[1].casefold():
            return DENIAL, "A class of affected parties is denied standing to enforce the protection another class can enforce."
    if criterion == "Q2" and component == "justified exceptions":
        certification = re.search(r"\b(?:shall not apply|is exempt|may waive|may depart)\b.{0,125}?\bif\b.{0,75}?\b(?:certif\w*|determin\w*|finds?) that\b", first, re.I)
        basis = re.search(r"\b(?:such|that|the same) (certification|determination|finding)\b.{0,200}?\b(?:factual basis|documented reasons|grounds for (?:it|such|the))\b", second, re.I)
        if certification and basis and re.search(r"\b(?:must|shall) (?:publish|state|provide|record)\b", second, re.I):
            return SUPPORT, "The departure depends on a stated finding, and the decision maker must publish its factual basis."
    return None


PAIRED_INTEREST = re.compile(
    r"\b(?:every|each) (?:provision|restriction|constraint|prohibition) "
    r"(?:(?:is (?:presented|expressed) in (?:paired|coupled) form:\s*"
    r"(?:a|the) (?:constraint|restriction)[^.;|]{0,105},\s*paired with (?:an? |the )?"
    r"(?:enablement|protection|safeguard)(?: provision)? (?:identifying|specifying))|"
    r"(?:(?:shall|must) (?:identify|specify|name))) "
    r"(?:the |a )?(?:specific )?(?:human |individual )?(?:right|interest) "
    r"(?:(?:that|which) )?(?:it|(?:the|that) (?:restriction|constraint|prohibition)) "
    r"(?:protects|secures|safeguards)\b", re.I)


def _specific_reading(criterion, component, part):
    if criterion == "Q1":
        if component == "a restriction linked to a protected interest" and PAIRED_INTEREST.search(part):
            return SUPPORT, "The provision pairs each restriction with identification of the specific interest it protects."
        if component == "a restriction linked to a protected interest" and PROTECTIVE_LIMIT.search(part):
            return SUPPORT, "Interference with the right is barred except on stated grounds of necessity protecting a named interest."
        if component == "remedy when the protection fails":
            if RELIEF_BARRED.search(part):
                return DENIAL, "Even a finding of breach does not give the named body authority to grant relief."
            if RELIEF_AUTHORITY.search(part):
                return SUPPORT, "A finding of breach opens a route to relief from the decision maker named in the passage."
    if criterion == "Q2":
        if component == "consideration of the smallest affected actor":
            passive = PASSIVE_BURDEN.search(part)
            if passive:
                if passive["negative"].lower() in {"excluded", "ignored", "omitted", "disregarded"}:
                    return DENIAL, "The burden on small actors is expressly excluded from the assessment."
                return SUPPORT, "The provision requires examination of the burden on small affected actors."
            prohibited = FORBIDDEN_BURDEN.search(part)
            if prohibited:
                lead = part[:prohibited.start()]
                if (re.search(r"\b(?:not|never|no longer) (?:expressly )?$", lead, re.I)
                        or re.search(r"\bno [\w\x27-]+ (?:is|are) $", lead, re.I)
                        or re.match(r"^\s*(?:if|whether|assuming)\b", lead, re.I) and "," not in lead):
                    return REVIEW, "The prohibition is negated or assumed. Check the actual assessment requirement."
                return DENIAL, "The decision maker is expressly barred from considering the burden on small affected actors."
            if REQUIRED_SMALL_IMPACT.search(part) and OPERATIVE.search(part):
                return SUPPORT, "The decision maker must examine or reduce the burden of the rule on small regulated actors."
        if component == "reasoning that applies across comparable actors":
            if INCONSISTENT.search(part):
                return DENIAL, "The rule expressly allows conflicting grounds for otherwise comparable cases."
            if IMPARTIAL.search(part) and not re.search(r"\b(?:not|never) be (?:treated|assessed|judged|evaluated) (?:fairly|impartially|on their merits)", part, re.I):
                return SUPPORT, "The same impartial decision standard applies to the entire stated class."
        if component == "justified exceptions":
            if WAIVER_CONDITION.search(part):
                if re.search(r"\b(?:no|fabricated|unrelated) (?:grounds|reasons|justification)\b", part, re.I):
                    return REVIEW, "The wording qualifies the grounds the exception would require."
                return SUPPORT, "The decision maker cannot grant the exception until it gives reasons."
            if NO_GROUNDS.search(part):
                return DENIAL, "The decision maker may set the ordinary rule aside without explaining the departure."
    return None


def _scope_parts(text):
    """A coordinated subject has just one governing verb (e.g. buyers and sellers shall)."""
    start = 0
    for boundary in COORDINATE.finditer(text):
        before = text[start:boundary.start()]
        if OPERATIVE.search(before) or re.search(r"\b(?:can|may|might|could|forbidden|barred|denied|cannot|need not)\b", before, re.I):
            yield before
            start = boundary.end()
    yield text[start:]


def read_relation(criterion: str, component: str, text: str) -> tuple[str, str] | None:
    """Read a single extracted clause; caller retains its original evidence span."""
    rule = RULES.get((criterion, component))
    if rule is None or len(text) > 1600:
        return None
    findings = {}
    for part in _scope_parts(text):
        operative = _affected_party_reading(component, part)
        if operative:
            if REPORTED.search(part) or INQUIRY.search(part) or re.search(r"\b(?:suggests?|recommends?|proposes?|hypothesises?) (?:that|the following)\b", part, re.I):
                findings[REVIEW] = "Check whether the stated relationship is adopted or merely discussed."
            else:
                findings[operative[0]] = operative[1]
            continue
        specific = _specific_reading(criterion, component, part)
        if specific:
            if REPORTED.search(part) or ADVISORY.search(part):
                findings[REVIEW] = "Check whether the document adopts the stated relationship."
            else:
                findings[specific[0]] = specific[1]
            continue
        positive = rule.supports.search(part)
        negative = rule.denies.search(part)
        if not (positive or negative):
            continue
        power_pattern = RIGHTS_OR_POWERS.get(component)
        explicit_power = bool(power_pattern and power_pattern.search(part))
        if REPORTED.search(part):
            findings[REVIEW] = "The relationship is described as a topic of instruction or inquiry."
        elif negative and CONDITIONAL_DENIAL.search(part):
            findings[REVIEW] = "The denial has an exception or deadline that limits its reach."
        elif positive and negative and not (negative.start() <= positive.start() and positive.end() <= negative.end()):
            findings[REVIEW] = "The provision contains competing readings of the relationship."
        elif ADVISORY.search(part):
            findings[MENTION] = "The relationship is proposed or recommended."
        elif negative:
            findings[DENIAL] = rule.negative
        elif component == "remedy when the protection fails" and THIRD_PARTY_REMEDY.search(part):
            findings[REVIEW] = "The payment names a third party. Check whether the person harmed can obtain redress."
        elif NEGATED_DUTY.search(part) and not (explicit_power and power_pattern is CONSENT_PROHIBITION):
            findings[REVIEW] = "Check which action or protection the negative wording governs."
        elif OPERATIVE.search(part) or explicit_power:
            findings[SUPPORT] = rule.positive
        else:
            findings[MENTION] = "The relationship appears without a clear requirement or entitlement."
    if len(findings) > 1:
        return REVIEW, "Different obligations or qualifications appear within the quoted clause."
    return next(iter(findings.items()), None)
