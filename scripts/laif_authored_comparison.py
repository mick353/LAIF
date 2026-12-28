"""Compare retained evidence and automatic output. Run with python -m scripts.laif_authored_comparison."""
from __future__ import annotations

from collections import Counter
import hashlib
import sys
import json
from pathlib import Path

from laif_spec import ASSESSMENT_CRITERIA
from scripts.laif_auto_criteria import judge
from scripts.laif_functional_evidence import analyse
from scripts.laif_criteria_review import validate_criteria_review
from scripts.laif_process_document import extract_document

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs/verification"
ANNOTATIONS = DOCS / "2026-11-07-real-source-assurance"
REVIEWS = DOCS / "2026-11-07-readable-evidence"
REGULATORY = DOCS / "2026-11-07/regulatory"
NAMES = {
    "au_dta_policy_v2_1": "Australian DTA policy 2.1",
    "5f667a6f-NIST.AI.1001": "NIST AI RMF 1.0",
    "eu_ai_act_amendment_2026_1744": "EU amendment 2026/1744",
    "eu_ai_act_2024_1689": "Original EU Act 2024/1689",
    "51a29205-OECD_Legal_Instruments": "OECD recommendation",
    "55eccce3-DTAC_Form_2.0_February_2026": "NHS DTAC 2.0",
    "b0ef43db-202324283": "Historical EO 14110",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def require(test, message):
    if not test:
        raise ValueError(message)


def checked_span(text, passage):
    lo, hi = passage["start_char"], passage["end_char"]
    require(type(lo) is int and type(hi) is int and 0 <= lo < hi <= len(text)
            and text[lo:hi] == passage["exact_quote"]
            and sha(text[lo:hi].encode()) == passage["quote_sha256"], "Source span mismatch")
    return lo, hi


def measure(text, automatic, authored, question, provisions=()):
    """Count each authored excerpt once per channel, even with multiple matching hits."""
    cid = authored["criterion_id"]
    require(cid == automatic["criterion_id"] == question["criterion_id"], "Mismatched criterion")
    witnesses = [w for c in automatic["components"] for w in c["witnesses"]]
    spans = [checked_span(text, w) for w in witnesses]
    explicit = [s for s, w in zip(spans, witnesses) if w["polarity"] == "EXPLICIT_REQUIREMENT"]
    core = [checked_span(text, p) for p in question["passages"]]
    context = [checked_span(text, p["context_after"]) for p in question["passages"] if p.get("context_after")]
    indexed = [checked_span(text, p) for p in provisions]
    routed = [s for s, p in zip(indexed, provisions) if any(r["criterion"] == cid for r in p["routes"])]
    locations = question.get("locations", [])
    require(len(locations) == question.get("candidate_count", 0)
            and all(0 <= a < b <= len(text) for a, b in locations), "Invalid candidate locations")
    result = Counter()
    for excerpt in authored["source_excerpts"]:
        a, b = excerpt["start_char"], excerpt["end_char"]
        result["excerpts"] += 1
        for key, ranges in (("rule", spans), ("explicit", explicit), ("core", core),
                            ("with_context", core + context), ("indexed", indexed), ("routed", routed),
                            ("candidates", locations)):
            if any(any(ch.isalnum() for ch in text[max(a, x):min(b, y)]) for x, y in ranges):
                result[key] += 1
        if any(x <= a and b <= y for x, y in core):
            result["contained"] += 1
    return result


def by_id(rows):
    table = {row["criterion_id"]: row for row in rows}
    require(len(table) == len(rows) and set(table) == set(ASSESSMENT_CRITERIA), "Incomplete or repeated criteria")
    return table


def get_review(key, digest, text):
    path = REVIEWS / key / "completed-review.json"
    if not path.exists():
        return {}
    current = read(path)
    previous = read(DOCS / "2026-11-07-substantive-review" / key / path.name)
    dossier = read(path.with_name("research-data.json"))
    require(current["source_sha256"] == previous["source_sha256"] == dossier["source"]["source_sha256"] == digest
            and sha(text.encode()) == dossier["source"]["extracted_text_sha256"], "Review source mismatch")
    require(current["criteria_review"] == previous["criteria_review"], "Review revisions diverged")
    review = validate_criteria_review(current["criteria_review"], text)
    return by_id(review["criteria"])


def report():
    sources = {p.stem: p for p in (ROOT / "docs/verified/raw").glob("*.md")}
    require(set(sources) == set(NAMES), "Reconcile changed retained corpus")
    annotations = {}
    for path in ANNOTATIONS.glob("*/completed-review.json"):
        data = read(path)
        require(data["source_sha256"] not in annotations, "Duplicate annotation source")
        annotations[data["source_sha256"]] = path
    require(len(annotations) == len(sources), "Annotation coverage mismatch")
    results, comparisons, metadata = [], [], []
    same = pairs = 0
    totals = Counter()
    distinct = set()
    coverage = []
    for key, name in NAMES.items():
        path = sources[key]
        digest = sha(path.read_bytes())
        require(digest in annotations, "Annotation source mismatch")
        text = extract_document(path, "builtin").text
        judged = judge(text)
        rules = by_id(judged["criteria"])
        questions = by_id(judged["review_questions"])
        author = get_review(key, digest, text)
        if author:
            provisions = analyse(text, eligible=True)["items"]
            covered = set()
            for p in provisions:
                covered.update(range(*checked_span(text, p)))
            coverage.append(f"{len(covered) / len(text):.1%} of {name}")
            distinct.update((key, e["start_char"], e["end_char"]) for row in author.values()
                            for e in row["source_excerpts"])
        decisions = REGULATORY / (key + ".decisions.json")
        attributed = {}
        if decisions.exists():
            record = read(decisions)
            require(record["source_text_sha256"] == digest and record["document_id"] == key
                    and sha((ROOT / record["assessment_path"]).read_bytes()) == record["assessment_sha256"],
                    "Regulatory assessment mismatch")
            attributed = by_id(record["criteria_findings"])
        links = [f"[Issue annotations]({annotations[digest].relative_to(DOCS).as_posix()})"]
        if author:
            links.append(f"[Source-bound review]({REVIEWS.name}/{key}/completed-review.json)")
        if attributed:
            links.append(f"[Regulatory reading]({decisions.relative_to(DOCS).as_posix()})")
        metadata.append(f"| [{name}](../verified/raw/{path.name}) | {digest[:12]} | {' · '.join(links)} |")
        results += [f"### {name}", "", "| Criterion | Rule label | Explicit parts | Source-bound author | Regulatory reading |",
                    "|---|---|---:|---|---|"]
        for cid in ASSESSMENT_CRITERIA:
            rule = rules[cid]
            label = rule["determination"]
            authored = author.get(cid, {}).get("determination", "—")
            regulatory = attributed.get(cid, {}).get("determination", "—")
            results.append(f"| {cid} | {label} | {rule['supported_component_count']} | {authored} | {regulatory} |")
            if author:
                pairs += 1
                same += authored == label
                stats = measure(text, rule, author[cid], questions[cid], provisions)
                totals.update(stats)
                counts = " | ".join(str(stats[k]) for k in ("excerpts", "rule", "explicit", "routed", "candidates", "core", "with_context", "contained"))
                comparisons.append(f"| {name} | {cid} | {'same' if authored == label else '**different**'} | {counts} |")
        results += [""]
    return "\n".join([
        "# What do the automatic checks miss?", "",
        "28 December 2026 · Retrospective diagnostic of seven retained extracts. Run "
        "`python -B -m scripts.laif_authored_comparison` from the checkout to print this report.", "",
        f"The automatic and source-bound reviews share a label on **{same} of {pairs} criteria**. "
        f"Of {totals['excerpts']} authored excerpts, **{totals['rule']}** overlap a rule witness for the same criterion "
        f"and **{totals['explicit']}** overlap an explicitly credited witness. A matching label can hide different evidence.", "",
        f"The full candidate list overlaps **{totals['candidates']} of {totals['excerpts']}** criterion-linked excerpts. "
        f"The displayed core passages overlap **{totals['core']}**. **{totals['contained']}** are wholly contained. "
        "Improving rank alone cannot recover a passage that never entered the candidate list.", "",
        "DTA has four disagreements. On A.3, a mention of scope gives a partial rule label even without an explicit "
        "component match. The author discusses deployment gates and outstanding operational tests. On Q2, Q3 and G.1 "
        "the author finds partial support in proportionality, change review and oversight. The rules find none. "
        "All eight NIST labels coincide. Neither source has independently adjudicated answers.", "",
        "## Source overlap by criterion", "",
        f"The {totals['excerpts']} criterion-linked excerpts reuse {len(distinct)} distinct source spans. "
        "They are correlated. The broad provision index covers " + " and ".join(coverage) + " by extracted "
        f"characters. It overlaps {totals['indexed']} excerpts if topic is ignored but only {totals['routed']} "
        "when the passage must be routed to the reviewed criterion. A long block can overlap evidence by chance.", "",
        "Count each authored excerpt once per column. Rule includes all automatic witnesses. Explicit includes "
        "only credited ones. Routed uses the broad provision index for that criterion. The Candidates column counts "
        "overlaps anywhere in the ranked list. Core measures the displayed question passages. With context adds their following "
        "context. Each overlap requires at least one shared letter or digit at the same extracted offsets. "
        "Contained requires one core passage to enclose the whole excerpt. Even full containment cannot prove "
        "the same interpretation. Excerpts can support a limitation or an alternative reading.", "",
        "| Source | Criterion | Label | Excerpts | Rule | Explicit | Routed | Candidates | Core | With context | Contained |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|", *comparisons,
        "| **Total** | | | " + " | ".join(str(totals[k]) for k in ("excerpts", "rule", "explicit", "routed", "candidates", "core", "with_context", "contained")) + " |",
        "", "## All retained sources", "",
        "The seven [issue annotation sets](2026-11-07-real-source-assurance/README.md) do not assign criterion "
        "verdicts. A dash indicates no matching authored determination. Only DTA and NIST supply source-bound "
        "eight-criterion reviews. Their two identical review editions count once. Separate regulatory readings "
        "use different labels. The EU amendment reading also relies on the original Act. These are shown "
        "alongside without treating them as equivalent or adding them to the comparison denominator.", "",
        "Use the built-in extraction of each retained Markdown source. Verify the full file digest against "
        "the annotations, both review editions and the regulatory record where present. Recheck author "
        "offsets on the recorded extraction. Source hashes below are abbreviated. The [NIST citation correction]"
        "(2026-11-18-nist-trace-erratum/README.md) concerns a different historical trace.", "",
        "| Source | SHA-256 prefix | Review records |", "|---|---|---|", *metadata, "",
        "The tables retain rule labels for diagnosis. Explicit parts count individual matches out of three. "
        "Absence of a match says nothing by itself about compliance. These familiar documents cannot provide "
        "a blind test or a population accuracy estimate.", "", *results,
    ])


if __name__ == "__main__":
    sys.stdout.buffer.write(report().encode("utf-8"))
