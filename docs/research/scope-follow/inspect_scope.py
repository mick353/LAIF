"""Inspect the support and exclusions across independent readings of one source passage."""
import argparse
from html import escape
from pathlib import Path
import trial
from trial import mb, local, swift, run
from scripts.laif_provision_review import prepare

METHODS = {"default": "Current", "decision": "Decision first", "roles": "Roles",
           "frames": "Cases", "named": "Cases with choices"}
LABELS = {"EXPLICIT": "Provided", "CONTRARY": "Excluded", "MIXED": "Provided and excluded",
          "UNRESOLVED": "Unresolved", "REVIEW": "Review", "UNAVAILABLE": "Unavailable"}
SIDES = {"support": "Provision", "contrary": "Exclusion"}


def checked(text, component, answers):
    digest = mb.sha(text.encode())
    if set(answers) != set(METHODS):
        raise ValueError("Missing reading")
    for answer in answers.values():
        if (answer["input_sha256"] != digest or answer["component"] != component
                or answer["label"] not in LABELS):
            raise ValueError("Different reading")
        sides = set()
        for w in answer["witnesses"]:
            a, b = w["start"], w["end"]
            if (type(a) is not int or type(b) is not int or not 0 <= a < b <= len(text)
                    or text[a:b] != w["quote"] or w["polarity"] not in SIDES):
                raise ValueError("Invalid source selection")
            sides.add(w["polarity"])
        expected = {"EXPLICIT": {"support"}, "CONTRARY": {"contrary"}, "MIXED": set(SIDES)}
        if sides != expected.get(answer["label"], set()):
            raise ValueError("Direction mismatch")


def compare(text, component, answers):
    """Partition at every citation edge, so a single missing word remains visible."""
    checked(text, component, answers)
    cuts = {0, len(text)}
    for ans in answers.values():
        for w in ans["witnesses"]:
            cuts.update((w["start"], w["end"]))
    cuts = sorted(cuts)
    parts = []
    for a, b in zip(cuts, cuts[1:]):
        selection = {side: [name for name in METHODS if any(
            w["start"] <= a and w["end"] >= b and w["polarity"] == side
            for w in answers[name]["witnesses"])] for side in SIDES}
        if parts and parts[-1]["selection"] == selection:
            parts[-1]["end"] = b
        else:
            parts.append(dict(start=a, end=b, selection=selection))
    return parts


def render(full, start, end, component, answers, limits=()):
    text = full[start:end]
    parts = compare(text, component, answers)
    labels = {r["label"] for r in answers.values()}
    title = ("Incomplete readings" if "UNAVAILABLE" in labels else
             "Readers differ" if len(labels) > 1 else "Same answer across readers")
    html = ["""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<title>LAIF · Check what was cited</title>
<style>
body{background:#f6f7f4;color:#16373b;font:1.03rem/1.55 system-ui;margin:auto;max-width:55rem;padding:1rem;overflow-wrap:anywhere}
section,header{padding:1.15rem;background:white;border:1px solid #c3d3d2;border-radius:.7rem;margin:1rem 0}
h1,h2,h3{line-height:1.2}summary{cursor:pointer;font-weight:650;padding:.5rem 0}
blockquote{white-space:pre-wrap;font:1.06rem/1.65 Georgia,serif;margin:.4rem 0;background:#f4f7f7;padding:.85rem;border-left:4px solid #157166}
p{margin:.55rem 0}.warn{background:#ffebc2;padding:.35rem}.sub{color:#465e66}
small{font-size:.91rem}.tag{color:#07584e}summary:focus-visible{outline:3px solid #157166}
</style><main><header><strong>LAIF · Development only · Not yet judged</strong>""",
            f"<h1>{title}</h1><h2>{escape(component)} · Check what was cited</h2>",
            f"<p>{escape(trial.roles.matrix.BRIEF[component])}</p>",
            "<p>These readings use the same model. They can all be wrong. A missing citation does not mean the document lacks a provision.</p>",
            f"<p class='sub'>Characters {start+1}–{end} of {len(full)}. Contains private source text.</p>"]
    for message in limits:
        html.append("<p class='warn'>"+escape(message)+"</p>")
    if start or end < len(full):
        html.append("<p class='warn'>Only the selected passage was read. Check the rest for who holds power and what limits apply.</p>")
    for key, name in METHODS.items():
        html.append(f'<p>{name} · <b>{LABELS[answers[key]["label"]]}</b></p>')
    from directions import combine
    shared = combine(text, component, answers)
    html.append("<details><summary>Compare provision and exclusion separately</summary>"
                "<p>Experimental result · <b>"+LABELS[shared["label"]]+"</b></p>"
                "<p>At least three of five readings must select each direction. "
                "The highlights below retain characters cited by at least two for that direction. "
                "Shared fragments can omit important conditions. The five readings use the same model.</p>")
    for w in shared["witnesses"]:
        html.append(f'<p><b>{SIDES[w["polarity"]]}</b> · Characters {start+w["start"]+1}–{start+w["end"]}</p>'
                    f'<blockquote>{escape(w["quote"])}</blockquote>')
    html.append("</details></header><section><h2>Whose power is at issue?</h2>"
                "<p>Identify the party whose conduct, decision or record is being examined. What shows they exercise authority? "
                "Check whether the evidence concerns their conduct or just one decision.</p>")
    relation = answers["roles"].get("raw", {}).get("a_relation")
    if relation:
        html.append("<details><summary>Inspect one model’s proposed roles</summary>"
                    "<p>These descriptions may be mistaken. They are not source quotations.</p>")
        for k, question in (("target","Whose conduct, decision or record?"), ("function","What function?"),
                            ("other_party","Who else is involved?"), ("object","What is examined?")):
            html.append(f"<p><b>{question}</b> {escape(relation[k] or 'Unspecified')}</p>")
        units = trial.roles.source(text)["units"]
        for i in sorted(set(relation["basis"])):
            u = units[i-1]
            html.append(f'<small>Characters {start+u["start"]+1}–{start+u["end"]}</small>'
                        f'<blockquote>{escape(u["quote"])}</blockquote>')
        html.append("</details>")
    html.append("</section><section><h2>Follow the wording</h2>"
                "<p>The passage is split wherever a citation starts or stops. A shared passage may qualify both sides. "
                "Check the parties and scope before accepting either.</p>")
    for part in parts:
        a, b = part["start"], part["end"]
        if not text[a:b].strip():
            continue
        tags = part["selection"]
        html.append(f"<hr><small>Characters {start+a+1}–{start+b}</small>")
        if all(tags.values()):
            html.append("<p class='warn'>Cited on both sides</p>")
        if not any(tags.values()):
            html.append("<p class='sub'>No reader cited these words</p>")
        for side, names in tags.items():
            if names:
                html.append(f"<p class='tag'><b>{SIDES[side]}</b> · "+", ".join(METHODS[n] for n in names)+"</p>")
        html.append("<blockquote>"+escape(text[a:b])+"</blockquote>")
    html.append("</section><details><summary>Continuous source with the reading marked</summary><blockquote>"
                +escape(full[:start])+"<mark>"+escape(text)+"</mark>"+escape(full[end:])+"</blockquote></details>")
    html.append("<small>Extracted source SHA-256 · "+mb.sha(full.encode())+"</small></main></html>")
    return "".join(html)


