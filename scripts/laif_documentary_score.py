"""Trial documentary scoring. Only direct evidence can earn duty credit.

Run with python scripts/laif_documentary_score.py FILE [--scope excerpt].
No model, network or dependencies beyond the repository's local extractor.
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "laif.documentary-score.v1"
STATUS = ("duty", "conditional", "guidance", "power", "negative", "mixed", "review", "unresolved")
CODES = ("A.1", "A.2", "A.3", "A.4", "Q1", "Q2", "Q3", "G.1")
MAX_QUOTE = 2000
MAX_PER_KIND = 3
LINE = re.compile(r"[^\r\n]+")
ITEM = re.compile(r"^(?:[•‒–*-]\s+|(?:\(?[a-z0-9]{1,3}|[ivx]{1,5})[.)](?:\s+|$))", re.I)
PAGE = re.compile(r"^(?:<!--\s*PDF page|#{1,6}\s|page \d+\b|\d+(?:\.\d+)+\.?\s+[A-Z])", re.I)
STOP = re.compile(r"(?<=[.!?])(?:\d{1,3}|\[\d+\])?\s+(?=[A-Z0-9“\"(])")
FOLLOW = re.compile(r"^(?:\([a-z0-9]+\)\s*)?(?:(?:but|except|unless|however|provided that|subject to)\b|"
                    r"(?:the )?(?:sole|only) (?:ground|condition|exception)|for the avoidance of doubt|"
                    r"(?:this|that) (?:duty|obligation|requirement|section|rule) (?:does not|shall not|applies)|"
                    r"(?:a |the )?statement (?:of \w+ )?under (?:sub)?section)", re.I)
OP = re.compile(
    r"\b(?:need not|(?:does|do) not (?:have|need) to|(?:is|are) not (?:required|obliged) to|"
    r"(?:is|are) (?:prohibited|barred) from|(?:is|are) (?:required|obliged|mandated) to|"
    r"(?:must |shall )?(?:has|have) (?:the |a )?(?:right|power|authority|ability) to|(?:is|are) (?:permitted|entitled|authori[sz]ed|able) to|"
    r"(?:is|are) (?:encouraged|advised|expected) to|(?:must|shall|should|may|can) not|cannot|"
    r"(?:is|are) to(?= (?:[–—:-]\s*\([a-z0-9]\)\s*)?(?:give|provide|prepare|record|report|notify|ensure|publish|refer|decide|suspend|disclose|issue|review|reconsider)\b)|"
    r"must|shall|should|may|can|needs? to|(?:has|have) to|is mandatory|are mandatory)\b", re.I)
SECOND = re.compile(r"(?:[,;:]|\b(?:but|and|while|whereas|however|yet|or)\b)\s*", re.I)
CONDITION = re.compile(r"\b(?:if|when|whenever|once|where|unless|except|excepting|provided that|only|subject to|"
                       r"as appropriate|to the extent|otherwise|prior to|before|after|upon|during|in case|in the event)\b", re.I)
UNCERTAIN = re.compile(r"\b(?:for example|e\.g\.|hypothetical|historically|previously|formerly|illustrat\w*|"
                       r"proposed (?:rules?|laws?|requirement|duties|policy|amendment)|proposal|suppose|alleg\w*|draft|repeal\w*|no longer|argu\w* that|"
                       r"claims? that|asks? whether|den(?:y|ies) that|disputed|might|would|could)\b|[?“”" + '"' + "]", re.I)
IRRELEVANT = re.compile(r"\b(?:consider whether|discuss whether|assess whether|study whether|"
                        r"refer to|comply with|have regard to|read|consult|consider|discuss|describe how to|"
                        r"report on whether|check whether|decide whether to|evaluate whether)\b", re.I)
RELEASE = re.compile(r"\b(?:need not|not (?:required|obliged)|do(?:es)? not (?:have|need) to|prohibited from|barred from|must not|shall not)\b")
GUIDANCE = re.compile(r"\b(?:should|encouraged|advised|expected)\b")
POWER = re.compile(r"\b(?:may|can|right|ability|authority|power|permitted|entitled|able|authori[sz]ed)\b")
HEADING = re.compile(r"^(?:examples?|illustrations?|historical (?:examples?|requirements)|hypothetical(?: scenario)?|sample (?:text|language))\s*:?\s*$", re.I)


def _blocks(text):
    """Recover soft wraps. Preserve the governing list stem as its own quotation."""
    start = end = stem = None
    item = example = False
    for m in LINE.finditer(text):
        value = m.group().strip()
        if not value:
            continue
        lo = m.end() - len(m.group().lstrip())
        hi = m.start() + len(m.group().rstrip())
        marker = ITEM.match(value)
        page = PAGE.match(value)
        if start is not None:
            prior = text[start:end]
            blank = len(text[end:lo].splitlines()) > 1 and bool(re.search(r"(?:\r\n|\r(?!\n)|\n)[ \t]*(?:\r\n|\r|\n)", text[end:lo]))
            if marker or page or blank or HEADING.fullmatch(value) or hi-start > MAX_QUOTE or (
                    prior.endswith((':', ';', '.', '?', '!', '—', '–')) and not ITEM.fullmatch(prior)):
                yield start, end, stem if item else None, example
                if prior.endswith(('—', '–')) and len(prior) < 500:
                    stem = (start, end)
                elif prior.endswith(':') and len(prior) <= 700 and OP.search(' '.join(prior.split())):
                    # A multi-sentence paragraph may end with a separate list introduction.
                    last = start
                    for stop in STOP.finditer(text, start, end):
                        last = stop.end()
                    stem = (last, end) if OP.search(' '.join(text[last:end].split())) else None
                elif not item or not marker:
                    stem = None
                if not marker and blank and not HEADING.fullmatch(prior):
                    example = False
                start = None
        if page:
            stem = None
            example = False
            if value.startswith('<!--') or re.fullmatch(r"page \d+(?: of \d+)?", value, re.I):
                continue
        if HEADING.fullmatch(value):
            example = True
        if start is None:
            if stem and lo-stem[1] > 5000:
                stem = None
            if stem and re.match(r"^\(\d+\)\s+\([a-z]\)", value, re.I):
                stem = None
            start, item = lo, bool(marker)
        end = hi
    if start is not None:
        yield start, end, stem if item else None, example


def _units(text):
    for lo, hi, stem, example in _blocks(text):
        if hi-lo > MAX_QUOTE:
            yield lo, hi, None, True, True
            continue
        start = lo
        for stop in STOP.finditer(text, lo, hi):
            if re.fullmatch(r"\d+(?:\.\d+)*\.?", text[start:stop.start()].strip()):
                continue
            if not ITEM.fullmatch(text[start:stop.start()].strip()):
                yield start, stop.start(), stem, example, False
                start, stem = stop.end(), None
        if start < hi:
            yield start, hi, stem, example, False


def _frames(value, intro):
    """Separate coordinated operators. Do not lend a neighbour's force to an action."""
    operators = list(OP.finditer(value))
    if not operators and ";" in value and not intro:
        for fragment in value.split(";"):
            yield "", "", fragment, True
        return
    inherited = list(OP.finditer(intro))
    if not operators:
        if inherited:
            op = inherited[-1]
            yield intro[:op.start()], op.group(), intro[op.end():].strip(" :")+" "+value, len(inherited)>1
        else:
            yield "", "", value, False
        return
    cuts, ambiguous = [0], set()
    for i, (left, right) in enumerate(zip(operators, operators[1:])):
        joins = list(SECOND.finditer(value, left.end(), right.start()))
        between = value[left.end():right.start()]
        if (len(operators) == 2 and right.group() == 'can' and ';' not in between and
                re.search(r'\b(?:ensure|enable|so that|such that|in place)\b', between)):
            yield value[:left.start()], left.group(), value[left.end():], False
            return
        if joins:
            cuts.append(joins[-1].end())
        else:
            cuts.append(right.start())
            ambiguous.update((i, i+1))
    cuts.append(len(value))
    actor = ""
    for i, op in enumerate(operators):
        before = value[cuts[i]:op.start()].strip(" ,;:")
        if before and not (actor and re.fullmatch(
                r"(?:in|under) (?:these|those|such|the same) (?:cases?|conditions?|circumstances)|also|then|therefore|otherwise", before)):
            actor = before
        after = value[op.end():cuts[i+1]].strip(" ,;:")
        # Never transfer a modal through a semicolon to a different proposition.
        if re.search(r"[–—:]\s*\([a-z0-9]\)", after) and re.search(r";\s*(?:and|or)?\s*\([a-z0-9]\)", after):
            yield actor, op.group(), after, i in ambiguous
            continue
        first, *others = after.split(";")
        yield actor, op.group(), first, i in ambiguous
        for fragment in others:
            yield "", "", fragment, True


