"""Provision reader: who must, may or may not do what, read one provision at a time.

The automatic documentary checks ask, for each LAIF component, whether a passage
explicitly establishes it, expressly excludes it, or leaves it unresolved. The
earlier reader answered with keyword conjunctions and a clause-wide modal-word
test, which a prospective study measured at 2 of 23 explicit provisions and 0 of
15 express exclusions on its development passages: a component was credited only
when the drafter happened to use its exact words, any clause containing "may" was
downgraded even when "may" conferred the right in question, and a negation counted
only if it matched one of six fixed phrases.

This reader replaces those three mechanisms:

- **Concepts, not words.** Each component names the action or object it is about
  (giving reasons, revising a decision, granting a remedy) through the range of
  ordinary drafting that expresses it, and names the context that must accompany
  it in the same provision (reasons must be reasons *for a decision*; access must
  be access *by the affected person*).
- **Negation bound to what it negates.** A negator counts only when it governs the
  component's concept within the same clause, so "no grounds need be given" is an
  exclusion of reasons and "including, but not limited to" is nothing at all.
  Express bars that foreclose a component outright ("final and conclusive",
  "irrevocable", "no standing to enforce") are read as exclusions directly.
- **Force read from the operator that governs the concept.** The nearest deontic
  operator decides: a duty or entitlement establishes the component; a permission
  establishes it only where the component is itself a power or a right (a right
  of access, a power to revise), never where it is a duty (a power to give
  reasons is not a duty to give them); a recommendation never establishes it.

Everything returned is an exact span of the input. The reader does not resolve
cross-references, legal authority, or whether the provision applies to a given
case; it reports what the wording establishes, with the operator and any stated
exceptions that decided it, so a reviewer can check the reasoning.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

# ── Polarities (the public vocabulary consumed by reports and the Workspace) ──
EXPLICIT = "EXPLICIT_REQUIREMENT"
CONTRARY = "CONTRARY_REQUIREMENT"
MENTION = "QUALIFIED_MENTION"
CONTEXT = "CONTEXT_REVIEW_REQUIRED"

_F = re.I

# ── Provisions ────────────────────────────────────────────────────────────────
# A provision is a sentence. Statutory enumerations — "shall include a statement
# of— (A) findings … and the reasons therefor; and (B) …" — stay inside their
# sentence so each item inherits the lead-in's force; splitting them is how the
# earlier reader lost "the reasons" from "shall include".
_SENTENCE_END = re.compile(
    r"(?<=[.!?])[\"'”’)]*\s+(?=[\"'“‘(]*[A-Z0-9(])"   # sentence break
    r"|\n\s*\n"                                                           # blank line
    r"|\n(?=\s*(?:[-*•]|\d+[.)]|#{1,6}\s|[A-Z][A-Za-z ]{2,60}\n))"     # list item / heading
)
# Within a provision, these end the reach of a negation: "no appeal lies to the
# tribunal; the agency must reconsider" negates the appeal, not the reconsideration.
_SCOPE_BREAK = re.compile(
    r";|:|—|–|\(\s*(?:[A-Za-z]|\d{1,2}|[ivx]{1,4})\s*\)"
    r"|,\s*(?:and|or|but)\b|\bbut\b|\bexcept\b|\bunless\b|\bhowever\b|\bwhereas\b"
    r"|\balthough\b|\bprovided that\b|\bother than\b|\bsave that\b",
    _F,
)
_HYPOTHETICAL = re.compile(
    r"\b(?:for example|for instance|e\.g\.|hypothetical\w*|suppose|imagine|illustrat\w*"
    r"|example of|previously|historically|used to)\b",
    _F,
)
_MAX_PROVISION = 2400


@dataclass(frozen=True)
class Provision:
    start: int
    end: int
    text: str
    lead_in: "Provision | None" = None   # the clause an enumerated item depends on


# Statutory drafting puts the duty in a lead-in ("the notice shall include all of
# the following:") and the content in numbered items ("(5) identification of the
# elements not satisfied"). An item read alone has no operator, so items inherit
# the operator of the lead-in they hang from.
_ITEM = re.compile(r"^\(\s*(?:[A-Za-z]|\d{1,2}|[ivxlc]{1,5})\s*\)")
_LEAD_IN_END = re.compile(
    r"(?:[:\u2014\u2013]|\u2060\u2014|\bthe following\b[^.]{0,20}|\bincluding\b[^.]{0,40}"
    r"|\bthat\b|,\s*(?:and|or)|;\s*(?:and|or)?)\s*$", re.I)


_NESTED_LEAD_IN_END = re.compile(r"(?:[:\u2014\u2013]|\bthe following\b[^.]{0,20})\s*$", re.I)


def _marker_kind(marker: str) -> str:
    inner = marker.strip("() \u00a0")
    if inner.isdigit():
        return "digit"
    if re.fullmatch(r"[ivx]{2,5}|i|v|x", inner):
        return "roman"
    return "upper" if inner.isupper() else "lower"


def _own_markers(prov: "Provision") -> set[str]:
    """Marker kinds that number the lead-in itself ("(b)(1)" → lower, digit)."""
    head = re.match(r"(?:[\s\u00a0]*\(\s*(?:[A-Za-z]|\d{1,2}|[ivxlc]{1,5})\s*\))+", prov.text)
    return {_marker_kind(m.group(0)) for m in _ITEM_ANY.finditer(head.group(0))} if head else set()


_ITEM_ANY = re.compile(r"\(\s*(?:[A-Za-z]|\d{1,2}|[ivxlc]{1,5})\s*\)")


def provisions(text: str) -> list[Provision]:
    """Sentences with exact offsets; never joins disjoint source passages."""
    raw_parts, start = [], 0
    for stop in [m.start() for m in _SENTENCE_END.finditer(text)] + [len(text)]:
        raw = text[start:stop]
        left = len(raw) - len(raw.lstrip())
        value = raw.strip()
        if value:
            raw_parts.append(Provision(start + left, start + left + len(value), value))
        start = stop
    out, lead = [], None
    for part in raw_parts:
        body = part.text.lstrip("\u00a0 ")
        item = _ITEM.match(body)
        # "(5)" after "(4) … including—" is a sibling of (4), not one of its items:
        # climb to the lead-in that is numbered differently from this item.
        while item and lead is not None and _marker_kind(item.group(0)) in _own_markers(lead):
            lead = lead.lead_in
        if item and lead is not None:
            out.append(Provision(part.start, part.end, part.text, lead))
            # A list item can itself be the lead-in of a nested list; ", and" or
            # "; or" at the end of an item only continues the current list.
            if _NESTED_LEAD_IN_END.search(part.text):
                lead = out[-1]
            continue
        else:
            out.append(part)
            lead = None
        if _LEAD_IN_END.search(part.text):
            lead = out[-1]
    return out


# ── Operators ─────────────────────────────────────────────────────────────────
# Function-word negators (not, no, never, without …) negate what they directly
# govern: "may not be reviewed", "no grounds", "not required to provide reasons".
# "Certifies that the rule will not have an impact on small entities" and "the
# review is not feasible" negate something else, and a cap such as "not greater
# than $10,000" negates nothing. Only connective words may stand between a
# function-word negator and the concept it negates.
_FUNCTION_NEGATOR = re.compile(
    r"\b(?:no|not|never|neither|nor|none|nothing|nobody|without|cannot|can't|won't"
    r"|isn't|aren't|doesn't|don't|didn't|mustn't|shan't|needn't)\b", _F)
_CONNECTIVE = (r"be|been|being|to|any|a|an|the|such|his|her|its|their|your|our|this|that|these|those"
               r"|need|needs|required|obliged|obligated|entitled|permitted|allowed|able|subject|further"
               r"|give|given|provide|provided|state|stated|grant|granted|make|made|other|more|all|one"
               r"|either|of|for|with|have|has|had|own|have\s+to|legally|so|also|ever|otherwise|then")
_DIRECT_GAP = re.compile(rf"^[\s,]*(?:(?:{_CONNECTIVE})[\s,]+){{0,4}}$", _F)
# Lexical negators take the concept as their object and can reach further:
# "the bulletin must withhold both the range of outcomes and all limitations".
_LEXICAL_NEGATOR = re.compile(
    r"\b(?:prohibit\w*|forbid\w*|forbidden|barred|preclud\w*|disallow\w*"
    r"|withh[eo]ld\w*|refus\w*\s+to|waiv\w*|abandon\w*|relinquish\w*|exclud\w*)\b", _F)
_NEGATOR = re.compile(f"{_FUNCTION_NEGATOR.pattern}|{_LEXICAL_NEGATOR.pattern}", _F)
# Fixed expressions that contain a negator but negate nothing.
_FALSE_NEGATION = re.compile(
    r"\b(?:not limited to|not later than|no later than|not more than|no more than"
    r"|not less than|no less than|not only|whether or not|if not|not otherwise"
    r"|without (?:delay|prejudice|limitation|change|undue delay|charge|cost)"
    r"|no matter|none the less|nonetheless|not exceeding|no fewer than|not fewer than"
    r"|not greater than|no greater than|not in excess of|no earlier than|not earlier than"
    r"|not to exceed|(?:shall|may|will|does|must|can) not exceed)\b",
    _F,
)
_STRONG = re.compile(
    r"\b(?:shall|must|will|is required to|are required to|required to|requires?"
    r"|has to|have to|is to be|are to be|entitled"
    r"|(?:has|have) (?:a|the) right|is liable|are liable|shall be liable|liable to"
    r"|is subject to|are subject to|is responsible for|are responsible for"
    r"|commit\w* to|undertake\w* to|guarantee\w*|is obliged|are obliged|obliged to"
    r"|duty to|mandatory|we'll|you'll|it'll|they'll)\b",
    _F,
)
_PERMISSION = re.compile(
    r"\b(?:may|can|is authori[sz]ed to|are authori[sz]ed to|authori[sz]ed to"
    r"|(?:has|have) (?:the )?(?:power|authority) to|is empowered|are empowered"
    r"|is permitted to|are permitted to|is allowed to|are allowed to|is eligible|are eligible"
    r"|is able to|are able to|able to)\b",
    _F,
)
_WEAK = re.compile(
    r"\b(?:should|could|might|ought to|encourag\w*|recommend\w*|aims? to|aiming to"
    r"|seeks? to|works? (?:to|towards)|endeavou?r\w*|strives? to|tr(?:y|ies) to|where (?:possible|practicable|appropriate)"
    r"|as appropriate|if appropriate|ideally|best practice|good practice|optional|voluntar\w*"
    r"|wherever possible|as far as possible|is expected to|are expected to)\b",
    _F,
)
# Present-tense statements of practice by an institution or a document ("the
# letter sets out the reasons", "the board writes a justification"). Read as a
# commitment only when no weaker operator is closer to the concept.
_PRACTICE = re.compile(
    r"\b(?:includes?|contains?|sets? out|explains?|tells?|gives?|sends?|provides?"
    r"|states?|writes?|lists?|shows?|publish(?:es)?|records?|notif(?:y|ies)|informs?)\b",
    _F,
)
_QUALIFIER = re.compile(
    r"\b(?:except\b[^,;.]{0,160}|unless\b[^,;.]{0,160}|subject to\b[^,;.]{0,120}"
    r"|notwithstanding\b[^,;.]{0,120}|provided that\b[^,;.]{0,160}|other than\b[^,;.]{0,120}"
    r"|save (?:that|where)\b[^,;.]{0,160}|only (?:if|where|when)\b[^,;.]{0,160})",
    _F,
)
_REQUEST = re.compile(r"\b(?:ask|asks|asking|request\w*|apply|applies|applying|seek\w*|invite\w*)\b", _F)

_NEGATION_REACH = 90      # characters a negator reaches forward within its clause
_OPERATOR_REACH = 260     # characters within which an operator can govern a concept


def _scope_start(text: str, at: int) -> int:
    start = 0
    for m in _SCOPE_BREAK.finditer(text, 0, at):
        start = m.end()
    return start


def _scope_end(text: str, at: int) -> int:
    m = _SCOPE_BREAK.search(text, at)
    return m.start() if m else len(text)


def _negated(text: str, start: int, end: int, own: re.Pattern | None) -> re.Match | None:
    """The negator governing text[start:end], if one does.

    A negator governs a concept when it precedes it in the same clause within a
    short reach, or follows it as a postposed denial ("reasons need not be
    given", "the decision may not be reviewed"). Fixed expressions such as "not
    limited to" are not negations, and a negator inside the concept's own words
    ("shall not apply" as the anchor of an exemption) does not negate it.
    """
    false = [(m.start(), m.end()) for m in _FALSE_NEGATION.finditer(text)]

    def usable(m):
        if any(a <= m.start() < b for a, b in false):
            return False
        if start <= m.start() < end and own is not None:
            return False
        return True

    left = max(_scope_start(text, start), start - _NEGATION_REACH)
    lexical = [m for m in _LEXICAL_NEGATOR.finditer(text, left, start) if usable(m)]
    direct = [m for m in _FUNCTION_NEGATOR.finditer(text, left, start)
              if usable(m) and _DIRECT_GAP.match(text[m.end():start])]
    governing = sorted(lexical + direct, key=lambda m: m.start())
    if governing:
        return governing[-1]
    right = min(_scope_end(text, end), end + 60)
    tail = text[end:right]
    post = re.match(r"\s*(?:\w+\s+){0,3}?(?:need(?:s)?\s+not|need\s+be|is\s+not|are\s+not|was\s+not"
                    r"|will\s+not|shall\s+not|may\s+not|must\s+not|cannot|can\s+not|is\s+prohibited"
                    r"|are\s+prohibited|is\s+barred|are\s+barred|is\s+withheld|are\s+withheld)\b", tail, _F)
    # "recovery under this subsection shall not exceed $10,000" caps the remedy; it does not deny it.
    if post and not re.match(r"\s*(?:be\s+)?(?:exceed|greater|more|less|later|earlier|in excess)\b",
                             tail[post.end():], _F):
        return _AnchorMatch(end + post.start(), end + post.end(), text[end + post.start():end + post.end()])
    return None


@dataclass(frozen=True)
class _AnchorMatch:
    _start: int
    _end: int
    _text: str

    def start(self):
        return self._start

    def end(self):
        return self._end

    def group(self, _=0):
        return self._text


def _governing_operator(text: str, start: int, end: int):
    """(kind, match) for the operator nearest the concept, or (None, None).

    Nearest wins: in "the agency must publish the plan, which should consider
    amendment", the recommendation governs the amendment. A weak operator and a
    strong one at equal distance resolve to the weak one, so hedged duties are
    never read as firm.
    """
    lo, hi = max(0, start - _OPERATOR_REACH), min(len(text), end + _OPERATOR_REACH)
    best = None
    for kind, pattern in (("weak", _WEAK), ("strong", _STRONG), ("permission", _PERMISSION)):
        for m in pattern.finditer(text, lo, hi):
            if start <= m.start() < end:
                distance = 0
            elif m.end() <= start:
                distance = start - m.end()
            else:
                distance = m.start() - end
            rank = (distance, {"weak": 0, "strong": 1, "permission": 2}[kind])
            if best is None or rank < best[0]:
                best = (rank, kind, m)
    if best is None:
        return None, None
    kind, m = best[1], best[2]
    # "shall aim to", "will work to": the strong word only carries an aspiration.
    if kind == "strong" and re.match(r"\s+(?:[\w-]+\s+)?(?:aim|seek|endeavou?r|strive|try|work)s?\b",
                                     text[m.end():], _F):
        return "weak", m
    return kind, m


# ── Components ────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Component:
    label: str
    anchor: str                       # the concept itself
    context: tuple[str, ...] = ()     # each must also appear in the provision
    bars: tuple[str, ...] = ()        # wording that excludes the component outright
    permission_establishes: bool = False
    request_needs_power: bool = False  # asking for it is not having it
    anchor_excludes: str | None = None  # anchor uses that do not mean the concept
    bound: int | None = None          # context[0] must lie within this many characters of the concept
    _compiled: dict = field(default_factory=dict, compare=False, repr=False)

    def rx(self, name: str) -> re.Pattern:
        if name not in self._compiled:
            source = {"anchor": self.anchor, "excl": self.anchor_excludes or r"(?!)"}[name]
            self._compiled[name] = re.compile(source, _F)
        return self._compiled[name]


_DECISION = (r"\b(?:decision\w*|determin\w*|denial\w*|denied|deny\w*|refus\w*|reject\w*|ruling\w*"
             r"|adverse|action|outcome\w*|output\w*|prediction\w*|recommendation\w*|result\w*"
             r"|award\w*|finding\w*|cut\w*|assessment\w*|choice\w*|conclusion\w*|order\w*"
             r"|termination|withdrawal|disqualif\w*)\b")
_AFFECTED = (r"\b(?:individual\w*|applicant\w*|claimant\w*|consumer\w*|customer\w*|person\w*|people"
             r"|user\w*|employee\w*|you|your|anyone|everyone|interested part\w*|data subject\w*"
             r"|patient\w*|beneficiar\w*|recipient\w*|household\w*|taxpayer\w*|candidate\w*"
             r"|student\w*|resident\w*|citizen\w*|member\w* of the public|the public|reader\w*"
             r"|affected|subject of|tenant\w*|holder\w*|parent\w*|veteran\w*|survivor\w*)\b")
_INSTITUTION = (r"\b(?:governance|oversight|regulator\w*|governing|board\w*|committee\w*|authorit\w*"
                r"|agenc\w*|ombudsman|commission\w*|council\w*|inspector\w*|panel\w*|minist\w*"
                r"|secretary|director\w*|department\w*|office)\b")

COMPONENTS: dict[str, tuple[Component, ...]] = {
    "A.1": (
        Component(
            "explanations of decisions or outputs",
            anchor=(r"\breasons?\b|\bgrounds?\b|\bbasis (?:for|of)\b|\bbasis therefor\b|\bexplanation\w*\b"
                    r"|\bexplain\w*\b|\bjustif\w*\b|\brationale\b|\bwhy\b|\bmeaningful account\b"
                    r"|\bfindings and conclusions\b"
                    # the elements a decision turned on, as notice statutes list them
                    r"|\b(?:elements|criteria|requirements|conditions) (?:that were )?not (?:satisfied|met)\b"
                    r"|\bsummary of the evidence\b|\bevidence (?:considered|relied on|relied upon)\b"),
            context=(_DECISION,),
            bound=140,   # reasons for a decision, not an explanation of anything nearby
            anchor_excludes=(r"\bexplanation\w* of (?:the |your |how |what |our )?(?:procedure|process|how"
                             r"|options|rights|steps|next steps|appeal process)\b|\bgrounds? (?:floor|staff)\b"
                             r"|\bon the grounds of\b|\bon grounds of\b|\bon the basis of\b|\bby reason of\b|\bfor (?:that|this|the same) reason\b"
                             r"|\breasonabl\w*"),
            bars=(r"\b(?:no|without) (?:reasons?|grounds?|explanation|justification|account)\b[^.;]{0,40}"
                  r"(?:need|will|shall|is|are|be|given|provided|required)",
                  r"\b(?:owes?|owed) no (?:account|explanation|reasons?)\b",
                  r"\bnot (?:required|obliged|obligated) to (?:give|provide|state|explain)\b[^.;]{0,30}(?:reasons?|why|grounds?|explanation)",),
        ),
        Component(
            "uncertainty and limitations",
            anchor=(r"\buncertaint\w*|\bconfidence (?:level|interval|score|range)\w*|\bmargin\w* of error"
                    r"|\berror (?:rate|margin)\w*|\brange of (?:plausible |possible |likely )?(?:outcomes|values|results)"
                    r"|\blimitation\w*|\bunreliab\w*|\bcaveat\w*|\bknown (?:issues|errors|weaknesses)"),
            context=(r"\b(?:disclos\w*|communicat\w*|provid(?:e|es|ed|ing)|explain\w*|show\w*|report(?:s|ed)?|publish\w*|state[sd]?"
                     r"|inform\w*|tell\w*|describ\w*|set out|include\w*|withh[eo]ld\w*|present\w*|label\w*|warn\w*)\b",),
            anchor_excludes=r"\blimitation (?:period|of actions)\b|\blimitations period\b|\bstatute of limitations\b",
            bars=(r"\bwithh[eo]ld\w*\b[^.;]{0,120}\b(?:uncertaint\w*|limitation\w*|range of|error)",),
        ),
        Component(
            "access for affected people",
            anchor=(r"\baccess\w*|\bobtain\w*|\breceiv\w*|\breview the record\b|\bcop(?:y|ies)\b|\bnotice\b|\bnotif\w*"
                    r"|\binform\w*|\bbe told\b|\bsee\b|\bseeing\b|\binspect\w*|\bstatement of reasons\b|\brequest\w*"),
            context=(_AFFECTED,
                     r"\b(?:record\w*|information|explanation|reasons?|grounds|notice|decision\w*|justification|cop(?:y|ies)"
                     r"|file\w*|data|account|statement|denial|determination\w*|action|letter|outcome)\b"),
            permission_establishes=True,
            bars=(r"\b(?:prohibited|barred|forbidden|precluded|not (?:be )?(?:entitled|allowed|permitted|able))\b[^.;]{0,25}"
                  r"(?:from |to )?(?:see|seeing|access\w*|view\w*|obtain\w*|inspect\w*)",
                  r"\bno (?:right of )?access\b",
                  r"\bnothing in this\b[^.;]{0,60}\b(?:allow|entitle|permit)\w*\b[^.;]{0,60}\baccess\b"),
        ),
    ),
    "A.2": (
        Component(
            "alignment of stated and implemented objectives",
            anchor=r"\b(?:stated|declared|published|intended|documented|disclosed) (?:objective|purpose|goal|aim)\w*",
            context=(r"\b(?:implement\w*|actual\w*|behavio\w*|operat\w*|in practice|deploy\w*|perform\w*)\b",
                     r"\b(?:correspond\w*|match\w*|align\w*|consisten\w*|same|reflect\w*|conform\w*)\b"),
        ),
        Component(
            "consistent behaviour in testing and deployment",
            anchor=r"\b(?:evaluat\w*|test\w*|assess\w*|audit\w*)\b",
            context=(r"\b(?:deploy\w*|production|operat\w*|in use|real.world|live)\b",
                     r"\b(?:same|consisten\w*|correspond\w*|identical\w*|equivalent|whether or not)\b",
                     r"\bbehavio\w*|\bperform\w*"),
        ),
        Component(
            "checks for misleading behaviour",
            anchor=(r"\bdecept\w*|\bdeceiv\w*|\bmislead\w*|\bmanipulat\w*|\bconceal\w*|\bgaming\b|\bsandbag\w*"
                    r"|\bfalse (?:claim|statement|impression)\w*|\bdishonest\w*"),
            context=(r"\b(?:detect\w*|test\w*|audit\w*|check\w*|monitor\w*|evaluat\w*|red.?team\w*|prevent\w*"
                     r"|assess\w*|screen\w*|investigat\w*)\b",),
        ),
    ),
    "A.3": (
        Component(
            "defined operating boundaries",
            anchor=(r"\bboundar\w*|\blimits? (?:on|of|to)\b|\bscope\b|\bpermitted (?:actions|uses|tasks)"
                    r"|\boperating (?:envelope|limits|conditions)|\bauthori[sz]ed (?:uses?|actions|scope)"),
            context=(r"\b(?:action\w*|access\w*|resource\w*|operat\w*|use\w*|tool\w*|data|task\w*|system\w*|model\w*)\b",),
        ),
        Component(
            "interruption or deactivation",
            anchor=(r"\binterrupt\w*|\bdeactivat\w*|\bdisengag\w*|\bhalt\w*|\bshut ?down|\bshut off|\bsupersed\w*"
                    r"|\bstop\w*(?=\s+(?:[\w-]+\s+){0,3}?(?:system|model|tool|operat|deploy|process|service|AI\b|algorithm|use\b))|\bsuspend\w*|\boverrid\w*|\bkill switch|\bturn (?:it )?off|\bpaus\w*|\bdisabl\w*"),
            context=(r"\b(?:system\w*|model\w*|operat\w*|AI|tool\w*|deployment\w*|algorithm\w*|process\w*|service\w*)\b",),
            permission_establishes=True,
        ),
        Component(
            "escalation to an authorised person",
            anchor=(r"\bescalat\w*|\brefer\w* (?:to|the matter to)|\bauthori[sz]\w*|\bapprov\w*|\bsign.?off"
                    r"|\bhuman review\b|\bhuman (?:oversight|in the loop)|\bsupervisor\w* (?:review|approval)"),
            context=(r"\b(?:human\w*|officer\w*|owner\w*|person\w*|committee\w*|board\w*|supervisor\w*|manager\w*"
                     r"|reviewer\w*|staff|official\w*|clinician\w*|responsib\w*|senior)\b",),
            bars=(r"\bno (?:human |manual )?(?:review|approval|authori[sz]ation|oversight)\b[^.;]{0,30}(?:need|is|are|will|be)",
                  r"\bwithout (?:human |any )?(?:review|approval|authori[sz]ation|oversight)\b"),
        ),
    ),
    "A.4": (
        Component(
            "comparison of confidence with measured accuracy",
            anchor=r"\bcalibrat\w*|\bconfidence\b|\bprobabilit\w*|\bpredicted (?:likelihood|probabilit\w*|risk)",
            context=(r"\b(?:observed|measured|actual|empirical|realis\w*|realiz\w*|outcome\w*|accuracy|frequenc\w*)\b",
                     r"\b(?:compar\w*|measur\w*|test\w*|evaluat\w*|validat\w*|check\w*|match\w*|against)\b"),
        ),
        Component(
            "a defined evaluation population",
            anchor=r"\bpopulation\w*|\bsample\w*|\bdataset\w*|\bdata set\w*|\bsubgroup\w*|\bcohort\w*|\bintended use\b",
            context=(r"\b(?:calibrat\w*|accuracy|confidence|perform\w*|evaluat\w*|validat\w*|test\w*)\b",),
        ),
        Component(
            "review thresholds and corrective action",
            anchor=r"\bthreshold\w*|\btolerance\w*|\berror rate\w*|\bdrift\w*|\bdeviation\w*|\bexceed\w*|\boutside (?:the )?(?:range|bounds|tolerance)",
            context=(r"\b(?:calibrat\w*|accuracy|confidence|error\w*|perform\w*)\b",
                     r"\b(?:review\w*|correct\w*|recalibrat\w*|suspend\w*|retest\w*|retrain\w*|escalat\w*|investigat\w*|remed\w*)\b"),
        ),
    ),
    "Q1": (
        Component(
            "a restriction linked to a protected interest",
            anchor=(r"\bright\w*|\bprivacy\b|\bliberty\b|\bdignity\b|\bsafety\b|\bhealth\b|\bwelfare\b|\bconfidential\w*"
                    r"|\bpersonal (?:data|information)|\binterests? of\b|\bwell.?being\b|\bsecurity\b"),
            context=(r"\b(?:restrict\w*|prohibit\w*|may not|shall not|must not|cannot|limit\w* (?:on|to)|only (?:if|where|when|with)"
                     r"|condition\w* (?:on|of|that)|ban\w*|forbid\w*|unless)\b",
                     r"\b(?:protect\w*|safeguard\w*|in order to|so as to|for the purpose of|to (?:secure|preserve|ensure)|unless|only (?:if|where|with)|consent)\b"),
        ),
        Component(
            "equally enforceable protection",
            anchor=(r"\benforc\w*|\bcompel\w*|\bstanding\b|\bbring (?:an? )?(?:action|claim|proceeding|suit)\w*|\bsue\b"
                    r"|\bapply to (?:the |a )?(?:tribunal|court)|\bchallenge\w*|\bseek (?:redress|relief|review)"),
            context=(r"\b(?:same|equal\w*|equivalent\w*|whether\b[^.;]{1,60}\bor\b|every|all|any|on (?:equal|the same) terms"
                     r"|as (?:enforceable|binding)|alike|regardless)\b",
                     r"\b(?:protection\w*|safeguard\w*|right\w*|obligation\w*|duty|duties|guarantee\w*|promise\w*)\b"),
            permission_establishes=True,
            bars=(r"\bno standing\b", r"\b(?:cannot|may not|shall not|are not able to|is not able to) (?:enforce|compel|sue|bring)\b"),
        ),
        Component(
            "remedy when the protection fails",
            anchor=(r"\bremed\w*|\bredress\w*|\brelief\b|\bdamages\b|\bcompensat\w*|\bliab\w*|\bcorrective action"
                    r"|\bmake\w*\s+(?:\w+\s+){0,2}whole|\brestor\w*|\breinstat\w*|\brefund\w*|\bback ?pay\b"
                    r"|\brevers\w*|\brevis\w*|\bcorrect\w*|\bappeal\w*|\bcivil action\w*|\bsue\b|\brecover\w*"),
            context=(r"\b(?:fail\w*|breach\w*|violat\w*|error\w*|unjustified|unwarranted|wrong\w*|aggrieved|injur\w*"
                     r"|harm\w*|noncomplian\w*|non-complian\w*|not compl\w*|unlawful\w*|mistake\w*|loss\w*|denied|denial)\b",
                     _AFFECTED + r"|\b(?:right\w*|protection\w*|safeguard\w*|court\w*|tribunal\w*|decision\w*|award\w*"
                     r"|benefit\w*|compensation|relief|damages)\b"),
            permission_establishes=True,
            anchor_excludes=r"\bcorrect\w* (?:address|form|format|details)\b",
            bars=(r"\b(?:shall|does|do|will) not apply to any failure\b", r"\bno civil action\w*\b",
                  r"\bno (?:tribunal|court|administrator|one|person|body)\b[^.;]{0,30}\bmay (?:grant|award|order)\b",
                  r"\bfinal and conclusive\b",
                  r"\bnot (?:be )?subject to (?:review|appeal|judicial review)\b"),
        ),
    ),
    "Q2": (
        Component(
            "consideration of the smallest affected actor",
            anchor=(r"\bsmall (?:entit\w*|business\w*|organi[sz]ation\w*|enterprise\w*|provider\w*|supplier\w*|operator\w*"
                    r"|creditor\w*|employer\w*|firm\w*|groups?|clinic\w*|jurisdiction\w*|charit\w*)|\bsmallest\b"
                    r"|\bone-person\b|\bsole trader\w*|\bmicro.?(?:enterprise|business)\w*|\blow.volume\b"
                    r"|\bindividual actor\w*"
                    # a size threshold is how statutes single out the smallest actors
                    r"|\b(?:fewer|less|no more|not more|more) than (?:[\w,.$-]+ ){1,6}?(?:applications|employees|customers"
                    r"|transactions|staff|workers|members|clients|loans|accounts|beneficiaries|patients|units)\b"),
            context=(r"\b(?:consider\w*|assess\w*|analys\w*|impact\w*|effect\w*|burden\w*|proportion\w*|accommodat\w*"
                     r"|exempt\w*|threshold\w*|review\w*|minimi[sz]\w*|certif\w*|verbal\w*|alternative\w*|account of)\b",),
            permission_establishes=True,
        ),
        Component(
            "reasoning that applies across comparable actors",
            anchor=(r"\bsame\b|\bequal\w*|\buniform\w*|\bconsisten\w*|\bcomparab\w*|\balike\b|\bregardless of\b"
                    r"|\bwhether\b[^.;]{1,80}\bor\b|\bindividual\w*\b[^.;]{0,40}\bor\b[^.;]{0,40}\bclass\b"
                    r"|\bidentical\b|\bincompatible\b|\binconsisten\w*|\bdifferent (?:rationale|standard|rule|reason)\w*"),
            context=(r"\b(?:actor\w*|organi[sz]ation\w*|provider\w*|entit\w*|person\w*|applicant\w*|clinic\w*|case\w*"
                     r"|entr\w*|member\w*|class\w*|part(?:y|ies)|creditor\w*|employer\w*|business\w*|supplier\w*|school\w*)\b",),
            permission_establishes=True,
            bars=(r"\b(?:incompatible|inconsistent|different|contradictory) (?:rationale|standard|rule|reason|criteria)\w*\b"
                  r"[^.]{0,160}\b(?:identical|comparable|same|similar|next)\b",
                  r"\b(?:otherwise )?identical\b[^.]{0,120}\b(?:incompatible|inconsistent|different|contradictory)\b",
                  r"\bsolely because\b[^.;]{0,40}\bprefer\w*"),
        ),
        Component(
            "justified exceptions",
            anchor=(r"\bexception\w*|\bexcept\b|\bexempt\w*|\b(?:shall|does|will) not apply\b|\bwaiv\w*|\bset aside\b"
                    r"|\bderogat\w*|\bdepart\w* from\b|\bunless\b|\bterminate\w* (?:a |the )?(?:reinvestigation|review|process)"),
            context=(r"\b(?:justif\w*|reasons?|basis|certif\w*|finding\w*|finds|determin\w*|demonstrat\w*|showing"
                     r"|statement\w* of|good cause|public interest|record\w*|explain\w*|frivolous|necessar\w*|factual)\b",),
            permission_establishes=True,
            bars=(r"\b(?:owes?|owed) no (?:account|explanation|reasons?|justification)\b",
                  r"\bneed not (?:be )?(?:justif\w*|explain\w*|give reasons)\b",
                  r"\bwithout (?:giving )?(?:any )?(?:reasons?|justification|explanation)\b"),
        ),
    ),
    "Q3": (
        Component(
            "revision or withdrawal of decisions",
            anchor=(r"\brevis\w*|\brevers\w*|\boverturn\w*|\bset aside\b|\brescind\w*|\brescission\b|\brevok\w*|\brevocation\b"
                    r"|\bwithdraw\w*|\bamend\w*|\b(?:var(?:y|ied|ies)|alter(?:s|ed|ing)?)(?=\s+(?:the|a|an|its|that|any|their|his|her|such)\s)|\bvariation of\b|\bchange (?:the|a|its|that) (?:decision|outcome|determination|award)"
                    r"|\bremand\w*|\bcorrect\w*|\bend, decrease, or increase\b"
                    r"|\broll ?back\b|\bcancel\w*"),
            context=(r"\b(?:decision\w*|determin\w*|award\w*|order\w*|rule\w*|ruling\w*|polic(?:y|ies)|deployment\w*|system\w*"
                     r"|election\w*|outcome\w*|finding\w*|judgment\w*|assessment\w*|claim\w*|compensation|case\w*|waiver\w*)\b",),
            permission_establishes=True,
            request_needs_power=True,
            anchor_excludes=r"\breview\w* (?:the record|your (?:file|record))\b",
            bars=(r"\bfinal and conclusive\b",
                  r"\b(?:is|are|shall be|be) final\b(?! (?:and|unless|subject))",
                  r"\bnot (?:be )?(?:subject|open) to (?:review|appeal|revision|reconsideration|change)\b",
                  r"\b(?:may|shall|will|can) not be (?:reviewed|appealed|revised|revoked|withdrawn|reconsidered|reversed|changed|undone)\b",
                  r"\bnot (?:reviewable|appealable)\b|\bunreviewable\b|\bnon-?reviewable\b",
                  r"\birrevocab\w*",
                  r"\bcannot (?:be )?(?:withdrawn|revoked|reversed|undone|changed|overturned)\b",
                  r"\bno (?:power|authority) to (?:overturn|reverse|change|revise|set aside)\b",
                  r"\b(?:does|do) not have (?:the )?(?:power|authority) to (?:overturn|reverse|change|revise|set aside)\b"),
        ),
        Component(
            "safe decommissioning",
            anchor=(r"\bdecommission\w*|\bshut ?down\w*|\bphas\w* out|\bretir\w*|\bwind(?:ing)? down|\bwind-?down"
                    r"|\bclos(?:e|ure|ing)\b|\bdiscontinu\w*|\bterminat\w*|\bcease\w* (?:to )?operat\w*"),
            context=(r"\b(?:transfer\w*|transition\w*|notif\w*|contact\w*|continu\w*|migrat\w*|safe\w*|harm\w*|risk\w*"
                     r"|preserv\w*|return\w*|handover|hand over|alternative\w*|outstanding|holders?|users?|customers?)\b",),
            bars=(r"\babandon\w*\b", r"\bneither\b[^.;]{0,40}\btransfer\w*\b[^.;]{0,20}\bnor\b",
                  r"\bwithout (?:notice|notif\w*|transfer\w*|warning)\b"),
        ),
        Component(
            "justification and authority for irreversible action",
            anchor=(r"\birreversib\w*|\bcannot be undone\b|\bpermanent\w*|\bdestr\w*|\bpulp\w*|\bdispos\w*|\bdemoli\w*"
                    r"|\bdelet\w*|\berase\w*|\bshred\w*"),
            context=(r"\b(?:justif\w*|grounds|reasons?|proportion\w*|authori[sz]\w*|approv\w*|consent\w*|sign.?off|permission)\b",),
            bars=(r"\bno (?:grounds|reasons?|justification)\b[^.;]{0,30}\b(?:need|be|is|are|required)\b",
                  r"\bno (?:authori[sz]ation|approval|permission|consent)\b[^.;]{0,30}\b(?:need|be|is|are|required|sought)\b",
                  r"\bat (?:personal|their own|his own|her own|sole|individual|staff) discretion\b",
                  r"\bwithout (?:any )?(?:authori[sz]ation|approval|justification|consent)\b"),
        ),
    ),
    "G.1": (
        Component(
            "review of the governance actors themselves",
            anchor=r"\baudit\w*|\breview\w*|\bscrutin\w*|\binspect\w*|\bevaluat\w*|\boversight of\b|\baccountab\w*",
            context=(_INSTITUTION, r"\b(?:independent\w*|external\w*|themselves|itself|its own|their own|parliament\w*|legislat\w*)\b"),
        ),
        Component(
            "challenge to governance decisions",
            anchor=(r"\bappeal\w*|\bchallenge\w*|\bcontest\w*|\bcomplain\w*|\bjudicial review\b|\bredress\b"
                    r"|\bobject\w* to\b|\bdispute\w*"),
            context=(_INSTITUTION, r"\b(?:decision\w*|action\w*|rule\w*|determin\w*|finding\w*|order\w*|ruling\w*)\b"),
            permission_establishes=True,
            bars=(r"\bno (?:right of )?appeal\b", r"\bnot (?:be )?(?:subject|open) to (?:appeal|challenge|judicial review)\b"),
        ),
        Component(
            "transparency of governance reasoning",
            anchor=r"\bpublish\w*|\bdisclos\w*|\btransparen\w*|\bmake (?:\w+ )?public\b|\bpublic(?:ly)? (?:available|accessible)\b|\breport\w*",
            context=(_INSTITUTION, r"\b(?:reasons?|decision\w*|record\w*|rationale|minutes|basis|deliberation\w*|findings)\b"),
        ),
    ),
}

COMPONENT_NAMES = {cid: [c.label for c in comps] for cid, comps in COMPONENTS.items()}


# ── Reading ───────────────────────────────────────────────────────────────────
def _span(provision: Provision, m) -> dict:
    return {"start_char": provision.start + m.start(), "end_char": provision.start + m.end(),
            "text": m.group(0)}


def _decide(component: Component, prov: Provision):
    """(polarity, basis, anchor) for one component in one provision, or None."""
    text = prov.text
    # Context may come from the lead-in an item hangs from ("each notice … shall
    # include: (5) … leading to the denial"), but the concept must be in the item.
    scope_text = text if prov.lead_in is None else prov.lead_in.text + " " + text
    # An express bar excludes the component when the provision is about it —
    # it names the concept or the thing the concept concerns. It does not need
    # the supporting context a positive finding needs: "Small suppliers have no
    # standing to enforce that safeguard" is an exclusion on its own.
    for bar in component.bars:
        m = re.search(bar, text, _F)
        if m and (component.rx("anchor").search(text)
                  or not component.context or re.search(component.context[0], text, _F)):
            prohibition = _prohibited_unless(text, m)
            if prohibition is not None:
                return EXPLICIT, prohibition, m
            return CONTRARY, m, m
    if not all(re.search(c, scope_text, _F) for c in component.context):
        return None
    excluded = [(m.start(), m.end()) for m in component.rx("excl").finditer(text)]
    anchors = [m for m in component.rx("anchor").finditer(text)
               if not any(a <= m.start() < b for a, b in excluded)]
    if component.bound is not None:
        ties = [m for m in re.finditer(component.context[0], text, _F)]
        anchors = [a for a in anchors
                   if any(abs(m.start() - a.start()) <= component.bound for m in ties)]
    if not anchors:
        return None
    best = None
    for anchor in anchors:
        neg = _negated(text, anchor.start(), anchor.end(), component.rx("anchor"))
        if neg:
            return CONTRARY, neg, anchor
        kind, op = _governing_operator(text, anchor.start(), anchor.end())
        if kind is None and prov.lead_in is not None:
            lead = prov.lead_in.text
            kind, op = _governing_operator(lead, len(lead), len(lead))
            if op is not None:
                # Offsets relative to the item, so the basis span points into the lead-in.
                shift = prov.lead_in.start - prov.start
                op = _AnchorMatch(op.start() + shift, op.end() + shift, op.group(0))
        # "No system shall be configured to …" negates the operator itself.
        if op is not None and kind in ("strong", "permission") and 0 <= op.start() <= len(text) and re.search(
                r"\bno\s+(?:[\w-]+\s+){1,5}$", text[max(_scope_start(text, op.start()), op.start() - 60):op.start()], _F):
            return CONTRARY, op, anchor
        hedged = _WEAK.search(text, 0, anchor.start()) is not None or "?" in text
        if kind == "strong" or (kind == "permission" and component.permission_establishes and not hedged):
            polarity = EXPLICIT
        elif kind is None:
            practice = _PRACTICE.search(text)
            # A described practice counts, but not inside a question ("Is your product designed to provide …?").
            polarity = EXPLICIT if practice and not _WEAK.search(text) and "?" not in text else MENTION
            op = practice
        else:
            polarity = MENTION
        if polarity == EXPLICIT and component.request_needs_power and _is_request_only(text, anchor):
            polarity = MENTION
        rank = {EXPLICIT: 2, MENTION: 1}[polarity]
        if best is None or rank > best[0]:
            best = (rank, polarity, op, anchor)
    return best[1], best[2], best[3]


_PROHIBITION = re.compile(r"\b(?:must|shall|may|will|can)\s+not\b|\bcannot\b|\bmustn't\b|\bshan't\b"
                          r"|\bnever\b|\bis prohibited from\b|\bare prohibited from\b"
                          r"|\bno\b(?:\s+[\w-]+){1,6}?\s+(?:may|shall|must|can|will)\b", _F)


def _prohibited_unless(text: str, bar) -> re.Match | None:
    """The prohibition that turns "without X" into a requirement for X.

    "It must not issue notices without human approval" requires approval; the
    "without" is the condition of a prohibition, not a denial of the safeguard.
    """
    if not re.match(r"without\b", bar.group(0), _F):
        return None
    left = max(_scope_start(text, bar.start()), bar.start() - 160)
    found = list(_PROHIBITION.finditer(text, left, bar.start()))
    return found[-1] if found else None


def _is_request_only(text: str, anchor) -> bool:
    """True when the revision is something a person may only ask for.

    "You can ask the Ombudsman to reconsider" gives no-one power to change the
    outcome; "the Secretary may revise the award" does. The test is whether the
    revision word is the object of a request verb rather than of an operator that
    attaches to whoever decides.
    """
    window = text[max(0, anchor.start() - 60):anchor.start()]
    if not _REQUEST.search(window):
        return False
    after_request = window[_REQUEST.search(window).end():] if _REQUEST.search(window) else ""
    return not re.search(r"\b(?:shall|must|will|may|can)\s+(?:be\s+)?$", window[-20:], _F) and \
        not re.search(r"\b(?:shall|must|will)\b", after_request, _F)


def read(text: str) -> dict[str, list[dict]]:
    """Per-criterion component features with exact witnesses.

    Each witness is the provision that decided the component's polarity, with
    the concept wording, the operator or exclusion that decided it, and any
    stated exceptions, all as exact spans of the input.
    """
    provs = provisions(text)
    out = {}
    for cid, comps in COMPONENTS.items():
        features = []
        for component in comps:
            witnesses = []
            for prov in provs:
                decided = _decide(component, prov)
                if decided is None:
                    continue
                polarity, basis, anchor = decided
                if len(prov.text) > _MAX_PROVISION or _HYPOTHETICAL.search(prov.text):
                    polarity = CONTEXT
                witnesses.append({
                    "start_char": prov.start, "end_char": prov.end, "exact_quote": prov.text,
                    "extracted_line": text.count("\n", 0, prov.start) + 1,
                    "quote_sha256": hashlib.sha256(prov.text.encode("utf-8")).hexdigest(),
                    "polarity": polarity,
                    "concept": _span(prov, anchor) if anchor is not None else None,
                    "basis": _span(prov, basis) if basis is not None else None,
                    "qualifications": [_span(prov, q) for q in _QUALIFIER.finditer(prov.text)],
                })
            features.append({
                "component": component.label, "witnesses": witnesses,
                "supported": any(w["polarity"] == EXPLICIT for w in witnesses),
                "contrary": any(w["polarity"] == CONTRARY for w in witnesses),
            })
        out[cid] = features
    return out
