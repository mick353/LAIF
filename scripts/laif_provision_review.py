"""Create or reconstruct an offline provision map. No inference or network calls."""
import argparse
from html import escape
import json
from pathlib import Path

from scripts import laif_document_reasoning as review


def prepare(path, receipt=None, archive=None):
    from scripts.laif_process_document import prepare_document
    if archive and not receipt:
        raise ValueError("Supply a receipt with the model archive.")
    if receipt:
        from scripts import laif_reading_context as saved
        text, original = saved.reader.read_source(path)
        record = json.loads(receipt.read_bytes())
        parts = saved.verified_parts(path, record, archive)
        packet = review.analyse(text)
        ctx = review.Context(packet)
        anchors = []
        for part in parts:
            if original != part["source"]["source_sha256"]:
                raise ValueError("Source changed during replay.")
            saved.build(text, part)
            for w in part["reading"]["witnesses"]:
                a, b = w["start_offset"], w["end_offset"]
                anchors.append(dict(start=a, end=b, quote=text[a:b], direction=w["direction"],
                                    context=ctx.inspect(a, b)))
        packet["replay"] = dict(component=record["component_id"], anchors=anchors, source_sha256=original,
                                windows=len(parts))
        return text, packet
    # Use LAIF's local readers explicitly. Failed discovery of optional
    # converters must not masquerade as a warning about a readable source.
    extractor = {".pdf": "pypdf", ".docx": "word-body"}.get(path.suffix.lower(), "builtin")
    source = prepare_document(path, extractor)
    extraction = source.extraction
    # word-body-v1 always declares its body-only scope first. Additional
    # entries describe actual omissions (hidden runs, revisions or objects).
    scope = extraction.warnings[:1] if (
        extractor == "word-body" and extraction.warnings
        and extraction.warnings[0].startswith("Body paragraphs and table cells in stored order.")
    ) else []
    if extraction.errors or extraction.warnings != scope:
        raise ValueError("Check extraction before review. " + " ".join(extraction.errors + extraction.warnings))
    packet = review.analyse(extraction.text)
    if scope:
        packet["extraction_limits"] = scope
    return extraction.text, packet


def render(text, packet):
    out = ['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
           '<title>LAIF · Provision review</title><style>body{max-width:52rem;margin:auto;padding:1rem;',
           'font:1rem/1.55 system-ui;color:#193339}article{border-top:1px solid #adc5c8;padding:1rem 0}',
           'blockquote{white-space:pre-wrap;margin:.6rem 0}aside{background:#edf6f5;padding:1rem}',
           'a{color:#005974}body{overflow-wrap:anywhere}article:target{background:#fff4d6}</style>',
           '<h1>Provision review</h1><aside>Not yet judged. Check the wording, the responsible party, '
           'exceptions and any linked provisions. English grammar cues can be wrong. '
           'Only the original text establishes what the document says.</aside>',
           '<p>Extracted text SHA-256 <code>'+packet["text_sha256"]+'</code></p>']
    for limit in packet.get("extraction_limits", []):
        out.append("<p><b>Word extraction scope</b> · "+escape(limit)+"</p>")
    if packet["graph"]["truncated"]:
        out.append('<p><b>Partial map. Check the entire source separately.</b></p>')
    if "replay" in packet:
        out.append("<h2>Replayed citations</h2><p>Model selections only. Additional context has no direction.</p>")
        for item in packet["replay"]["anchors"]:
            out.append("<b>"+escape(item["direction"])+"</b><blockquote>"+escape(item["quote"])+"</blockquote>")
            for p in item["context"]["parts"]:
                out.append(f'<a href="#p{p["unit"]}">{escape(p["relation"])} · {p["unit"]+1}</a> ')
            out.append("<p>"+escape(", ".join(item["context"]["gaps"]))+"</p>")
    out.append("<h2>Source order</h2>")
    ctx = review.Context(packet)
    for i, unit in enumerate(packet["units"]):
        n = unit["node"]
        out.append(f'<article id="p{i}"><b>Passage {i+1} · Line {unit["line"]}</b>'
                   f'<blockquote>{escape(unit["quote"])}</blockquote>')
        for k, offsets in unit["roles"].items():
            out.append(f'<div>Possible {k} · {escape(text[slice(*offsets)])}</div>')
        for kind, target in ctx.links[n]:
            if ctx.by_node[target]:
                j = ctx.by_node[target][0]
                out.append(f'<a href="#p{j}">{escape(kind)} · {j+1}</a> ')
        out.append("<p>"+escape(", ".join(unit["flags"]+ctx.gaps[n]))+"</p></article>")
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--archive", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", type=Path)
    mode.add_argument("--verify", type=Path)
    mode.add_argument("--html", type=Path)
    args = parser.parse_args(argv)
    text, packet = prepare(args.source, args.receipt, args.archive)
    if args.verify:
        def unique(pairs):
            if len(dict(pairs)) != len(pairs):
                raise ValueError("Duplicate field.")
            return dict(pairs)
        supplied = json.loads(args.verify.read_bytes(), object_pairs_hook=unique)
        if json.dumps(supplied, sort_keys=True) != json.dumps(packet, sort_keys=True):
            raise ValueError("Source or review changed.")
        print("Reconstructed the review from the supplied source.")
    else:
        result = render(text, packet) if args.html else json.dumps(packet, ensure_ascii=False, indent=2)
        with (args.html or args.write).open("x", encoding="utf8", newline="\n") as handle:
            handle.write(result+"\n")


if __name__ == "__main__":
    main()
