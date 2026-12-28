"""Rebuild exact evidence and linked context offline from a checked Swift receipt.

Run python -m scripts.laif_reading_context SOURCE RECEIPT --output REVIEW.html
"""
import argparse
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from scripts import laif_local_read as reader
from scripts import laif_citation_context as context
from scripts import laif_linked_operations as linked
from scripts import laif_scope_windows as windows
from scripts import laif_model_backend as models


def digest(text):
    return sha256(text.encode()).hexdigest()


def build(text, receipt):
    """Accept only replayed source records. Keep model anchors separate from context."""
    source = receipt["source"]
    if digest(text) != source["extracted_text_sha256"]:
        raise ValueError("Extract changed.")
    lo = source["start_offset"]
    hi = source.get("end_offset")
    if hi is None:
        hi = sum(map(len, reader.source_lines(text)[:source["end_line"]]))
    if (type(lo) is not int or type(hi) is not int or not 0 <= lo < hi <= len(text)
            or digest(text[lo:hi]) != source["passage_sha256"]):
        raise ValueError("Source window mismatch.")

    def checked(pair):
        a, b = pair
        if (type(a) is not int or type(b) is not int or not lo <= a < b <= hi
                or not text[a:b].strip()):
            raise ValueError("Invalid source interval.")
        return a, b

    def key(item):
        a, b = checked((item["start_offset"], item["end_offset"]))
        if (text[a:b] != item["exact_quote"] or digest(text[a:b]) != item["quote_sha256"]
                or text.count("\n", 0, a)+1 != item["extracted_line"]
                or item["direction"] not in ("EXPLICIT", "CONTRARY")):
            raise ValueError("Unverified evidence.")
        return item["direction"], a, b

    reading = receipt["reading"]
    cards = []
    for w in reading["witnesses"]:
        direction, a, b = key(w)
        x, y = checked(w.get("operative_offsets", [a, b]))
        if max(a, x) >= min(b, y):
            raise ValueError("Disjoint operation and selected clause.")
        cards.append(dict(direction=direction, selected=(a, b), anchor=(x, y),
                          envelope=(min(a, x), max(b, y)), restored=x < a or y > b,
                          linked=[]))
    distinct = {}
    for card in cards:
        saved = distinct.setdefault((card["direction"], card["anchor"]), card)
        a, b = card["envelope"]
        x, y = saved["envelope"]
        saved["envelope"] = min(a, x), max(b, y)
        saved["restored"] |= card["restored"]
    cards = list(distinct.values())
    unattached = []
    for w in reading.get("supporting_context", []):
        direction, a, b = key(w)
        target = checked(w["supports_operation"])
        same = [c for c in cards if c["direction"] == direction]
        exact = [c for c in same if c["anchor"] == target]
        found = exact or [c for c in same if c["envelope"][0] <= target[0] and target[1] <= c["envelope"][1]]
        if len(found) != 1:
            unattached.append((direction, target, (a, b)))
            continue
        card = found[0]
        left, right = card["envelope"]
        if not left <= a < b <= right and (a, b) not in card["linked"]:
            card["linked"].append((a, b))
    return dict(cards=cards, unattached=unattached, window=(lo, hi))


