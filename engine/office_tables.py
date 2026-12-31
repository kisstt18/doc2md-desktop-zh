"""Read workbook and text-table exports without evaluating formulas."""
import csv
from io import StringIO
from itertools import chain
import re

from office_text import decode


def cell(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = " ".join(str(value).splitlines()).strip()
    return text.replace("\\", "\\\\").replace("|", "\\|")


def table(rows):
    data = []
    width = 0
    for row in rows:
        values = [cell(v) for v in row]
        if any(values):
            data.append(values)
            width = max(width, len(values))
    if not data:
        return ""
    data.insert(1, ["---"] * width)
    return "\n".join("| " + " | ".join(row + [""] * (width - len(row))) + " |" for row in data)


def workbook(path):
    from python_calamine import load_workbook
    sections = []
    with load_workbook(path) as book:
        for name in book.sheet_names:
            sheet = book.get_sheet_by_name(name, load_merged_cells=False)
            body = table(sheet.iter_rows())
            if body:
                sections.append(f"## {name}\n\n{body}")
    return "\n\n".join(sections)


def sylk(text):
    # A cell can omit an unchanged X or Y. Only the K field is a cached value.
    rows = {}
    x = y = 1
    for line in text.splitlines():
        if not line.startswith(("C;", "F;")):
            continue
        for field in re.split(r"(?<!;);(?!;)", line)[1:]:
            if field.startswith("X"):
                x = int(field[1:])
            elif field.startswith("Y"):
                y = int(field[1:])
            elif field.startswith("K") and line.startswith("C;"):
                if not (1 <= x <= 16384 and 1 <= y <= 1048576):
                    raise ValueError("Invalid SYLK coordinates")
                value = field[1:].removeprefix('"').removesuffix('"').replace(";;", ";")
                rows.setdefault(y, {})[x] = value
    for _, row in sorted(rows.items()):
        yield [row.get(i, "") for i in range(1, max(row) + 1)]


def dif(text):
    lines = iter(text.splitlines())
    if not any(line.strip() == "DATA" for line in lines):
        raise ValueError("Missing DIF data")
    next(lines, None)
    next(lines, None)
    row = []
    for line in lines:
        kind, value = line.split(",", 1)
        label = next(lines, "")
        if kind == "-1":
            if row:
                yield row
            row = []
            if label == "EOD":
                return
        elif kind == "1":
            row.append(label.removeprefix('"').removesuffix('"').replace('""', '"'))
        else:
            row.append(value if label == "V" else label)
    if row:
        yield row


def export(path, ext):
    if ext in {".xlsb", ".ods", ".ots"}:
        return workbook(path)
    if ext == ".dbf":
        from dbfread import DBF
        records = DBF(str(path), ignorecase=False)
        return table(chain([records.field_names], (row.values() for row in records)))
    text = decode(path.read_bytes())
    if ext in {".slk", ".sylk"}:
        return table(sylk(text))
    if ext == ".dif":
        return table(dif(text))
    if ext == ".prn":
        return "\n".join("    " + line for line in text.splitlines())
    if ext == ".txt" and "\t" not in text:
        return text
    delimiter = "," if ext == ".csv" else "\t"
    if re.match(r"(?i)^sep=.\r?\n", text):
        delimiter, text = text[4], text.split("\n", 1)[1]
    return table(csv.reader(StringIO(text, newline=""), delimiter=delimiter))
