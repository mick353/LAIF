"""Carry native Word table positions alongside exact source text in prompts."""
from bisect import bisect_left, bisect_right


PROTOCOL = "stored-cells-v1"
GUIDANCE = ("Word table locations identify stored rows and cells. Use the original row and column headings "
            "when linking cells. Stored order may differ from the displayed grid if cells are merged. "
            "Require explicit wording for an exclusion. Offsets count characters within the associated text.")


class WordTableLocations:
    def __init__(self, manifest):
        self.cells = [unit for unit in manifest.get("units", [])
                      if unit["start"] is not None and unit["location"].startswith("Table ")]
        self.starts = [unit["start"] for unit in self.cells]
        self.ends = [unit["end"] for unit in self.cells]

    def __bool__(self):
        return bool(self.cells)

    def within(self, start, end):
        first = bisect_right(self.ends, start)
        stop = bisect_left(self.starts, end)
        return [{"location": unit["location"], "start": max(start, unit["start"]) - start,
                 "end": min(end, unit["end"]) - start}
                for unit in self.cells[first:stop]]


def attach(session, record, start, end):
    tables = getattr(session, "word_table_locations", None)
    if tables and (locations := tables.within(start, end)):
        record["word_table_locations"] = locations
    return record
