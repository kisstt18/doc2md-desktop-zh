"""Text and tables from XML-based document and fixed-page formats."""
import re
from zipfile import is_zipfile

from defusedxml.ElementTree import fromstring
from office_tables import table


def local(tag):
    # UOF 2.0 appends a schema identifier to element names, e.g. 段落_416B.
    return re.sub(r"_[0-9A-Fa-f]{4}$", "", tag.rsplit("}", 1)[-1])


def attribute(node, name, default=""):
    return next((v for k, v in node.attrib.items() if local(k) == name), default)


def text(node):
    return "".join(t for t in node.itertext() if t.strip() or "\n" not in t).strip()


ODF_TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"


def rows(node):
    width = height = characters = 0
    for row in node.iter():
        if local(row.tag) not in {"Row", "tr", "table-row", "行"}:
            continue
        values = []
        column = row_chars = 0
        for cell in row:
            if local(cell.tag) not in {"Cell", "tc", "table-cell", "covered-table-cell", "单元格"}:
                continue
            start = int(attribute(cell, "Index", column + 1)) - 1
            count = int(cell.get(ODF_TABLE + "number-columns-repeated", "1"))
            if start < column or count < 1:
                raise ValueError("Invalid column number")
            column = start + count
            value = text(cell) or attribute(cell, "value")
            # Defer gaps until a nonempty cell follows. A blank tail can
            # represent every unused column in the spreadsheet.
            if not value:
                continue
            if column > 16384:
                raise ValueError("Too many spreadsheet columns")
            values.extend([""] * (start - len(values)))
            values.extend([value] * count)
            row_chars += len(value) * count
        if not values:
            continue
        copies = int(row.get(ODF_TABLE + "number-rows-repeated", "1"))
        width = max(width, len(values))
        height += copies
        characters += row_chars * copies
        # Account for padding to the widest row before expanding repetitions.
        if copies < 1 or height > 1048576 or width * height > 4000000 or characters > 32000000:
            raise ValueError("Excessive XML table expansion")
        for _ in range(copies):
            yield values


def blocks(node):
    name = local(node.tag)
    if name in {"p", "h", "段落", "文本串", "数据", "TextCode"}:
        value = text(node)
        if value and name == "h":
            level = min(6, max(1, int(attribute(node, "outline-level", 1))))
            value = "#" * level + " " + value
        if value:
            yield value
    elif name in {"Table", "tbl", "table", "文字表", "工作表"}:
        body = table(rows(node))
        if body:
            yield body
    elif name not in {"binaryData", "binData", "styles", "automatic-styles", "metadata"}:
        for child in node:
            yield from blocks(child)


def document(root):
    # Flat OPC also contains properties, styles and fonts. Read only document parts.
    if local(root.tag) == "package":
        parts = [part for part in root if re.fullmatch(
            r"/(?:word/document|ppt/slides/slide\d+)\.xml", attribute(part, "name"))]
        return "\n\n".join(s for part in parts for s in blocks(part))
    return "\n\n".join(blocks(root))


# Common root names such as "document" also occur in business data. Treat
# only recognized office vocabularies as documents, preserving other XML.
OFFICE_ROOTS = {
    "{http://schemas.microsoft.com/office/word/2003/wordml}wordDocument",
    "{urn:schemas-microsoft-com:office:spreadsheet}Workbook",
    "{http://schemas.microsoft.com/office/2006/xmlPackage}package",
    "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}document",
    "{http://purl.oclc.org/ooxml/wordprocessingml/main}document",
    "{http://schemas.openxmlformats.org/presentationml/2006/main}presentation",
    "{http://purl.oclc.org/ooxml/presentationml/main}presentation",
    "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}document",
    "{http://schemas.uof.org/cn/2009/uof}UOF",
    "{http://schemas.uof.org/cn/2003/uof}UOF",
}


def flat(path):
    root = fromstring(path.read_bytes())
    return document(root) if root.tag in OFFICE_ROOTS else None


def theme(root):
    lines = ["# " + root.get("name", "主题")]
    for element in root.iter():
        if local(element.tag) in {"clrScheme", "fontScheme", "fmtScheme"} and element.get("name"):
            lines.append("## " + element.get("name"))
        if element.get("typeface"):
            lines.append("- " + element.get("typeface"))
        if local(element.tag) == "srgbClr" and element.get("val"):
            lines.append("- #" + element.get("val"))
    return "\n".join(lines) if len(lines) > 1 else ""


def page(root):
    if local(root.tag) == "FixedPage":
        return "\n".join(el.get("UnicodeString", "").removeprefix("{}") for el in root.iter()
                         if local(el.tag) == "Glyphs")
    return "\n".join("".join(text(c) for c in obj if local(c.tag) == "TextCode")
                     for obj in root.iter() if local(obj.tag) == "TextObject")


def read(path, ext):
    if not is_zipfile(path):
        return document(fromstring(path.read_bytes()))
    # Reuse the pinned engine's limits on ZIP entries and expanded XML size.
    from markitdown._archive import open_archive
    sections = []
    with path.open("rb") as stream, open_archive(stream) as archive:
        names = archive.namelist()
        if ext in {".xps", ".oxps", ".ofd"}:
            parts = [p for p in names if p.lower().endswith((".fpage", "/content.xml"))]
            render = page
        elif ext == ".thmx":
            parts = [p for p in names if re.search(r"/theme\d*\.xml$", p, re.I)]
            render = theme
        else:
            parts = [p for p in names if p.lower() in {"content.xml", "uof.xml", "document.xml", "graphics.xml"}]
            render = document
        # Office page 10 must follow page 9 even if ZIP entries were reordered.
        for part in sorted(parts, key=lambda p: re.sub(r"\d+", lambda m: m[0].zfill(12), p)):
            content = render(fromstring(archive.read_bytes(part))).strip()
            if content:
                sections.append(content)
    return "\n\n".join(sections)
