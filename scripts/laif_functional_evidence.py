"""Extractive review of provisions on the same text used for the automatic checks.

A route identifies something worth reading. It never sets a component's
support, polarity or score. Offsets are Unicode code points, end exclusive.
"""
from __future__ import annotations

from bisect import bisect_right
from collections import Counter
import hashlib
from pathlib import Path
import re

SCHEMA = "laif.functional-evidence.v1"
MAX_ITEMS = 640  # Detailed cards. Additional matches retain their exact source coordinates.
MAX_SPAN = 1800
PAGE = re.compile(r"<!--\s*PDF page \d+\s*-->", re.I)
LABEL = re.compile(r"(?:[A-Z]{1,5}[-.]?)?\d+(?:\.\d+){0,4}[.):]?|\([a-z0-9]+\)")
CAPTION = re.compile(r"^[^\W\d_][\w /&-]{1,44}:\s+\S", re.UNICODE)
BULLET = re.compile(r"^(?:[-*•▪‣]|\(?[a-zA-Z0-9]{1,3}[.)])\s")
EXCEPTION = re.compile(r"\b(?:except(?:ion(?:s)?|ing)?|unless|exempt\w*|subject to|provided that|excluding|other than|however|does not apply|notwithstanding|waiv\w*)\b", re.I)
NEGATIVE = re.compile(r"\b(?:not|never|no|cannot|can't|without|prohibit\w*|forbid\w*|denied|barred|forgo|refus\w*)\b", re.I)
TIMING = re.compile(r"\b(?:only (?:if|when|after)|before|after|until|prior to|within|upon|if|whenever|when|during|once|at least|every \d+|quarterly|annually)\b", re.I)
DUTY = re.compile(r"\b(?:shall|must|mandatory|compulsory|required to|needs? to|has to|have to|obliged to|make sure|(?:^|[:;]\s*)ensure that)\b", re.I)
ADVICE = re.compile(r"\b(?:should|recommended?|encourag\w*|advisable|ought to)\b", re.I)
OPTION = re.compile(r"\b(?:can|may|could|permitted|entitled|able to|authori[sz]ed to)\b", re.I)
EXAMPLE = re.compile(r"\b(?:for example|hypothetical|illustrati\w*|suppose|previously|historically|formerly|proposed|draft only)\b", re.I)
CUES = (("Exception or qualification", EXCEPTION), ("Negative wording", NEGATIVE),
        ("Example, proposal or history", EXAMPLE), ("Condition or timing", TIMING),
        ("Duty wording", DUTY), ("Responsibility", re.compile(r"\b(?:responsib\w*|accountab\w*)\b", re.I)), ("Advice", ADVICE), ("Permission or capability", OPTION))

# Routes require a relationship within a short sentence, table entry or list item.
# Context is preserved separately. No concatenation across unrelated statements.
def _pattern(words):
    return re.compile(r"(?<!\w)(?:" + words + r")(?!\w)", re.I)


def _route(code, title, verify, action, subject):
    return code, title, verify, _pattern(action), _pattern(subject)


