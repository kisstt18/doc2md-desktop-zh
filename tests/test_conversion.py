from email.message import EmailMessage
from io import BytesIO
import json
from pathlib import Path
import re
from struct import pack
import subprocess
import tempfile
import unittest
from urllib.parse import unquote
from zipfile import ZipFile

ENGINE = Path(__file__).resolve().parents[1] / "app" / "engine"


def package(parts):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        for name, text in parts.items():
            archive.writestr(name, text)
    return stream.getvalue()


def submit(*requests):
    data = "".join(json.dumps(req) + "\n" for req in requests)
    proc = subprocess.run(
        [ENGINE / "python.exe", "-I", "-B", ENGINE / "convert.py"],
        input=data, capture_output=True, encoding="utf-8", errors="replace", timeout=100,
    )
    if proc.returncode:
        raise AssertionError(proc.stderr)
    results = [json.loads(line) for line in proc.stdout.splitlines()]
    if len(results) != len(requests):
        raise AssertionError((proc.stdout, proc.stderr))
    return results


class Conversion(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def check_documents(self, samples):
        requests = []
        for name, (data, _) in samples.items():
            item = self.root / name
            item.write_bytes(data)
            requests.append({"source": str(item), "output": ""})
        for name, result in zip(samples, submit(*requests)):
            with self.subTest(name=name):
                self.assertTrue(result["ok"], result)
                markdown = Path(result["path"]).read_text(encoding="utf-8")
                self.assertIn(samples[name][1], markdown)
                self.assertNotIn("\0", markdown)

    def test_email_excludes_attached_messages(self):
        mail = EmailMessage()
        mail.set_content("主邮件正文")
        forwarded = EmailMessage()
        forwarded.set_content("<p>转发的内容</p>", subtype="html")
        mail.add_attachment(forwarded, filename="转发.eml")
        path = self.root / "会议.eml"
        path.write_bytes(mail.as_bytes())
        result, = submit({"source": str(path), "output": ""})
        self.assertTrue(result["ok"], result)
        self.assertEqual(Path(result["path"]).read_text(encoding="utf-8").strip(), "主邮件正文")

    def test_plain_text_with_tabs_is_not_a_table(self):
        text = '"原文第一行"\n\n\t保留缩进\n\t\t末行'
        self.check_documents({"笔记.txt": (text.encode(), text)})

    def test_generic_xml_keeps_non_office_fields(self):
        xml = "<document><title>报表</title><p>摘要</p><amount>123.45</amount></document>"
        namespaced = xml.replace("<document>", '<document xmlns="urn:example:reports">')
        self.check_documents({
            "账单.xml": (xml.encode(), xml),
            "命名空间.xml": (namespaced.encode(), namespaced),
        })

    def test_repeated_open_document_cells_preserve_columns(self):
        sheet = """<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
            xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
            xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">
            <office:body><office:spreadsheet><table:table table:name="报表">
            <table:table-row><table:table-cell><text:p>账号</text:p></table:table-cell>
            <table:table-cell><text:p>税额</text:p></table:table-cell>
            <table:table-cell><text:p>工资</text:p></table:table-cell></table:table-row>
            <table:table-row table:number-rows-repeated="2">
            <table:table-cell table:number-columns-repeated="2"/>
            <table:table-cell><text:p>4000</text:p></table:table-cell>
            <table:table-cell table:number-columns-repeated="16381"/></table:table-row>
            <table:table-row><table:table-cell table:number-columns-repeated="3">
            <text:p>合计</text:p></table:table-cell></table:table-row>
            </table:table></office:spreadsheet></office:body></office:document>"""
        item = self.root / "工资表.fods"
        item.write_text(sheet, encoding="utf-8")
        result, = submit({"source": str(item), "output": ""})
        self.assertTrue(result["ok"], result)
        self.assertEqual(Path(result["path"]).read_text(encoding="utf-8").splitlines(), [
            "| 账号 | 税额 | 工资 |", "| --- | --- | --- |",
            "|  |  | 4000 |", "|  |  | 4000 |", "| 合计 | 合计 | 合计 |",
        ])

    def test_excessive_repetition_does_not_shift_or_truncate_cells(self):
        sheet = """<table:table xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0">
            <table:table-row><table:table-cell table:number-columns-repeated="16384"/>
            <table:table-cell>123</table:table-cell></table:table-row></table:table>"""
        path = self.root / "超宽.fods"
        path.write_text(sheet, encoding="utf-8")
        result, = submit({"source": str(path), "output": ""})
        self.assertFalse(result["ok"])
        self.assertFalse(path.with_suffix(".md").exists())

    def test_rtf_html_and_web_archives(self):
        rtf = br"{\rtf1\ansi\ansicpg936 \'d6\'d0\'ce\'c4\par test}"
        html = "<html><body><h1>旧版网页</h1></body></html>".encode("gbk")
        mail = EmailMessage()
        mail.set_content("<h1>已归档</h1>", subtype="html", charset="utf-8")
        mail.add_related(b"not text", maintype="image", subtype="png")
        self.check_documents({
            "富文本.rtf": (rtf, "中文"),
            "旧版富文本.doc": (rtf, "中文"),
            "网页.doc": (html, "# 旧版网页"),
            "网页.xls": (html, "# 旧版网页"),
            "存档.mhtml": (mail.as_bytes(), "# 已归档"),
            "单文件网页.mht": (mail.as_bytes(), "# 已归档"),
        })

    def test_spreadsheet_exports(self):
        dbf = (pack("<4BIHH17xB2x", 3, 126, 1, 1, 1, 65, 5, 0x7a)
               + pack("<11sc4xB15x", b"NAME", b"C", 4) + b"\r " + "部门".encode("gbk") + b"\x1a")
        ods = package({
            "mimetype": "application/vnd.oasis.opendocument.spreadsheet",
            "META-INF/manifest.xml": """<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0">
                <manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/>
                <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>
                </manifest:manifest>""",
            "content.xml": """<office:document-content
                xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
                xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
                xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">
                <office:body><office:spreadsheet><table:table table:name="工作表">
                <table:table-row><table:table-cell office:value-type="string"><text:p>产品</text:p>
                </table:table-cell><table:table-cell office:value-type="string"><text:p>库存</text:p>
                </table:table-cell></table:table-row></table:table>
                </office:spreadsheet></office:body></office:document-content>""",
        })
        self.check_documents({
            "数据.dbf": (dbf, "| 部门 |"),
            "二进制.xlsb": ((Path(__file__).parent / "测试文档" / "二进制工作簿.xlsb").read_bytes(),
                         "| 部门 | 预算 |"),
            "表格.ods": (ods, "| 产品 | 库存 |"),
            "旧表.slk": ('ID;PExcel\nC;X1;Y1;K"产品"\nC;X2;K"库存"\nE'.encode("gbk"), "| 产品 | 库存 |"),
            "数据.dif": ('TABLE\n0,1\n""\nDATA\n0,0\n""\n-1,0\nBOT\n1,0\n"产品"\n'
                        '1,0\n"库存"\n-1,0\nEOD'.encode("gbk"), "| 产品 | 库存 |"),
            "清单.tsv": ("产品\t库存\nA|B\t0".encode("utf-16"), r"| A\|B | 0 |"),
            "定宽.prn": ("产品    库存".encode("gbk"), "产品    库存"),
            "中文.csv": ("产品,库存\n零件,20".encode("gbk"), "| 零件 | 20 |"),
        })

    def test_open_documents_office_xml_and_fixed_pages(self):
        odf = """<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
            xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">
            <office:body><office:text><text:h text:outline-level="2">项目标题</text:h>
            <text:p>段落<text:span>正文</text:span></text:p></office:text></office:body>
            </office:document-content>"""
        uof = """<字:文字处理文档 xmlns:字="http://schemas.uof.org/cn/2009/wordproc">
            <字:段落_416B><字:句_419D><字:文本串_415B>统一办公文字</字:文本串_415B>
            </字:句_419D></字:段落_416B></字:文字处理文档>"""
        wordml = """<w:wordDocument xmlns:w="http://schemas.microsoft.com/office/word/2003/wordml">
            <w:body><w:p><w:r><w:t>一段</w:t></w:r><w:r><w:t>中文</w:t></w:r></w:p></w:body>
            </w:wordDocument>"""
        spreadsheet = """<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet">
            <Worksheet><Table><Row><Cell><Data>单位</Data></Cell><Cell><Data>数量</Data></Cell>
            </Row></Table></Worksheet></Workbook>"""
        self.check_documents({
            "文稿.odt": (package({"content.xml": odf}), "## 项目标题"),
            "演示.odp": (package({"content.xml": odf.replace("office:text", "office:presentation")}), "段落正文"),
            "统一.uot": (uof.encode(), "统一办公文字"),
            "旧文档.uof": (package({"uof.xml": "<uof/>", "content.xml": uof}), "统一办公文字"),
            "文字.xml": (wordml.encode(), "一段中文"),
            "表格.xls": (spreadsheet.encode(), "| 单位 | 数量 |"),
            "版式.ofd": (package({"Doc_0/Pages/Page_0/Content.xml":
                              "<Page><TextObject><TextCode>版式正文</TextCode></TextObject></Page>"}), "版式正文"),
            "分页.xps": (package({"Documents/1/Pages/10.fpage": '<FixedPage><Glyphs UnicodeString="末页"/></FixedPage>',
                                  "Documents/1/Pages/2.fpage": '<FixedPage><Glyphs UnicodeString="首页"/></FixedPage>'}),
                         "首页\n\n末页"),
        })

    def test_slide_exports_reference_the_source_from_output_folder(self):
        from PIL import Image
        picture = self.root / "幻灯片 [1] (#).png"
        Image.new("RGB", (3, 2)).save(picture)
        vector = self.root / "导出.svg"
        vector.write_text('<svg xmlns="http://www.w3.org/2000/svg"><text>标题文字</text></svg>',
                          encoding="utf-8")
        movie = self.root / "放映.mp4"
        movie.write_bytes(b"\x00\x00\x00\x14ftypisom\x00\x00\x02\x00isom")
        output = self.root / "结果"
        output.mkdir()
        results = submit(*({"source": str(p), "output": str(output)}
                           for p in (picture, vector, movie)))
        for result in results:
            self.assertTrue(result["ok"], result)
        picture_md, svg_md, movie_md = (Path(r["path"]).read_text(encoding="utf-8") for r in results)
        self.assertTrue(picture_md.startswith("!["))
        self.assertIn("../" + picture.name, unquote(picture_md))
        self.assertIn("标题文字", svg_md)
        self.assertTrue(movie_md.startswith("["))
        self.assertIn("../放映.mp4", unquote(movie_md))

    def test_binary_word_and_wps(self):
        original = (Path(__file__).parent / "测试文档" / "旧版.doc").read_bytes()
        self.assertTrue(original.startswith(bytes.fromhex("d0cf11e0a1b11ae1")))
        files = [self.root / ("旧版." + ext) for ext in ("DOC", "dot", "wps", "wpt")]
        for item in files:
            item.write_bytes(original)
        results = submit(*({"source": str(p), "output": ""} for p in files))
        for item, answer in zip(files, results):
            with self.subTest(ext=item.suffix):
                self.assertTrue(answer["ok"], answer)
                md = Path(answer["path"]).read_text(encoding="utf-8")
                self.assertIn("旧版中文会议记录", md)
                self.assertIn("整理调研结果。", md)
                self.assertEqual(item.read_bytes(), original)
        self.assertEqual(len(list(self.root.glob("*.md"))), len(files))

    def test_office_templates_macros_and_shows(self):
        samples = {}
        src = Path(__file__).parent / "测试文档"
        for filename, expected, types in [
            ("会议纪要.docx", "会议纪要", {
                "docm": "ms-word.document.macroEnabled.main+xml",
                "dotm": "ms-word.template.macroEnabledTemplate.main+xml",
                "dotx": "openxmlformats-officedocument.wordprocessingml.template.main+xml",
            }),
            ("项目进度.xlsx", "| 设计 | 78 |", {
                "xlsm": "ms-excel.sheet.macroEnabled.main+xml",
                "xltm": "ms-excel.template.macroEnabled.main+xml",
                "xltx": "openxmlformats-officedocument.spreadsheetml.template.main+xml",
            }),
            ("季度总结.pptx", "季度总结", {
                "pptm": "ms-powerpoint.presentation.macroEnabled.main+xml",
                "potx": "openxmlformats-officedocument.presentationml.template.main+xml",
                "potm": "ms-powerpoint.template.macroEnabled.main+xml",
                "ppsx": "openxmlformats-officedocument.presentationml.slideshow.main+xml",
                "ppsm": "ms-powerpoint.slideshow.macroEnabled.main+xml",
            }),
        ]:
            with ZipFile(src / filename) as z:
                parts = {name: z.read(name) for name in z.namelist()}
            original = parts["[Content_Types].xml"]
            for ext, mime in types.items():
                parts["[Content_Types].xml"] = re.sub(
                    br'application/vnd\.openxmlformats-officedocument\.[^"]+\.main\+xml',
                    b"application/vnd." + mime.encode(), original,
                )
                self.assertNotEqual(parts["[Content_Types].xml"], original)
                samples["模板." + ext] = (package(parts), expected)
        self.check_documents(samples)

    def test_chinese_path_and_local_markdown(self):
        item = self.root / "项目 简报 & 计划.html"
        source = '<meta charset="utf-8"><h1>冬季计划</h1><p>第一阶段</p>'
        item.write_text(source, encoding="utf-8")
        (result,) = submit({"source": str(item), "output": ""})
        self.assertTrue(result["ok"], result)
        self.assertEqual(Path(result["path"]), item.with_suffix(".md"))
        self.assertIn("# 冬季计划", Path(result["path"]).read_text(encoding="utf-8"))
        self.assertEqual(source, item.read_text(encoding="utf-8"))

    def test_strict_open_xml_and_unrelated_zip(self):
        samples = {}
        for name, expected in [("会议纪要.docx", "会议纪要"), ("季度总结.pptx", "季度总结"),
                               ("项目进度.xlsx", "| 验收 | 45 |")]:
            with ZipFile(Path(__file__).parent / "测试文档" / name) as z:
                parts = {n: re.sub(
                    br"http://schemas.openxmlformats.org/(officeDocument|wordprocessingml|spreadsheetml|presentationml|drawingml)/2006/",
                    br"http://purl.oclc.org/ooxml/\1/", z.read(n),
                ) for n in z.namelist()}
            samples[name] = (package(parts), expected)
        self.check_documents(samples)
        other = self.root / "压缩包.docx"
        other.write_bytes(package({"unrelated.txt": "not a document"}))
        result, = submit({"source": str(other), "output": ""})
        self.assertFalse(result["ok"])
        self.assertFalse(other.with_suffix(".md").exists())

    def test_batch_mixed_formats_and_existing_output(self):
        output = self.root / "导出 (二)"
        output.mkdir()
        (output / "稿件.md").write_text("原有内容", encoding="utf-8")
        src = Path(__file__).parent / "测试文档"
        formats = {"调研报告.pdf": "Local PDF", "会议纪要.docx": "会议纪要",
                   "季度总结.pptx": "季度总结", "项目进度.xlsx": "验收"}
        requests = []
        for name in formats:
            item = self.root / ("稿件" + Path(name).suffix)
            item.write_bytes((src / name).read_bytes())
            requests.append({"source": str(item), "output": str(output)})
        for i, (answer, expected) in enumerate(zip(submit(*requests), formats.values()), 1):
            with self.subTest(format=expected):
                self.assertTrue(answer["ok"], answer)
                self.assertEqual(Path(answer["path"]), output / f"稿件 ({i}).md")
                self.assertIn(expected, Path(answer["path"]).read_text(encoding="utf-8"))
        self.assertEqual((output / "稿件.md").read_text(encoding="utf-8"), "原有内容")

    def test_no_empty_output_and_continue_after_errors(self):
        src = Path(__file__).parent / "测试文档"
        names = ["空白页.pdf", "损坏.pdf", "损坏.doc", "已删除.docx", "不支持.bin", "会议纪要.docx"]
        answers = submit(*({"source": str(src / name), "output": str(self.root)}
                           for name in names))
        self.assertEqual([item["ok"] for item in answers], [False]*5 + [True], answers)
        self.assertIn("OCR", answers[0]["error"])
        self.assertIn("格式", answers[2]["error"])
        self.assertIn("找不到", answers[3]["error"])
        self.assertIn("不支持", answers[4]["error"])
        self.assertEqual([p.name for p in self.root.iterdir()], ["会议纪要.md"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
