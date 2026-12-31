"""Make small, synthetic local inputs for the Windows integration checks."""
from pathlib import Path
from struct import pack, pack_into
from zipfile import ZipFile
from docx import Document
from pptx import Presentation
from openpyxl import Workbook
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

root = Path(__file__).parent / "测试文档"
root.mkdir(exist_ok=True)

doc = Document()
doc.add_heading("会议纪要", level=1)
doc.add_paragraph("整理本周调研结果并复核数据。")
doc.add_paragraph("下周安排访谈", style="List Bullet")
doc.save(root / "会议纪要.docx")

pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
canvas = Canvas(str(root / "调研报告.pdf"))
canvas.setFont("STSong-Light", 18)
canvas.drawString(68, 745, "调研报告")
canvas.setFont("Helvetica", 12)
canvas.drawString(68, 700, "Local PDF conversion test 2026")
canvas.save()

calc = Workbook()
sheet = calc.active
sheet.title = "进度"
sheet.append(["项目", "完成度"])
sheet.append(["设计", 78])
sheet.append(["验收", 45])
calc.save(root / "项目进度.xlsx")

pres = Presentation()
slide = pres.slides.add_slide(pres.slide_layouts[0])
slide.shapes.title.text = "季度总结"
slide.placeholders[1].text = "第一季度的项目进度"
pres.save(root / "季度总结.pptx")

empty = Canvas(str(root / "空白页.pdf"))
empty.rect(45, 670, 110, 45, fill=1)
empty.save()
(root / "网页 & 清单.html").write_text(
    '<meta charset="utf-8"><h1>车票</h1><ul><li>北京</li><li>成都</li></ul>',
    encoding="utf-8",
)
(root / "损坏.doc").write_bytes(b"legacy")
(root / "不支持.bin").write_bytes(b"unknown")
(root / "损坏.pdf").write_bytes(b"%PDF-1.7\n%%bad file")


def word97(text):
    """Small OLE Word document with a single Unicode piece, no Office required."""
    data = (text + "\r").encode("utf-16le")
    size = len(data) // 2
    word = bytearray(4096)
    pack_into("<HH", word, 0, 0xA5EC, 0xC1)  # Word 97 FIB
    pack_into("<HH", word, 10, 0x204, 0xBF)  # complex document, 1Table
    pack_into("<IIH", word, 24, 2048, 2048 + len(data), 14)
    pack_into("<HI", word, 62, 22, len(word))
    pack_into("<I", word, 76, size)
    pack_into("<H", word, 152, 93)
    clx = pack("<BIIIHIH", 2, 16, 0, size, 0, 2048, 0)
    pack_into("<II", word, 154 + 33 * 8, 0, len(clx))
    word[2048:2048 + len(data)] = data

    # CFB v3 with one FAT, a directory and two eight-sector streams.
    free, end = 0xFFFFFFFF, 0xFFFFFFFE
    header = bytearray(512)
    header[:8] = bytes.fromhex("d0cf11e0a1b11ae1")
    pack_into("<5H", header, 24, 62, 3, 0xFFFE, 9, 6)
    pack_into("<8I", header, 44, 1, 1, 0, 4096, end, 0, end, 0)
    pack_into("<109I", header, 76, 0, *([free] * 108))
    fat = pack("<128I", 0xFFFFFFFD, end, *range(3, 10), end,
               *range(11, 18), end, *([free] * 110))
    directory = bytearray(512)
    for index, name in enumerate(["Root Entry", "WordDocument", "1Table"]):
        offset = 128 * index
        encoded = (name + "\0").encode("utf-16le")
        directory[offset:offset + len(encoded)] = encoded
        pack_into("<HBBIII", directory, offset + 64, len(encoded), 2 if index else 5,
                  1, 2 if index == 1 else free, free, free if index else 1)
        pack_into("<II", directory, offset + 116, [end, 2, 10][index], 4096 if index else 0)
    return header + fat + directory + word + clx.ljust(4096, b"\0")


(root / "旧版.doc").write_bytes(word97("旧版中文会议记录\r整理调研结果。"))


def xlsb(path):
    """A one-row BIFF12 worksheet with two inline strings."""
    def record(code, data=b""):
        tag = [code] if code < 128 else [128 | (code & 127), code >> 7]
        return bytes(tag + [len(data)]) + data

    def wide(value):
        return pack("<I", len(value)) + value.encode("utf-16le")

    sheet_info = pack("<II", 0, 1) + wide("rId1") + wide("一号表")
    book = record(0x83) + record(0x8F) + record(0x9C, sheet_info) + record(0x90) + record(0x84)
    sheet = record(0x81) + record(0x94, pack("<4I", 0, 0, 0, 1)) + record(0x91) + record(0, bytes(17))
    for i, value in enumerate(["部门", "预算"]):
        sheet += record(6, pack("<II", i, 0) + wide(value))
    with ZipFile(path, "w") as archive:
        archive.writestr("xl/workbook.bin", book)
        archive.writestr("xl/worksheets/sheet1.bin", sheet + record(0x92) + record(0x82))
        archive.writestr("xl/_rels/workbook.bin.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"'
            ' Target="worksheets/sheet1.bin"/></Relationships>')


xlsb(root / "二进制工作簿.xlsb")