SYSTEM = r"ai|systems?|models?|automation|processing|operations?|automated|deploy\w*|production|applications?|services?|software|algorithms?|tools?|machines?|outputs?|workflows?"
DECISION = r"decisions?|determinations?|outcomes?|assessments?|predictions?|recommendations?|results?|outputs?|actions?"
GOVERNOR = r"boards?|regulators?|governance|oversight|committees?|decision[- ]makers?|supervisors?|reviewers?|authorit(?:y|ies)|directors?|management|auditors?"
ROUTES = (
    _route("A.1", "Explanation and disclosure", "Who can obtain the reasons for their own result and its limitations?",
           r"explain\w*|explanations?|notify|notifi\w*|disclos\w*|inform(?:ed|ing)?|reasons?|transparen\w*|told|aware|understand\w*|know",
           DECISION + "|" + SYSTEM + r"|affected|users?|individuals?|people|applicants?|uncertaint\w*"),
    _route("A.2", "Purpose and observed behaviour", "What test compares the stated purpose with behaviour in use?",
           r"test\w*|measur\w*|monitor\w*|compar\w*|assess\w*|evaluat\w*|validat\w*|detect\w*|verif\w*",
           r"intended|declared|behaviou?r\w*|actual|mislead\w*|decept\w*|objectives?|drift|outcomes?|performance|in use|in production"),
    _route("A.3", "Intervention and control", "Who can intervene, what triggers action and how is the stop tested?",
           r"paus(?:e[sd]?|ing)|disabl\w*|deactivat\w*|disengag\w*|overrid\w*|overrul\w*|suspend\w*|interven\w*|shut[- ]?down|interrupt\w*|halt\w*|stop(?:s|ped|ping)?|switch off|kill[- ]switch|take over|veto\w*|escalat\w*",
           SYSTEM + "|" + DECISION + r"|human\w*|operators?|person|staff|control|officers?|agents?|manually|use"),
    _route("A.3", "Human review and fallback", "What triggers human review, who performs it and can they change the outcome?",
           r"manual(?:ly)?|human|person|staff|reviewers?|operators?",
           r"review\w*|oversight|overrid\w*|interven\w*|fallback|fall back|approval|check\w*|escalat\w*"),
    _route("Review", "Requests and response times", "When does the period start, what extends it and who must be notified?",
           r"respond\w*|response\w*|request\w*|notify|notifications?|acknowledg\w*|extend\w*|extensions?|deadline\w*",
           r"within|time limit|days?|hours?|delay|weeks?|months?|period|due date|receipt|promptly|provided|as soon as|before|after"),
    _route("A.3", "Authorisation and operating limits", "What requires prior approval and what prevents use outside those limits?",
           r"approv\w*|sign[- ]?off|consent|authori[sz]\w*|limit\w*|restrict\w*|boundar\w*|prohibit\w*|only (?:if|after|when|before|by)|permitted|must not|shall not",
           SYSTEM + r"|testing|trials?|launch\w*|access|permissions?|purposes?|releas\w*|use[ds]?|resources?|data"),
    _route("A.4", "Accuracy and uncertainty", "Which predictions, population and outcomes were compared, and what triggers correction?",
           r"calibrat\w*|confidence|probabilit\w*|uncertaint\w*|error rates?|accuracy|false (?:positives?|negatives?)",
           r"test\w*|validat\w*|evaluat\w*|measur\w*|monitor\w*|observ\w*|thresholds?|samples?|bias|population|dataset\w*|correct\w*|predict\w*|outcomes?|actual"),
    _route("Q1", "Restrictions and protection", "Whose interests are protected, and what enforceable remedy accompanies the restriction?",
           r"limit\w*|restrict\w*|prohibit\w*|deni\w*|exclud\w*|prevent\w*|protect\w*|safeguard\w*|interfer\w*|breach\w*|consent|must not|shall not",
           r"rights?|libert\w*|safety|harms?|privacy|protected|affected|personal (?:data|information)|individuals?|people|remed\w*|discriminat\w*"),
    _route("Q2", "Differences in treatment", "Which groups face different burdens, and how are exceptions justified?",
           r"differen\w*|compar\w*|discriminat\w*|disparit\w*|disproportion\w*|exempt\w*|exceptions?|equitable|bias\w*|fair\w*|proportionate|unequal\w*|equal\w*",
           r"impact\w*|treat\w*|effects?|burdens?|groups?|people|rights?|actors?|entities|individuals?|users?|communities|outcomes?|populations?|business\w*|providers?|organis\w*|organiz\w*|subgroups?"),
    _route("Q3", "Challenge and reversal", "Can an affected person obtain a changed outcome and repair of its effects?",
           r"roll[- ]?back|revers(?:e[sd]?|al|ible|ing)|withdraw\w*|reconsider\w*|overturn\w*|appeal\w*|redress|contest\w*|challeng\w*|remed\w*|revis(?:e[sd]?|ion)|decommission\w*|rescind\w*|correct\w*|rectif\w*|revoke\w*|complain\w*",
           SYSTEM + "|" + DECISION + r"|records?|effects?|harms?|individuals?|users?|persons?|applicants?|affected|polic(?:y|ies)|rights?|errors?|responses?|requests?|ombuds\w*"),
    _route("G.1", "Scrutiny of decision makers", "Who independently reviews the governing body and can question its decisions?",
           r"scrutin\w*|audit\w*|oversight|transparen\w*|accountab\w*|independent\w*|review\w*|challeng\w*|appeal\w*|publish\w*|disclos\w*",
           GOVERNOR),
    _route("Review", "Reporting and records", "Which events trigger reporting, to whom and by when? Check for a separate procedure or exemption.",
           r"notif\w*|report(?:ing|s|ed)?|record\w*|log(?:ged|ging|s)?|register\w*|document(?:ed|ing)?|retain\w*|inventory",
           r"breach\w*|events?|risk\w*|requirements?|obligations?|procedures?|providers?|regulators?|authorit\w*|incidents?|approv\w*|exceptions?|reasons?|decisions?|changes?|systems?|models?|purposes?|stakeholders?|management|results?|tests?|testing"),
    _route("Review", "Accountability and responsibility", "Who owns this action, what evidence must they keep and who reviews the outcome?",
           r"responsib\w*|accountab\w*|assign\w*|appoint\w*|ownership|liable",
           SYSTEM + r"|monitor\w*|content|decisions?|impacts?|incidents?|checks?|manag\w*|risks?|oversight|security|controls?|implement\w*|review\w*"),
    _route("Review", "Testing and release safeguards", "Who decides if the test evidence is sufficient to proceed?",
           r"verif\w*|test\w*|validat\w*|evaluat\w*|review(?:ed|ing)?|exercis\w*|rehears\w*|red[- ]team\w*",
           r"release\w*|deployment|pre[- ]?launch|sign[- ]?off|approval|independent\w*|formal|protocols?|safeguards?|launch|production|controls?|safety|risk\w*"),
    _route("Review", "Purpose and alternatives", "What problem is being addressed, and what alternatives were evaluated?",
           r"(?:operational|business|user|public) needs?|alternatives?|intended purposes?|objectives?|justif\w*",
           SYSTEM + r"|technology|processes|proposed|considered|evaluate\w*"),
    _route("Review", "Data and security controls", "Which assets and processing stages are covered, and who verifies the safeguards?",
           r"protect\w*|threat\w*|minimi[sz]\w*|minimum|retain\w*|delet\w*|secur\w*|encrypt\w*|collect\w*|stor(?:e[ds]?|age)|safeguard\w*|untrusted|unauthori[sz]ed",
           SYSTEM + r"|assets?|information|data|records?|logs?|security program\w*|access|credentials?|lifecycle|privacy|inputs?"),
    _route("Review", "Assurance and monitoring", "Which tests, records and independent checks demonstrate this in practice?",
           r"assurance|audits?|evaluat\w*|test(?:s|ing|ed)?|monitor\w*|validat\w*|certification|re[- ]?certification|traceability|assess\w*|log(?:ged|s|ging)?|document(?:ed|ing)?|record(?:ed|ing|s)?",
           SYSTEM + r"|independent\w*|external|risks?|impacts?|controls?|drift|safety|performance|incidents?|accuracy|decision\w*|quarterly|annually|evidence|rehears\w*|traceability|re[- ]?certification"),
)