def process(folder, component, text, worker=None, *, uid=None):
    uid = uid or folder.name
    answers = {}
    for name in METHODS:
        location = folder/name
        if name in ("decision", "default"):
            answers[name] = run.execute(location, uid, component, text, name, worker)
        else:
            answers[name] = trial.execute(location, uid, component, text, worker, trial.READERS[name])
    checked(text, component, answers)
    return answers


def main(args):
    before = mb.sha(args.source.read_bytes())
    full, packet = prepare(args.source)
    if mb.sha(args.source.read_bytes()) != before:
        raise ValueError("Source changed during extraction")
    lo, hi = args.range or (1, len(full))
    if not 1 <= lo <= hi <= len(full):
        raise ValueError("Invalid one-based character range")
    start, end = lo-1, hi
    text = full[start:end]
    if not text or text.strip() != text or len(text.encode()) > local.MAX_SOURCE_BYTES:
        raise ValueError("Select a passage up to 4,600 UTF-8 bytes without boundary whitespace. No automatic clipping.")
    binding = mb.canonical(dict(schema="laif.scope-experiment.v1", original=before,
                                extracted=mb.sha(full.encode()), start=start, end=end, component=args.component))
    manifest = args.folder/"source.json"
    worker = None
    try:
        if args.live:
            args.folder.mkdir(exist_ok=False)
            manifest.write_bytes(binding)
            opts = {k: v for k, v in local.OPTIONS.items() if k != "num_predict"}
            worker = swift.SwiftBackend(mb.DEFAULT_BASE_URL, mb.DEFAULT_MODEL, options=opts, weights_sha256=mb.SWIFT_PIN)
        elif manifest.read_bytes() != binding:
            raise ValueError("Different source, range or question")
        answers = process(args.folder, args.component, text, worker, uid="passage")
    finally:
        if worker:
            worker.close()
    if mb.sha(args.source.read_bytes()) != before:
        raise ValueError("Source changed while reading")
    if args.live and process(args.folder, args.component, text, uid="passage") != answers:
        raise ValueError("Local replay failed")
    page = render(full, start, end, args.component, answers, packet.get("extraction_limits", []))
    if args.live:
        with (args.folder/"review.html").open("xb") as file:
            file.write(page.encode())
    else:
        with args.html.open("xb") as file:
            file.write(page.encode())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("component", choices=trial.roles.QUESTIONS)
    p.add_argument("folder", type=Path)
    p.add_argument("--range", nargs=2, type=int, metavar=("FIRST", "LAST"))
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument("--live", action="store_true")
    action.add_argument("--html", type=Path, help="Reconstruct saved calls into a new local HTML page")
    main(p.parse_args())