def render(text, receipt, result):
    """Static HTML. Never include the prompt, model trace or unescaped source markup."""
    def quote(span, anchor=None):
        a, b = span
        line = text.count("\n", 0, a)+1
        value = escape(text[a:b])
        if anchor:
            x, y = anchor
            value = escape(text[a:x])+"<mark>"+escape(text[x:y])+"</mark>"+escape(text[y:b])
        return (f'<p>Line {line} · Characters {a+1}–{b}</p><blockquote>{value}</blockquote>'
                f'<small>SHA-256 {digest(text[a:b])}</small>')

    units = context.local_units(text, result["window"])
    displayed = set()

    def nearby(span):
        full = context.expand(span, units)
        if full == span or full in displayed:
            return ""
        displayed.add(full)
        return ('<details><summary>Read the surrounding wording</summary>'
                '<p>Extra wording from the same text block. Check which parts apply. '
                'The reader did not necessarily cite the whole block.</p>'
                + quote(full) + '</details>')

    component = receipt["component_id"]
    question = linked.linked_scope(component)[0]["function"]
    page = ["""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>LAIF · Passages to inspect</title>
<style>
body{font:1.08rem/1.55 system-ui;color:#173046;max-width:48rem;margin:auto;padding:1.2rem;overflow-wrap:anywhere}
section,details{margin:1.2rem 0;border-top:2px solid #35736b;padding:1rem 0}
blockquote{white-space:pre-wrap;margin:0;padding:1rem;background:#f0f6f6;border-left:.22rem solid #286354}
mark{background:#ffe8a7;color:#142436}small{font:0.8rem monospace;color:#425665}
summary{cursor:pointer;font-weight:bold}summary:focus{outline:3px solid #207483}h1,h2{line-height:1.2}
</style><main><p>LAIF · Not yet judged</p><h1>Passages to inspect</h1>""",
            f'<p>{escape(component)} · {escape(question)}</p>',
            '<p>Highlighted words are the reader’s proposed evidence. Check who acts, what changes, '
            'and whether any qualification changes the answer. Linked passages give context. '
            'An exact match to the source does not establish that an interpretation is correct.</p>',
            '<p>Locations start at 1 in the extracted text and include both endpoints.</p>']
    if not result["cards"]:
        page.append('<p>No operative passage selected. This does not establish absence. Read the full selection below.</p>')
    for i, card in enumerate(result["cards"], 1):
        displayed.clear()  # Standalone access even when a different card cites the same block.
        title = "Possible provision" if card["direction"] == "EXPLICIT" else "Possible exclusion"
        page.append(f'<section><h2>{i}. {title}</h2>')
        if card["restored"]:
            page.append('<p><strong>Check the longer passage.</strong> The saved quotation cut through '
                        'the selected operation. The full range is shown here.</p>')
        page.append(quote(card["envelope"], card["anchor"]) + nearby(card["envelope"]))
        for span in sorted(card["linked"]):
            page.append('<h3>Linked context</h3>'+quote(span)+nearby(span))
        page.append('</section>')
    if result["unattached"]:
        page.append('<h2>Check these links</h2><p>More than one reading may fit. Check each pair in its source.</p>')
        for _, target, span in sorted(set(result["unattached"])):
            page.append('<h3>Proposed operation</h3>'+quote(target)+'<h3>Related wording</h3>'+quote(span))
    page.append('<details><summary>Read the entire selection</summary>'+quote(result["window"])+'</details>')
    page.append(f'<small>Extract SHA-256 {digest(text)}</small></main></html>')
    return "\n".join(page)


def verified_parts(path, receipt, archive):
    if receipt.get("individual_readings") is not None:
        from scripts import laif_scan_local_readings as scan
        if archive is None or "sealed_model_calls" in receipt:
            raise ValueError("A combined reading needs its single external archive.")
        text, _ = reader.read_source(path)
        planned, _ = scan.plan_windows(text, reader.MAX_SOURCE_BYTES, long_line_policy=scan.BOUNDARY_CONTEXT)
        parts = receipt["individual_readings"]
        if not planned or not isinstance(parts, list) or len(parts) != len(planned):
            raise ValueError("Incomplete reading windows.")
        replay = windows.WindowReplay(archive)
        windows.validate_identity(replay.identity())
        for piece, step in zip(parts, planned):
            expected = linked.read_with_backend(path, receipt["component_id"], replay,
                                                span=(step["start_offset"], step["end_offset"]))
            if reader.encoded(piece) != reader.encoded(expected):
                raise ValueError("A window differs from its sealed replay.")
        if replay.used != replay.records.keys():
            raise ValueError("Unused model calls.")
        # Only the replayed windows are evidence. Ignore aggregate predictions.
        return parts
    source = receipt["source"]
    method = dict(receipt["method"], component_id=receipt["component_id"])
    if method["reading_protocol"] != linked.PROTOCOL:
        raise ValueError("Use a checked-linked-operations receipt.")
    if archive is not None and "sealed_model_calls" in receipt:
        raise ValueError("Choose one source of model calls.")
    windows.verify(receipt, path, source, method, records_path=archive)
    return [receipt]


def from_files(path, saved, archive=None):
    receipt = json.loads(saved.read_bytes())
    parts = verified_parts(path, receipt, archive)
    text, original = reader.read_source(path)
    pages = []
    for part in parts:
        if part["source"]["source_sha256"] != original:
            raise ValueError("Source changed.")
        pages.append(render(text, part, build(text, part)))
    if len(pages) == 1:
        return pages[0]
    header = pages[0].split("<main>", 1)[0]
    body = [header, "<main><h1>Readings by source window</h1>",
            "<p>Windows may overlap. The same words may appear more than once. Check across boundaries.</p>"]
    for i, page in enumerate(pages, 1):
        body += [f"<h2>Window {i} of {len(pages)}</h2>", page.split("<main>", 1)[1].rsplit("</main>", 1)[0]]
    return "\n".join(body)+"</main></html>"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--records", type=Path, help="Separate sealed JSONL archive for a saved replay")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        reader.write_new(args.output, from_files(args.source, args.receipt, args.records))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, models.BackendError) as exc:
        parser.exit(2, f"Unable to verify this reading. {exc}\n")


if __name__ == "__main__":
    main()
