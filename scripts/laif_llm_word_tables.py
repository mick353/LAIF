"""Carry native Word table positions alongside exact source text in prompts."""
from bisect import bisect_left, bisect_right
import re
from zipfile import ZipFile

from laif_engine.document_units import _word_xml
from scripts.laif_process_document import sha256_file


ORIGINAL_PROTOCOL = "stored-cells-v1"
PROTOCOL = "stored-cells-v2"
GUIDANCE = ("Word table locations identify stored rows and cells. Use the original row and column headings "
            "when linking cells. Stored order may differ from the displayed grid if cells are merged. "
            "Require explicit wording for an exclusion. Offsets count characters within the associated text.")
GRID_GUIDANCE = ("Read the row and column relationships recorded in word_table_grid. A cell's row label, "
                 "column label and own text can together state a rule. Locate and cite all numbered items "
                 "needed for the interpretation. Missing cells carry no statement. The labels are candidates "
                 "from the first row and column. For merged or irregular tables do not assume visual alignment.")
LOCATION = re.compile(r"(Table \d+), row (\d+), cell (\d+), Paragraph \d+$")
LAYOUT_MARKERS = {"gridSpan", "vMerge", "hMerge", "gridBefore", "gridAfter", "cellDel", "cellMerge", "del"}


def new_protocol(original, manifest):
    if original is None or original.suffix.lower() != ".docx":
        return ORIGINAL_PROTOCOL
    with ZipFile(original) as package:
        body = _word_xml(package, "word/document.xml")
    if sha256_file(original) != manifest["source_sha256"]:
        raise ValueError("The Word original changed while checking table geometry.")
    return (ORIGINAL_PROTOCOL if any(node.tag.rsplit("}", 1)[-1] in LAYOUT_MARKERS for node in body.iter())
            else PROTOCOL)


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


def attach_grid(session, data, entries):
    """Link selected cell text to the physically adjacent row and column labels."""
    if session.plan.get("word_table_locations") != PROTOCOL:
        return
    cells = {}
    for entry in entries:
        for span in entry.get("word_table_locations", []):
            match = LOCATION.fullmatch(span["location"])
            if match is None:
                continue
            table, row, column = match.groups()
            part = {"text": entry["text"][span["start"]:span["end"]]}
            if "source_id" in entry:
                part["source_id"] = entry["source_id"]
            cells.setdefault((table, int(row), int(column)), []).append(part)
    grid = []
    for (table, row, column), value in cells.items():
        if row > 1 and column > 1 and (table, row, 1) in cells and (table, 1, column) in cells:
            grid.append({"table": table, "row": row, "cell": column, "cell_source": value,
                         "first_cell_in_row": cells[table, row, 1], "first_row_same_cell": cells[table, 1, column]})
    if grid:
        data["word_table_grid"] = grid
        data["word_table_grid_guidance"] = GRID_GUIDANCE
