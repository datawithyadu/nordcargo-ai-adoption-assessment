"""Read the attachments of an enquiry: packing lists (.xlsx) as numbered rows, drawings (.png, .jpg) as pictures."""
import re
from functools import lru_cache
from pathlib import Path

from openpyxl import load_workbook

FOLDER = Path(__file__).resolve().parent / "test-data/attachments"
PICTURES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
# a list may use mm, cm, feet, inches, kg, pounds or short tons where the record has metres and tonnes
UNITS = {"size": (1, 1000, 100, 1 / 0.3048, 1 / 0.0254), "weight": (1, 1000, 1 / 0.00045359237, 1 / 0.90718474)}


class AttachmentError(Exception):
    """An attachment cannot be read, so the enquiry cannot be processed completely."""


def named_in(text):
    """The file names in the "Attachment:" lines at the top of an email."""
    head = text.strip().split("\n\n")[0]
    return [Path(n.strip()).name for line in re.findall(r"^Attachments?:(.*)$", head, re.MULTILINE | re.IGNORECASE)
            for n in re.split(r"[,;]", line) if n.strip()]


@lru_cache(maxsize=None)
def load(name, folder=FOLDER):
    path = Path(folder) / name
    if not path.is_file():
        raise AttachmentError(f"attachment not found: {name}")
    kind = path.suffix.lower()
    if kind in PICTURES:
        return {"name": name, "drawing": True, "type": PICTURES[kind], "data": path.read_bytes(), "hidden": ""}
    if kind != ".xlsx":
        raise AttachmentError(f"this type of attachment is not supported: {name}")
    try:
        sheets, hidden = _read_workbook(path)
    except Exception as error:  # openpyxl has no common error for damaged files
        raise AttachmentError(f"attachment cannot be read: {name} ({error})") from error
    return {"name": name, "drawing": False, "sheets": sheets, "hidden": hidden}


def _read_workbook(path):
    """Return ({sheet: {row number: [cell texts]}}, hidden text). Hidden cells are kept apart, like hidden email text."""
    sheets, hidden = {}, []
    book = load_workbook(path, data_only=True)
    for sheet in book.worksheets:
        rows = {}
        for cells in sheet.iter_rows():
            texts = []
            for cell in cells:
                text = "" if cell.value is None else " ".join(str(cell.value).split())
                if text and _is_hidden(sheet, cell):
                    hidden.append(text)
                    text = ""
                if getattr(cell, "comment", None):
                    text += f" (comment: {' '.join(cell.comment.text.split())})"
                texts.append(text)
            if any(texts):
                rows[cells[0].row] = texts
        if rows:
            sheets[sheet.title] = rows
    book.close()
    return sheets, " ".join(hidden)


def _is_hidden(sheet, cell):
    if sheet.sheet_state != "visible" or sheet.row_dimensions[cell.row].hidden:
        return True
    if any(d.hidden and d.min <= cell.column <= d.max for d in sheet.column_dimensions.values() if d.min and d.max):
        return True
    white = cell.font and cell.font.color and str(cell.font.color.rgb).upper().endswith("FFFFFF")
    return bool(white and cell.fill.fill_type is None)


def as_text(attachment, email):
    """A packing list the way the AI gets it."""
    parts = [f'<attachment name="{attachment["name"]}" email="{email}">']
    for title, rows in attachment["sheets"].items():
        parts.append(f"sheet '{title}'")
        parts += [f"row {number}: " + " | ".join(cells) for number, cells in rows.items()]
    return "\n".join([*parts, "</attachment>"])


def find_rows(attachment, quote):
    """Return (exact source, rows) for a quote like "sheet 'Packing list', rows 5-13". Raises ValueError.

    A quote with text from a cell instead of a row number also works, if only one row has that text.
    """
    sheets = attachment["sheets"]
    match = re.search(r"\brows?\s*(\d+)(?:\s*(?:[-–]|to)\s*(\d+))?", quote, re.IGNORECASE)
    if not match:
        text = " ".join(quote.split()).casefold()
        found = [(t, n) for t, rows in sheets.items() for n, cells in rows.items()
                 if text and any(text in cell.casefold() for cell in cells)]
        if len(found) != 1:
            raise ValueError(f"no row named for {attachment['name']}: {quote!r}")
        title, number = found[0]
        return f"{attachment['name']}, sheet '{title}', row {number}", [sheets[title][number]]
    title = next((t for t in sheets if t.casefold() in quote.casefold()), None)
    if title is None:
        if len(sheets) != 1:
            raise ValueError(f"no sheet named for {attachment['name']}: {quote!r}")
        title = next(iter(sheets))
    first, last = int(match[1]), int(match[2] or match[1])
    if first > last or last - first > 10000 or not all(n in sheets[title] for n in range(first, last + 1)):
        raise ValueError(f"these rows are not in {attachment['name']}: {quote!r}")
    where = f"row {first}" if first == last else f"rows {first}-{last}"
    return f"{attachment['name']}, sheet '{title}', {where}", [sheets[title][n] for n in range(first, last + 1)]


def _numbers(text):
    return [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))]


def supported(field, value, rows):
    """Do these rows really show the value? Only numbers can be checked."""
    if any(re.match(r"(grand |sub-?)?totals?\b", cell, re.IGNORECASE) for row in rows for cell in row):
        return False  # a totals row is not a cargo
    if field == "pieces":
        columns = [sum(sum(_numbers(c)[:1]) for c in column) for column in zip(*rows)]
        return value == len(rows) or value in columns
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return True
    units = UNITS["weight" if field == "weight_per_piece_t" else "size"]
    return all(any(abs(n - value * unit) <= 0.01 * value * unit for cell in row for n in _numbers(cell) for unit in units)
               for row in rows)