def _has(pattern, text):
    return bool(re.search(r"\b(?:"+pattern+r")\b", text))


def _relations(subject, action):
    """Return the components directly expressed by this predicate and its arguments."""
    subject = subject.rsplit(',', 1)[-1].strip()
    full = subject+' '+action
    def act(pattern):
        return _has(pattern, action)
    def has(pattern):
        return _has(pattern, full)
    result = r"decisions?|determinations?|outcomes?|outputs?|predictions?|recommendations?|results?|judg[e]?ments?"
    people = r"affected|impacted|individuals?|persons?|people|applicants?|users?|consumers?|customers?|recipients?|claimants?|subjects?"
    explanation = r"explanations?|explanatory information|reasons?|rationale|meaningful account|logic|grounds|basis"
    system = r"systems?|models?|operations?|ai|automated|algorithm\w*|automation|processing|tools?|applications?|deployments?"
    disclosure = r"provid\w*|explain\w*|tell|give\w*|communicat\w*|disclos\w*|inform(?:s|ed|ing)?|notify|publish(?:es|ed|ing)?|receive|obtain|supply|access|request"
    scrutiny = r"review\w*|audit\w*|scrutin\w*|evaluat\w*|assess\w*|check\w*|verif\w*|test\w*|monitor\w*|examin\w*|validat\w*"
    body = r"boards?|committees?|regulators?|governing bod\w*|oversight bod\w*|authorit(?:y|ies)|governance|oversight panel"
    if has(result) and not (has(body) and not has(system) and not has(people)) and (act(r"explain(?:s|ed|ing)?") or (act(disclosure) and has(explanation) and
            (act(r"reasons? (?:for|behind|on which)|grounds for|basis (?:for|of)|explanations?|logic|rationale") or
             _has(explanation, subject)))):
        yield "A.1", 1
    if act(disclosure) and has(r"uncertaint\w*|confidence|probabilit\w*") and has(r"limit\w*|errors?|accuracy|reliability"):
        yield "A.1", 2
    if has(people) and (act(disclosure) and has(explanation) or act("explain") and has(result)) and (
            act(r"(?:to|for|by|enable|give|tell|inform|make) (?:\w+ ){0,4}(?:"+people+r")") or
            (_has(people, subject) and act(r"obtain|receive|request|access|be (?:told|given|provided|informed)"))):
        yield "A.1", 3
    elif act(r"(?:request|obtain|receive|access) (?:\w+ ){0,3}(?:explanations?|explanatory information|reasons?)") and has(people):
        yield "A.1", 3
    if act(scrutiny+r"|match\w*|align\w*|correspond\w*|consisten\w*|compar\w*|report\w*") and (
        has(r"(?:operat\w*|work\w*|perform\w*|behav\w*|function\w*) as (?:intended|designed|specified)") or
        (has(r"intended|declared|stated|specified") and has(r"purposes?|objectives?|goals?") and has(r"actual|implemented|behaviou?r|in practice"))):
        yield "A.2", 1
    if has(r"tests?|testing|evaluation|validation") and has(r"deploy\w*|production|in use|operation") and has(r"behav\w*|performance") and act(r"same|consisten\w*|compar\w*|match\w*|correspond\w*"):
        yield "A.2", 2
    if act(scrutiny+r"|detect\w*|prevent\w*|identify|guard against") and has(r"mislead\w*|decept\w*|conceal\w*|gaming|deceiv\w*"):
        yield "A.2", 3
    bounds = r"(?:operat\w*|action|resource|access|permission) (?:boundaries|limits?|constraints?|restrictions?|scope)"
    if (act(r"(?:set|define|specify|establish|enforce|maintain|document|impose|respect)\w*") and has(bounds+r"|(?:limits?|boundaries|constraints?) (?:for|on|of) (?:\w+ ){0,3}(?:operations?|actions?|resources?|access)")) or (
        act(r"(?:limit|restrict|cap|constrain)(?:ed|ing)? (?:\w+ ){0,3}(?:actions?|resources?|access|permissions?|operations?)(?! (?:requests?|forms?|records?|logs?|reports?|only if|if|unless))") or
        act(r"(?:operate|act) (?:only )?within (?:\w+ ){0,3}(?:limits?|boundaries|scope)") or
        _has(r"access|resources?|permissions?|operations?|actions?", subject) and act(r"be (?:limited|restricted|constrained|capped)")):
        yield "A.3", 1
    if (act(r"(?:document|specify|describe|include|publish)\w*") and
            act(r"(?:permitted|operational|intended|authori[sz]ed) (?:scope|uses?|domain)") and
            act(r"limits?|limitations|guardrails?|constraints?|boundaries")):
        yield "A.3", 1
    if (_has(r"systems?|models?|ai|tools?|software|applications?|platforms?", full) and
            act(r"(?:put|input|enter|upload|send|transmit|submit|share|transfer|disclose|process|store)\w*") and
            act(r"(?:personal|private|sensitive|confidential|classified|protected) (?:data|information|records?|material)")):
        yield "A.3", 1
    if has(system) and act(r"interrupt\w*|deactivat\w*|disengag\w*|halt\w*|shut[- ]?down|suspend\w*|switch\w* off|stop(?:s|ped|ping)?|paus\w*|disabl\w*|overrid\w*|overrul\w*|take over|terminat\w*") and not act(r"(?:stop|suspend|disable|terminate|interrupt) (?:\w+ ){0,2}(?:payments?|benefits?|accounts?|logs?|testing|training|monitoring|reviews?|users?|reports?)"):
        yield "A.3", 2
    if has(r"authori[sz]ed|accountable|responsible|supervisor\w*|officers?|officials?|human\w*|managers?|executives?|committees?|boards?|directors?|oversight|senior|competent authority") and (
        act(r"escalat\w*|refer\w* (?:\w+ ){0,5}to|submit\w* (?:\w+ ){0,6}for (?:approval|review)|(?:seek|obtain|request|secure) (?:[()\w'-]+ ){0,8}(?:approval|authori[sz]ation|consent)") or
        (act(r"report\w* (?:\w+ ){0,6}to|notify|alert") and has(r"breach\w*|risk\w*|incidents?|violat\w*|fail\w*|concerns?|danger\w*|threat\w*"))):
        yield "A.3", 3
    if has(r"confidence|probabilit\w*|uncertaint\w*|calibrat\w*"):
        if has(r"observed|empirical|actual|ground truth|measured|calibrat\w*") and has(r"accuracy|outcomes?|frequenc\w*|correctness|calibrat\w*") and act(scrutiny+r"|compar\w*|measur\w*"):
            yield "A.4", 1
        if has(r"populations?|samples?|datasets?|data sets?|subgroups?|cohorts?") and act(r"use|specif\w*|defin\w*|identif\w*|measur\w*|evaluat\w*|test\w*|compar\w*"):
            yield "A.4", 2
        if has(r"thresholds?|tolerances?|error rate") and act(r"review\w*|correct\w*|recalibrat\w*|suspend\w*|retest\w*"):
            yield "A.4", 3
    elif has("accuracy") and has(r"populations?|samples?|datasets?|data sets?|subgroups?|cohorts?") and act(r"use|specif\w*|defin\w*|identif\w*|measur\w*|evaluat\w*|test\w*"):
        yield "A.4", 2
    if has(r"rights?|privacy|safety|liberty|dignity|personal data|freedoms?") and act(r"restrict\w*|prohibit\w*|permission|permitted|allow\w*|limit\w*") and has(r"protect\w*|safeguard\w*|unless|only if|condition\w*"):
        yield "Q1", 1
    if has(r"protection\w*|safeguard\w*|rights?") and has(r"restrict\w*|permission|obligation") and act(r"(?:equally|same|equivalent) (?:\w+ ){0,3}(?:force|enforce\w*)"):
        yield "Q1", 2
    if has(r"rights?|protection\w*|safeguard\w*") and has(r"breach\w*|violat\w*|deni\w*|fail\w*|infring\w*") and act(r"remed\w*|redress|appeal\w*|compensat\w*|challenge\w*"):
        yield "Q1", 3
    if has(r"smallest|small (?:\w+ ){0,2}(?:providers?|entities|businesses|organi[sz]ations?|enterprises?)|individual actors?|microenterprises?") and has(r"burdens?|proportion\w*|effects?|impact\w*|costs?|feasib\w*") and act(scrutiny+r"|consider\w*|account|weigh\w*|minimi[sz]\w*"):
        yield "Q2", 1
    if has(r"all|every|universal\w*|comparable|similar|equivalent") and has(r"actors?|organi[sz]ations?|providers?|cases?|individuals?|entities|applicants?") and has(r"same|consistent\w*|equal\w*|uniform\w*") and act(r"apply|treat\w*|use|decide\w*|assess\w*|ensure\w*|follow\w*"):
        yield "Q2", 2
    if has(r"exception\w*|exemption\w*|derogation\w*|waivers?|departures?") and has(r"justif\w*|reasons?|grounds|rationale") and act(r"document\w*|record\w*|review\w*|explain\w*|written|in writing|publish\w*|provide\w*"):
        yield "Q2", 3
    if has(result+r"|polic(?:y|ies)|deployments?|systems?|orders?|rulings?") and act(r"revis(?:e|ed|ing|ion)|overturn\w*|rescind\w*|revers(?:e|ed|al|ing)|roll[- ]?back|withdraw\w*|revoke\w*|reconsider\w*|set aside|correct(?:ed|ing)?|annul\w*|amend\w*|(?:vary|substitute) (?:the |a |that )?(?:decision|ruling|order|determination)"):
        yield "Q3", 1
    if act(r"decommission\w*|phas\w* out|retir\w*|withdraw (?:\w+ ){0,3}(?:system|model) from use") and has(r"safe\w*|transition\w*|minimi[sz]\w* (?:\w+ ){0,3}(?:risks?|harms?)"):
        yield "Q3", 2
    if has(r"irreversib\w*|cannot be undone|permanent\w*") and has(r"justif\w*|proportion\w*|reasons?") and has(r"authoris\w*|authoriz\w*|approv\w*|authority"):
        yield "Q3", 3
    if has(body):
        if has(r"independen\w*|external\w*|themselves") and act(r"audit\w*|review\w*|scrutin\w*|oversee\w*") and (
            act(r"(?:review|audit|scrutinise|scrutinize) (?:\w+ ){0,3}(?:"+body+r")") or act(r"undergo|be (?:\w+ ){0,2}(?:audited|reviewed|scrutini[sz]ed)|subject to")):
            yield "G.1", 1
        if has(r"decisions?|actions?|rules?|orders?|rulings?|refusals?|determinations?|directives?|resolutions?") and act(
                r"(?:challenge|appeal|contest|seek review of|seek redress|right of appeal|lodge an appeal|file an appeal)(?! (?:court|tribunal|board|panel))") and not act(
                r"(?:court|board|tribunal|panel) of appeals?|appellate (?:court|tribunal)"):
            yield "G.1", 2
        if act(r"publish\w*|disclos\w*|make (?:\w+ ){0,4}public") and has(r"reasons?|reasoning|rationale|grounds"):
            yield "G.1", 3

