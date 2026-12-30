"""Open selected text with missing role wording exposed. No new model calls or verdicts."""
import argparse
from html import escape
import json
from pathlib import Path

from scripts import laif_evidence_chain as chain
from scripts import laif_inspect_chain as inspect

PROMPTS = {
    "subject": "Who or what is the subject of the clause?",
    "agent": "Who carries out the action?",
    "capacity": "In what capacity does the person act?",
    "action": "What action does the clause describe?",
    "object": "What is affected by the action?",
    "condition": "What has to happen first?",
    "exception": "Which cases are excluded?",
    "trigger": "When does the rule apply?",
    "consequence": "What happens as a result?",
    "recipient": "Who receives the information or benefit?",
    "modal": "Is this required, permitted or optional?",
}
TITLES = {"EXPLICIT": "Proposed provision", "CONTRARY": "Proposed exclusion",
          "selection": "Selected for inspection"}


def merge(intervals, text, *, spacing=True):
    result = []
    for a, b in sorted(map(tuple, intervals)):
        if result and (a <= result[-1][1] or spacing and text[result[-1][1]:a].isspace()):
            result[-1][1] = max(b, result[-1][1])
        else:
            result.append([a, b])
    return result


def audit(index, selections, window=None):
    """Compare each side against the source separately. Never borrow the opposite side."""
    text = index.text
    lo, hi = window or (0, len(text))
    if not 0 <= lo < hi <= len(text):
        raise ValueError("Invalid window")
    sides, gaps = {}, set()
    for w in selections:
        side = w.get("direction", "selection")
        a, b = w["start"], w["end"]
        if side not in TITLES or not lo <= a < b <= hi or index.span(a, b)["quote"] != w["quote"]:
            raise ValueError("Invalid selection")
        sides.setdefault(side, []).append((a, b))

    results = []
    for side, spans in sides.items():
        anchors = merge(spans, text, spacing=False)
        display = list(spans)
        missing = {}
        seen = set()
        for a, b in anchors:
            found = index.ctx.inspect(a, b)
            gaps.update(found["gaps"])
            for part in found["parts"]:
                u = index.units[part["unit"]]
                if lo <= u["start"] < u["end"] <= hi:
                    display.append((u["start"], u["end"]))
                else:
                    gaps.add("related text crosses the reading window")
            for j in index.ctx.overlaps(a, b):
                if j in seen:
                    continue
                seen.add(j)
                for op in index.operations(j):
                    if not any(x < op["end"] and op["start"] < y for x, y in anchors):
                        continue
                    for k, v in op["roles"].items():
                        x, y = v["start"], v["end"]
                        if not lo <= x < y <= hi:
                            gaps.add("role crosses the reading window")
                        elif not any(l <= x and y <= r for l, r in anchors):
                            missing[k, x, y] = dict(role=k, **v)
                            display.append((x, y))
        # Follow the document structure, including governing list stems and their siblings.
        links, issues = index.dependencies(sorted(seen))
        gaps.update(issues)
        related = []
        for link in links:
            a, b = link["start"], link["end"]
            if not lo <= a < b <= hi:
                gaps.add("linked passage crosses the reading window")
            else:
                display.append((a, b))
                related.append(link)
        results.append(dict(related=related, direction=side, cited=anchors, outside=list(missing.values()),
                            display=merge(display, text)))
    for row in results:
        row["shared"] = any(a < y and x < b for other in results if other is not row
                            for a, b in row["cited"] for x, y in other["cited"])
    if index.ctx.partial:
        gaps.add("incomplete map")
    return dict(sides=results, gaps=sorted(gaps))


def highlight(text, display, cited):
    a, b = display
    output = []
    cursor = a
    for x, y in cited:
        x, y = max(x, a), min(y, b)
        if x < y:
            output.append(escape(text[cursor:x])+"<mark>"+escape(text[x:y])+"</mark>")
            cursor = y
    return "".join(output)+escape(text[cursor:b])


