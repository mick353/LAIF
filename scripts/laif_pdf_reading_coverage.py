"""Distinguish blank PDF pages from unextracted page content."""
from scripts.laif_process_document import sha256_file


PLAN_KEY = "unread_pdf_pages_v1"


def unread_pages(original, manifest):
    """Return original page labels with possible content absent from the extracted text."""
    if original.suffix.lower() != ".pdf":
        return []
    units = manifest["units"]
    missing = [(index, unit["location"]) for index, unit in enumerate(units) if unit["start"] is None]
    if not missing:
        return []

    try:
        from pypdf import PdfReader
    except ImportError:
        from PyPDF2 import PdfReader

    unread = []
    try:
        with original.open("rb") as stream:
            pages = PdfReader(stream).pages
            if len(pages) != len(units):
                raise ValueError("Extracted and original PDF page counts differ.")
            for index, location in missing:
                page = pages[index]
                if "/Annots" in page and page["/Annots"]:
                    unread.append(location)
                    continue
                contents = page.get_contents() if "/Contents" in page else None
                if contents is not None and (not hasattr(contents, "get_data") or contents.get_data().strip()):
                    unread.append(location)
    except Exception as exc:
        raise ValueError(f"Could not check PDF pages without extractable text: {exc}") from exc
    if sha256_file(original) != manifest["source_sha256"]:
        raise ValueError("The PDF changed while checking extraction coverage. Retry with a stable file.")
    return unread
