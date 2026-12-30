"""Make small, synthetic local inputs for the Windows integration checks."""
from pathlib import Path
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
(root / "旧版.doc").write_bytes(b"legacy")
(root / "损坏.pdf").write_bytes(b"%PDF-1.7\n%%bad file")