def _classify(actor, op, action, context, ambiguous):
    if not op or not actor.strip() or not action.strip(' .;') or ambiguous or UNCERTAIN.search(context):
        return "review"
    if _has(r"no obligation|no requirement|not necessary|not obliged|not required", actor):
        return "review"
    if op in ("is to", "are to") and _has(r"purpose|goal|objective|aim|intent|plan|intention|proposal|function|reason", actor):
        return "review"
    if op in ("is to", "are to") and not re.search(r"(?:\(\d+\)|\([a-z]\)|\b(?:section|subsection|article|regulation)\b)", context):
        return "review"
    if op in ("shall have power to", "must have power to", "shall have the power to",
              "must have the power to", "shall have the right to", "must have the right to"):
        return "power"
    if actor.endswith(("purpose", "objective", "goal")):
        return "review"
    if _has(r"exclusive jurisdiction|territorial jurisdiction", action):
        return "review"
    if (op in ("may not", "cannot", "can not", "should not") or
            _has(r"no|never|not|neither|whether|if|unless|without|previously", actor.rsplit(",", 1)[-1]) or
            re.search(r"^(?:not|never|fail to|refuse to|avoid|decline to|prevent|prohibit|forbid)\b", action) or
            re.search(r"\b(?:and|or|but) (?:not|never)\b", action) or
            re.search(r"\b(?:whether|instead of|rather than|without)\b", action)):
        return "review"
    if re.search(r"^(?:say|state|write|record|note|describe|publish|explain) (?:that |whether |the possibility |a (?:plan|statement) )", action):
        return "review"
    if re.search(r"^(?:train|teach|learn|study|research|design a plan|prepare a plan|plan|aim|attempt|try|discuss|propose|recommend|explore|investigate|mention|encourage|suggest|examine the possibility of|seek advice|be aware of|avoid|decide if)\b", action):
        return "review"
    if (IRRELEVANT.match(action) and not re.match(r"(?:report on whether|assess whether|consider (?:the )?(?:burden|impact))", action)):
        return "review"
    if _has(r"(?:does|do|did) not require|exempt from|never|no duty|not obliged|no obligation", context):
        return "review"
    if RELEASE.search(op):
        return "negative"
    if GUIDANCE.search(op):
        return "guidance"
    if re.match(r"^(?:be able to|have the (?:ability|capacity) to)", action):
        return "power"
    if POWER.search(op):
        return "power"
    return "conditional" if CONDITION.search(context) else "duty"


