"""Attach exact wording for unambiguous local references in checked evidence."""

import re

from scripts import laif_governing_context as context
from scripts import laif_local_read as reader
from scripts import laif_reading_structure as structure


LOCAL_SCOPE = re.compile(r"\s+of\s+this\s+(section|article|rule|regulation)\b", re.IGNORECASE)


def reference_scope(nodes, positions, owner, kind):
    """Use the enclosing printed heading, or an excerpt with no section headings."""
    while owner["parent"] is not None:
        owner = nodes[positions[owner["parent"]]]
        heading = structure.heading(owner["text"]) if owner["kind"] == "heading" else None
        if heading and heading[1] and heading[1].startswith(f"{kind} "):
            return context.section_content(nodes, positions[owner["start"]])
    return [] if any(node["kind"] == "heading" for node in nodes) else nodes


def governing_references(passage, source, reading):
    """Resolve printed local paths within the supplied source. Never infer a direction."""
    witnesses = reading["witnesses"]
    if not witnesses:
        return []
    origin = source["start_offset"]
    nodes = structure.structure(passage, [])
    positions = {node["start"]: number for number, node in enumerate(nodes)}
    existing = {(w["direction"], *w["supports_operation"], w["start_offset"], w["end_offset"])
                for w in reading.get("supporting_context", [])}
    attached = []
    for witness in witnesses:
        start, end = witness.get("operative_offsets", (witness["start_offset"], witness["end_offset"]))
        for node in nodes:
            for ref in node.get("clause_references", []):
                if not start <= origin + ref["start"] < origin + ref["end"] <= end:
                    continue
                local = LOCAL_SCOPE.match(passage, ref["end"], node["end"])
                if not local:
                    continue
                scope = reference_scope(nodes, positions, node, local[1].casefold())
                target = tuple(part.casefold() for part in context.SUBPART.findall(passage[ref["start"]:ref["end"]]))
                resolved, count = context.resolve_subpart(scope, target, passage)
                if count != 1 or not resolved:
                    continue
                lo, hi = resolved[0]["start"], resolved[-1]["end"]
                if (any(passage[a["end"]:b["start"]].strip() for a, b in zip(resolved, resolved[1:]))
                        or lo < ref["end"] and ref["start"] < hi):
                    continue
                a, b = origin + lo, origin + hi
                direction = witness["direction"]
                if (any(other["direction"] != direction and a < other["end_offset"] and other["start_offset"] < b
                        for other in witnesses) or any(w["direction"] == direction and w["start_offset"] <= a
                                                       and b <= w["end_offset"] for w in witnesses)):
                    continue
                key = direction, start, end, a, b
                if key in existing:
                    continue
                existing.add(key)
                quote = passage[lo:hi]
                attached.append({"direction": direction, "start_offset": a, "end_offset": b,
                                 "exact_quote": quote, "quote_sha256": reader.sha(quote.encode()),
                                 "extracted_line": source["start_line"] + passage[:lo].count("\n"),
                                 "supports_operation": [start, end],
                                 "source_reference_offsets": [origin + ref["start"], origin + ref["end"]]})
    return attached