def render(text, review):
    if review["text_sha256"] != chain.doc.digest(text):
        raise ValueError("Changed source")
    index = chain.Index(text)
    html = ["""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<title>LAIF · Check the evidence</title>
<style>
body{max-width:62rem;margin:auto;padding:1.2rem;color:#153638;font:1.05rem/1.55 system-ui;overflow-wrap:anywhere}
h1,h2,h3{line-height:1.2} article{margin:1rem 0;border:1px solid #b2ccca;padding:1rem;border-radius:.6rem}
blockquote{white-space:pre-wrap;border-left:4px solid #18766b;margin:.5rem 0 1.2rem;padding:.85rem;background:#eff7f7}
mark{background:#ffdf9a;color:#251700}summary{font-weight:600;cursor:pointer}
summary:focus-visible{outline:3px solid #18766b}small{font-size:.9rem}
</style><main><strong>LAIF · Not yet judged</strong><h1>Check the evidence</h1>
<p><strong>This file contains source text. Keep it with the original.</strong></p>
<p>Highlighted text is the selection. Surrounding text may qualify it. Grammar can suggest
who acts or what is excluded. Check each suggestion against the source.</p>"""]
    q = review.get("question")
    if q:
        html.append(f'<h2>{escape(q["component"])} · {escape(q["function"])}</h2>'
                    f'<details><summary>What does this question cover?</summary>{escape(q["scope"])}</details>')
    html.append("<details><summary>Six questions to check the wording</summary><ol>"
                +"".join(f"<li>{escape(q)}</li>" for q in chain.QUESTIONS)+"</ol></details>")
    if "extraction_limits" in review:
        html.append("<p>"+escape(str(review["extraction_limits"]))+"</p>")
    windows = review.get("windows") or [dict(selected=review["anchors"], window=[0, len(text)])]
    for i, window in enumerate(windows, 1):
        start, end = window["window"]
        if len(windows) > 1:
            html.append(f"<h2>Reading {i} · Characters {start+1}–{end}</h2>")
        result = audit(index, window["selected"], (start, end))
        messages = {m.replace("_", " ").replace("inspect the full referenced section",
                                                           "check full referenced section") for m in result["gaps"]}
        for message in sorted(messages):
            html.append("<p>Check coverage · "+escape(message)+"</p>")
        if not result["sides"]:
            html.append("<p>No passage selected. This does not establish absence.</p>")
        for side in result["sides"]:
            html.append("<article><h2>"+TITLES[side["direction"]]+"</h2>")
            if side["shared"]:
                html.append("<strong>The two proposals share wording. Check whether they apply to distinct cases.</strong>")
            def contains_selection(interval):
                a, b = interval
                return any(a < y and x < b for x, y in side["cited"])

            def show(interval):
                a, b = interval
                html.append(f'<small>Characters {a+1}–{b}</small><blockquote>'
                            +highlight(text, interval, side["cited"])+"</blockquote>")

            for interval in side["display"]:
                if contains_selection(interval):
                    show(interval)
            if side["outside"]:
                html.append("<h3>Wording outside this selection</h3>"
                            "<p>Check these possible connections. The extra words may belong to another action.</p><ul>")
                grouped = {}
                for item in side["outside"]:
                    prompt = PROMPTS.get(item["role"], "Does the surrounding wording change the rule?")
                    grouped.setdefault(prompt, []).append(f'{item["start"]+1}–{item["end"]}')
                for prompt, positions in grouped.items():
                    html.append(f'<li>{escape(prompt)} <small>Check characters {", ".join(positions)}</small></li>')
                html.append("</ul>")
            separate = [r for r in side["display"] if not contains_selection(r)]
            if separate:
                html.append("<h3>Other passages to check</h3><p>These passages are outside the selection.</p>")
            if side["related"]:
                html.append("<details><summary>Why show surrounding passages?</summary><ul>")
                for item in side["related"]:
                    reasons = sorted({cause["kind"] for cause in item["reasons"]})
                    html.append(f'<li>Characters {item["start"]+1}–{item["end"]} · {escape(", ".join(reasons))}</li>')
                html.append("</ul></details>")
            for interval in separate:
                show(interval)
            html.append("</article>")
        for gap in index.between(window["selected"]):
            if gap.get("spacing"):
                continue
            a, b = gap["start"], gap["end"]
            html.append(f"<h3>Between selections · Characters {a+1}–{b}</h3>")
            if gap["omitted"]:
                html.append("<p>Long interval. Open the source text below to check intervening conditions.</p>")
            else:
                html.append("<p>Check whether these words change the scope of either selection.</p>"
                            f'<blockquote>{escape(gap["quote"])}</blockquote>')
        if window.get("earlier_only"):
            html.append("<details><summary>Check earlier proposals</summary>"
                        "<p>These may have been rejected. They do not add evidence to either side.</p>")
            for w in window["earlier_only"]:
                html.append(f'<small>{TITLES[w["direction"]]} · Characters {w["start"]+1}–{w["end"]}</small>'
                            f'<blockquote>{escape(w["quote"])}</blockquote>')
            html.append("</details>")
        html.append("<details><summary>Read the entire source window</summary><blockquote>"
                    +escape(text[start:end])+"</blockquote></details>")
    html.append("<small>Extracted text SHA-256 · "+review["text_sha256"]+"</small></main></html>")
    return "".join(html)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--selection", type=Path)
    group.add_argument("--receipt", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--html", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.receipt:
        from scripts import laif_reading_context as saved
        review = inspect.build(args.source, None, args.receipt, args.archive)
        text, digest = saved.reader.read_source(args.source)
        if digest != review["source_sha256"]:
            raise ValueError("Source changed")
    else:
        from scripts.laif_provision_review import prepare
        if args.archive:
            parser.error("--archive requires --receipt")
        record = json.loads(args.selection.read_bytes(), object_pairs_hook=inspect._unique)
        if not isinstance(record, dict) or record.get("schema") not in (chain.LEGACY, chain.SCHEMA):
            raise ValueError("Expected a selection download")
        q = record.get("question", {})
        if not isinstance(q, dict):
            raise ValueError("Invalid question")
        expected = inspect.build(args.source, record.get("selected"), component=q.get("component"),
                                 schema=record["schema"])
        if json.dumps(record, sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise ValueError("Selection differs from source")
        review = expected
        text, _ = prepare(args.source)
    page = render(text, review)
    with args.html.open("x", encoding="utf8", newline="\n") as out:
        out.write(page)


if __name__ == "__main__":
    main()