def _status(kinds):
    if "negative" in kinds and kinds.intersection(("duty", "conditional", "guidance", "power")):
        return "mixed"
    for name in ("duty", "conditional", "negative", "guidance", "power", "review"):
        if name in kinds:
            return name
    return "unresolved"


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def score(text, *, automatic, source_sha256):
    """Score each part once. Keep at least one witness for each observed direction."""
    text_hash = _sha(text.encode())
    if automatic["extracted_text_sha256"] != text_hash:
        raise ValueError("Different source extraction")
    rows = automatic["criteria"]
    if tuple(r["criterion_id"] for r in rows) != CODES or any(len(r["components"]) != 3 for r in rows):
        raise ValueError("Unknown rubric")
    eligible = automatic["evidence_eligible"] is True and bool(text.strip())
    result = dict(schema=SCHEMA, method_sha256=_sha(Path(__file__).read_bytes()), source_sha256=source_sha256,
                  extracted_text_sha256=text_hash, eligible=eligible, examined=0, oversized=0,
                  parts=[], counts=None, total_required=24, duty_credit=None, operational_status="NOT_ESTABLISHED")
    result["withheld"] = None
    if not eligible:
        result["withheld"] = "source"
        return result
    # Do not turn lack of recognisable English into a measured zero.
    if not _has(r"the|a|an|this|that|for|to|are|must|shall|should|may|can|is|of|not|with", text.lower()):
        result["withheld"] = "language"
        result["eligible"] = False
        return result
    breaks = [m.end() for m in re.finditer(r"\r\n?|\n", text)]

    def witness(start, end):
        quote = text[start:end]
        return dict(start_char=start, end_char=end, exact_quote=quote, extracted_line=1+bisect.bisect_right(breaks, start),
                    quote_sha256=_sha(quote.encode()), evidence_id=f"READ-{start}-{end}")

    by_part = {(cid, n): ([], Counter()) for cid in CODES for n in range(1, 4)}
    units = list(_units(text))
    for idx, (a, b, stem, example, oversized) in enumerate(units):
        result["examined"] += 1
        if oversized:
            result["oversized"] += 1
            continue
        original = " ".join(text[a:b].split()).lower()
        value = ITEM.sub("", original).strip()
        intro = " ".join(text[slice(*stem)].split()).lower() if stem else ""
        context = intro+" "+original
        if stem and a-stem[0] <= MAX_QUOTE and re.search(r"[—–]$", intro):
            # For paired alternatives keep the preceding branch with the
            # introductory subject. Never treat it as the operative predicate.
            stem = (stem[0], stem[0]+len(text[stem[0]:a].rstrip()))
        # Include explicit downstream restrictions and numbered dependencies in
        # the quotation. Score only the original action, never the appended text.
        quote_end = b
        for x, y, _, _, _ in units[idx+1:idx+4]:
            if y-a > MAX_QUOTE or text[quote_end:x].strip() or not FOLLOW.match(text[x:y]):
                break
            quote_end = y
        if re.match(r"^then\b", value):
            for x, y, _, _, _ in reversed(units[max(0,idx-8):idx]):
                if a-x > MAX_QUOTE or '<!-- PDF page' in text[x:a]:
                    break
                if re.search(r"\bif\s*[:—–]$", text[x:y], re.I):
                    stem = (x, x+len(text[x:a].rstrip()))
                    break
        # Keep headings, examples and list conditions attached to the source.
        # A quoted or disputed duty cannot become an affirmative finding.
        seen = set()
        for actor, operator, action, unclear in _frames(value, intro):
            action = action.strip(" :,;")
            kind = _classify(actor, operator, action, context, example or unclear)
            if stem and OP.search(value) and re.search(r"\b(?:need not|not|no|except|unless|exempt\w*)\b", intro):
                kind = "review"
            if not operator and not re.search(r"\b(?:should|right|must|shall|review|policy|decision|system|appeal|access|prohib\w*|require\w*|explain\w*|withdraw\w*|disclos\w*|revers\w*)\b", value):
                continue
            keys = set(_relations(actor, action))
            linked = None
            # Resolve only a direct reference to the immediately preceding
            # decision, in the same paragraph and with a named decision maker.
            if idx and re.search(r"\b(?:that|such|this|its) (?:decision|ruling|order)\b", action):
                u, v, _, _, _ = units[idx-1]
                antecedent = " ".join(text[u:v].lower().split())
                if (v-u <= 700 and not text[v:a].strip() and len(text[v:a].splitlines()) <= 1
                        and re.search(r"\b(?:decisions?|rulings?|orders?) of (?:the )?(?:board|committee|regulator|commission|authority)\b", antecedent)
                        and re.match(r"(?:seek review of|appeal|challenge|contest)\b", action)):
                    linked = (u, v)
                    keys.add(("G.1", 2))
            restriction = (operator in ("must not", "shall not", "is prohibited from", "are prohibited from") and
                           re.match(r"^(?:put|input|enter|upload|send|transmit|submit|share|transfer|disclose|process|store|release|publish)\w*\b", action) and
                           _has(r"(?:personal|private|sensitive|confidential|classified|protected) (?:data|information|records?|material)", action))
            if restriction:
                keys.add(("Q1", 1))
            for key in sorted(keys):
                # A condition or exception is not the commanded action.
                if operator and re.search(r"\b(?:if|when|unless|except|before|after|where)\b", action):
                    main = re.split(r"\b(?:if|when|unless|except|before|after|where)\b", action, 1)[0]
                    if (main.strip(" ,") and key not in set(_relations(actor, main)) and
                            key not in {("Q1", 1), ("Q1", 3), ("A.4", 3)} and
                            not re.search(r"\b(?:if|where|when) (?:\w+ ){0,4}(?:feasible|appropriate|possible|applicable|necessary)\b", action) and
                            not _has(r"ensure|enable|such that", main)):
                        kind_for_part = "review"
                    else:
                        kind_for_part = kind
                else:
                    kind_for_part = kind
                if key[0] == "A.1" and _has(r"reasons? for (?:the |a |its )?(?:refusal|denial|delay|extension)", action):
                    kind_for_part = "review"
                if restriction and key in {("A.3", 1), ("Q1", 1)} and kind_for_part == "negative":
                    # A ban on revealing protected data imposes a limitation.
                    kind_for_part = "conditional" if CONDITION.search(context) else "duty"
                if key == ("A.3", 1) and kind_for_part in {"duty", "conditional"} and _has(
                        r"describe|include|publish", action) and not restriction:
                    kind_for_part = "review"
                if quote_end != b and kind_for_part == "duty":
                    kind_for_part = "conditional"
                # Reporting on a review is not necessarily commissioning one.
                # Do not treat routine reporting to a board as escalation.
                if key == ("A.3", 3) and _has(r"report\w* (?:\w+ ){0,6}to", action) and not (
                        _has(r"high[- ]risk|breach\w*|incident\w*|threat\w*|fail\w*|violat\w*|concerns?", context)):
                    continue
                # For access and challenge, requiring that people be able to
                # exercise the right is the requirement being measured.
                if (key in {("G.1", 2), ("A.1", 3)} and kind_for_part == "power" and
                        operator in ("must", "shall", "are required to", "is required to") and
                        action.startswith("be able to ")):
                    kind_for_part = "conditional" if CONDITION.search(context) else "duty"
                if operator in ("may", "can") and re.match(r"^(?:decline|deny|refuse|avoid|omit|ignore|waive|elect not)\b", action):
                    kind_for_part = "review"
                if (key == ("G.1", 2) and linked and operator == "may not"
                        and not (example or unclear or UNCERTAIN.search(context))):
                    kind_for_part = "negative"
                if (key, kind_for_part) in seen:
                    continue
                seen.add((key, kind_for_part))
                evidence, counts = by_part[key]
                counts[kind_for_part] += 1
                if counts[kind_for_part] <= MAX_PER_KIND:
                    entry = dict(**witness(a, quote_end), kind=kind_for_part, operator=operator,
                                 qualified=bool(quote_end != b or CONDITION.search(context)))
                    if linked and key == ("G.1", 2):
                        entry["context"] = witness(*linked)
                    elif stem:
                        entry["context"] = witness(*stem)
                    evidence.append(entry)
    totals = Counter()
    for row in rows:
        for n, component in enumerate(row["components"], 1):
            cid = row["criterion_id"]
            evidence, counts = by_part[cid, n]
            status = _status(set(counts))
            totals[status] += 1
            result["parts"].append(dict(criterion=cid, component=n, name=component["component"],
                status=status, evidence=evidence, omitted=sum(counts.values())-len(evidence)))
    result["counts"] = {k: totals[k] for k in STATUS}
    # A split or skipped unit could contain a counterexample to a positive.
    if result["oversized"]:
        result["withheld"] = "length"
    elif not any(totals[k] for k in STATUS if k not in ("review", "unresolved")):
        result["withheld"] = "insufficient"
    else:
        result["duty_credit"] = totals["duty"]+totals["conditional"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--scope", default="unknown", choices=("declared_full_document", "excerpt", "unknown"))
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts import laif_research_report as report
    source = args.source.resolve()
    prepared = report._prepare_local(source, "auto-local", None)
    dossier = report.build_dossier(source, source_scope=args.scope, prepared=prepared)
    data = score(prepared.extraction.text, automatic=dossier["automatic_criteria"], source_sha256=prepared.source_sha256)
    print(json.dumps(dict(source=dossier["source"], baseline_method=dossier["automatic_criteria"]["method_sha256"],
                          trial=data), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
