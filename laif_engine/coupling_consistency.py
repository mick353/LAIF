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
            r"traders?|practitioners?|permit holders?|employers?|enterprises?|firms?)\b")
COST = r"\b(?:costs?|burdens?|impacts?|effects?|workloads?|fees?|staff(?:ing)?|resources?|time required|afford(?:ability)?|capacity|feasib(?:le|ility)|can (?:afford|meet|comply|manage))\b"
ASSESS = r"\b(?:assess|consider|test|estimate|evaluate|examine|measure|check|weigh|demonstrate|consult|account for|take into account)\b"
METHOD = r"\b(?:reasoning|rationale|criteria|criterion|standards?|tests?|risk factors?|decision rules?|thresholds?|basis|grounds?)\b"
ACTORS = r"(?:actors?|cases?|situations?|operators?|firms?|agencies|providers?|applications?|applicants?|institutions?|businesses|schools?|clinics?|facilities|lenders?|organi[sz]ations?)"
COMPARABLE = rf"\b(?:(?:comparable|equivalent|similarly situated|like|similar) {ACTORS}|{ACTORS} (?:presenting|with|facing|posing|in) (?:the )?(?:same|equivalent|comparable|similar|identical) (?:risk|circumstances?|situation|danger|conditions?))\b"
UNIVERSAL = r"\b(?:all|every|each|any|across|both|whenever)\b"
WAIVER = r"\b(?:exceptions?|exemptions?|waivers?|departures?|derogations?|deviations?|variations?)\b"
GROUNDS = r"\b(?:grounds?|justification|justif(?:y|ied)|reasons?|risk[- ]based rationale|basis for (?:the|each) (?:exception|waiver|departure))\b"
RECORD = r"\b(?:record(?:ed)?|document(?:ed)?|publish(?:ed)?|show|demonstrate|explain|provide|state|give|set out)\b"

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
ADVISORY = re.compile(r"\b(?:should|could|might|recommend\w*|suggest\w*|propos\w*|encourag\w*|"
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


def read_relation(criterion: str, component: str, text: str) -> tuple[str, str] | None:
    """Read a single extracted clause; caller retains its original evidence span."""
    rule = RULES.get((criterion, component))
    if rule is None or len(text) > 1600:
        return None
    findings = {}
    for part in COORDINATE.split(text):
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
