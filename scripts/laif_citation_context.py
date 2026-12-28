"""Find local context around a verified quote without extending the claim itself."""
from laif_engine.evidence_search import passages


def local_units(text, window):
    """Limit the context to text inside this reading, even mid-paragraph."""
    lo, hi = window
    if type(lo) is not int or type(hi) is not int or not 0 <= lo < hi <= len(text):
        raise ValueError("Invalid context window.")
    return [(lo + a, lo + b) for a, b, partial in passages(text[lo:hi]) if not partial]


def expand(span, units):
    """Include only the structural units intersecting the selected text."""
    a, b = span
    start, end = a, b
    for lo, hi in units:
        if lo >= b:
            break
        if hi > a:
            start, end = min(start, lo), max(end, hi)
    return start, end