def _near(a, b, body):
    # Require two different spans. A noun such as "oversight" cannot match itself.
    right = list(b.finditer(body))
    for left in a.finditer(body):
        for other in right:
            gap = max(left.start(), other.start()) - min(left.end(), other.end())
            if 0 <= gap <= 155:
                return True
    return False


def _blocks(text):
    """Contiguous quotes only. Keep list introductions, adjacent provisos and short table rows."""
    start = end = None
    grouped = False
    row = None
    widths = {}
    last = None
    # For each adjacent pair of related labels, retain all intervening cells.
    # The final row uses the preceding width. Unrelated labels reset the series.
    for number, match in enumerate(re.finditer(r"[^\r\n]+", text)):
        line = match.group().strip()
        if PAGE.fullmatch(line):
            last = None
        if LABEL.fullmatch(line):
            shape = re.sub(r"\d+", "#", line)
            if last and last[0] == shape and 1 <= number-last[1]-1 <= 24:
                widths[last[1]] = number-last[1]-1
                widths[number] = number-last[1]-1
            last = (shape, number)
    cut = False
    for number, match in enumerate(re.finditer(r"[^\r\n]+", text)):
        raw = match.group()
        value = raw.strip()
        if not value:
            continue
        lo, hi = match.start()+len(raw)-len(raw.lstrip()), match.end()-len(raw)+len(raw.rstrip())
        marker = PAGE.fullmatch(value)
        label = LABEL.fullmatch(value)
        if start is not None:
            old = text[start:end]
            blank = bool(re.search(r"(?:\r\n|\r(?!\n)|\n)[ \t]*(?:\r\n|\r|\n)", text[end:lo]))
            list_item = BULLET.match(value)
            # Repeated stand-alone identifiers commonly introduce flattened table rows.
            # Learn the number of cells from a preceding row, independent of the label text.
            in_row = row and row[1] < widths.get(row[0], 2)
            join = not (marker or label or CAPTION.match(value)) and (
                in_row or (grouped and not row and (list_item or (len(old)>65 and not re.search(r"[.!?]$", old)))) or
                (old.endswith((':', ';', '—')) and (len(old)>65 or not blank or list_item
                        or value.endswith((';', '; and', '; or')))) or (list_item and grouped) or
                (not blank and not list_item) or EXCEPTION.match(value))
            if not join or hi-start > MAX_SPAN:
                yield start, end, bool(cut or join)
                start, grouped, cut = None, False, bool(join)
        if marker:
            yield lo, hi, None
            row = None
            continue
        if start is None:
            start = lo
            grouped = bool(label)
            row = [number, 0] if label else None
        elif row:
            row[1] += 1
        if value.endswith(':') or BULLET.match(value):
            grouped = True
        end = hi
        while end-start > MAX_SPAN:
            last = text.rfind(' ', start+MAX_SPAN//2, start+MAX_SPAN)
            stop = last if last > start else start+MAX_SPAN
            yield start, stop, True
            start, cut = stop, True
    if start is not None:
        yield start, end, cut


CLAUSE_BREAK = re.compile(r"(?<=[.!?])\s+|(?:\r\n|\r(?!\n)|\n){2,}|[\r\n]+(?=\s*(?:[-*•▪‣]|\(?[a-zA-Z0-9]{1,3}[.)])\s)|\Z")


def _classify(body):
    links = {}
    # Sentence-local relations avoid splicing an action in one provision onto another.
    start = 0
    for split in CLAUSE_BREAK.finditer(body):
        pos, start = start, split.end()
        clause = body[pos:split.start()]
        if len(clause.split()) < 2:
            continue
        for code, title, question, action, subject in ROUTES:
            if code == "G.1" and len(clause.split()) < 4:
                continue
            if code == "A.4" and not DIRECT.search(clause):
                continue
            if code == "Q3" and not REMEDY.search(clause):
                continue
            if code == "A.2" and not FRAME.search(clause) and not _SYSTEM_CONTEXT.search(clause):
                continue
            if title not in links and _near(action, subject, clause):
                links[title] = dict(criterion=code, title=title, check=question,
                                    focus_start=pos, focus_end=split.start())
    return list(links.values())


MODAL = _pattern(r"need not|(?:is|are) not required to|(?:do|does) not have to|(?:must|shall|should|may|can) not|cannot|must|shall|(?:is|are) required to|should|may|can")
SIGNALS = {"need not": "No duty stated here", "is not required to": "No duty stated here",
           "are not required to": "No duty stated here", "do not have to": "No duty stated here",
           "does not have to": "No duty stated here", "must not": "Prohibition wording",
           "shall not": "Prohibition wording", "cannot": "Negative capability or restriction",
           "may not": "Ambiguous negative", "can not": "Negative capability or restriction",
           "should not": "Advice against", "should": "Advice", "may": "Permission or possibility",
           "can": "Capability or permission"}


def _readings(body):
    """Keep the whole sentence, including conditions. Never assign its force to a neighbouring claim."""
    start = 0
    for stop in CLAUSE_BREAK.finditer(body):
        pos, start = start, stop.end()
        sentence = body[pos:stop.start()]
        if not sentence:
            continue
        markers = list(MODAL.finditer(sentence))
        if not markers:
            continue
        cue = markers[0]
        before = sentence[:cue.start()].strip()
        after = sentence[cue.end():].strip()
        if not before or not after or re.match(r"\d", after):
            continue
        # Distinguish a lead-in from the subject without inferring an unstated actor.
        subject = before.rsplit(",", 1)[-1].strip() if TIMING.match(before) or EXCEPTION.match(before) else before
        if not subject or len(subject) > 130:
            continue
        label = SIGNALS.get(cue.group().lower(), "Requirement wording")
        if (len(markers) > 1 or EXAMPLE.search(sentence) or any(c in sentence for c in '"“”')
                or re.search(r"\b(?:unless|except|instead|but)\b", sentence, re.I) or sentence.endswith("?")
                or NEGATIVE.search(before) or re.search(r"\b(?:deny|denies|whether|claimed|disputed|alleged|suggests?)\b", before, re.I)
                or re.search(r"\b(?:not|never)\b", after, re.I)):
            label = "Check scope and direction"
        yield {"start": pos, "end": stop.start(), "cue_start": pos+cue.start(), "cue_end": pos+cue.end(),
               "subject_start": pos+before.rfind(subject), "subject_end": pos+len(before), "label": label,
               "qualified": bool(EXCEPTION.search(sentence) or TIMING.search(sentence))}


# Scientific measurements and references to correction, models or uncertainty
# alone give no basis for treating a paper as an institutional control document.
FRAME = _pattern(
    r"governance|accountab\w*|policy|policies|procedur\w*|permissions?|regulat\w*|rights|right to|obligations?|"
    r"responsibilities|authori[sz]\w*|authorit\w*|approv\w*|sign[- ]?off|audits?|compliance|consent|oversight|"
    r"operat(?:ors?|ions?)|human review\w*|human control|deploy\w*|release gate|production|safeguards?|"
    r"decision\w*|interven\w*|appeals?|complain\w*|privacy|remed\w*|supervis\w*|requests?|breaches|"
    r"risk management|risk assessment|risk tier\w*|access control|data protection|safety|security|"
    r"inspectors?|managers?|departments?|named person|personnel|human (?:operators?|reviewers?|oversight|intervention)|executives?|contractors?|officers?|organis[ae]\w*|organiz[ae]\w*|agenc(?:y|ies)|"
    r"you|we|staff|employe\w*|providers?|must|shall|compulsory|mandatory|need not|required to|not required|prohibit\w*")
_SYSTEM_CONTEXT = _pattern(SYSTEM + r"|drift|intent\w*|stated|behaviou?r\w*|mislead\w*|decept\w*")
DIRECT = _pattern(r"confidence|uncertaint\w*|probabilit\w*|thresholds?|tolerances?|error rates?|predictions?|subgroups?")
REMEDY = _pattern(r"decisions?|appeals?|redress|applicants?|users?|rights?|people|complain\w*|records?|outcomes?|decommission\w*|roll[- ]?back|affected|revers\w*|polic(?:y|ies)|requests?|determinations?")


def analyse(text, *, eligible):
    result = {"schema": SCHEMA, "method_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "extracted_text_sha256": hashlib.sha256(text.encode()).hexdigest(),
              "eligible": eligible is True and bool(text.strip()), "items": [], "examined": 0,
              "located": 0, "omitted": 0, "topics": {}}
    if not result["eligible"]:
        return result
    if not FRAME.search(text):
        result["scope"] = "NO_GOVERNANCE_CONTEXT"
        return result
    starts = [m.end() for m in re.finditer(r"\r\n?|\n", text)]
    counts = Counter()
    records = []
    intro = None
    family = None
    prior = None
    stem = None
    for start, end, cut in _blocks(text):
        if cut is None:
            intro = family = prior = stem = None
            continue
        result["examined"] += 1
        body = text[start:end]
        label = body.splitlines()[0].strip()
        current = re.sub(r"\d+", "#", label) if LABEL.fullmatch(label) else None
        if CAPTION.match(body):
            current = ":"
        if current != family or not current:
            intro = prior if current and prior and prior[1]-prior[0] <= 600 else None
            if current == ":" and intro and not text[intro[0]:intro[1]].endswith(":"):
                intro = None
        if (not current and prior and prior[1]-prior[0] <= 800
                and re.match(r"(?:specifically|in particular|this (?:includes|applies|means)|these (?:are|include)|for example)\b", body, re.I)):
            intro = prior
        family = current
        if not current and stem and intro is None:
            if start-stem[1] <= MAX_SPAN and not body.rstrip().endswith(":"):
                intro = stem
            else:
                stem = None
        if current or (len(body) < 65 and not body.endswith((".", ":", ";"))):
            stem = None
            if not current:
                intro = None
        if body.endswith(":") and len(body) <= 400:
            stem = (start, end)
        prior = (start, end)
        links = _classify(body)
        cues = [name for name, pattern in CUES if pattern.search(body)]
        if not links:
            if not (DUTY.search(body) or ADVICE.search(body) or (BULLET.match(body) and EXCEPTION.search(body))
                    or re.search(r"\b(?:need not|not required to|do(?:es)? not have to)\b", body, re.I)
                    or (EXCEPTION.search(body) and (OPTION.search(body) or NEGATIVE.search(body)))):
                continue
            links = [dict(criterion="Review", title="Other provision",
                          check="Who has to do what, under which conditions and with which exceptions?",
                          focus_start=0, focus_end=len(body))]
        for link in links:
            focus = body[link["focus_start"]:link["focus_end"]]
            link["markers"] = [name for name, pattern in CUES if pattern.search(focus)]
        counts.update(set(link["criterion"] for link in links))
        result["located"] += 1
        records.append((start, end, cut, cues, links, intro))
    # Bound repeated route prose in large workspace snapshots. Keep an index
    # into the hash-bound extract for every passage outside the detailed cards.
    if len(records) > MAX_ITEMS:
        detailed = {i*(len(records)-1)//(MAX_ITEMS-1) for i in range(MAX_ITEMS)}
        result["omitted"] = len(records)-len(detailed)
        result["additional_locations"] = [
            dict(start_char=a, end_char=b, extracted_line=1+bisect_right(starts, a),
                 quote_sha256=hashlib.sha256(text[a:b].encode()).hexdigest())
            for i, (a, b, *_) in enumerate(records) if i not in detailed]
        records = [records[i] for i in sorted(detailed)]
    for start, end, cut, cues, links, intro in records:
        body = text[start:end]
        result["items"].append(dict(start_char=start, end_char=end, exact_quote=body, extracted_line=1+bisect_right(starts, start),
                                    quote_sha256=hashlib.sha256(body.encode()).hexdigest(), evidence_id=f"PROV-{start}",
                                    cues=cues, routes=links, cut=cut, statements=list(_readings(body))))
        if intro:
            a, b = intro
            result["items"][-1]["context"] = dict(start_char=a, end_char=b, exact_quote=text[a:b],
                evidence_id=f"CONTEXT-{a}", extracted_line=1+bisect_right(starts, a),
                quote_sha256=hashlib.sha256(text[a:b].encode()).hexdigest())
    result["topics"] = dict(sorted(counts.items()))
    return result
