import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ENGINE = Path(__file__).resolve().parents[1] / "app" / "engine"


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

    def test_chinese_path_and_local_markdown(self):
        item = self.root / "项目 简报 & 计划.html"
        source = '<meta charset="utf-8"><h1>冬季计划</h1><p>第一阶段</p>'
        item.write_text(source, encoding="utf-8")
        (result,) = submit({"source": str(item), "output": ""})
        self.assertTrue(result["ok"], result)
        self.assertEqual(Path(result["path"]), item.with_suffix(".md"))
        self.assertIn("# 冬季计划", Path(result["path"]).read_text(encoding="utf-8"))
        self.assertEqual(source, item.read_text(encoding="utf-8"))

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
        names = ["空白页.pdf", "损坏.pdf", "旧版.doc", "已删除.docx", "会议纪要.docx"]
        answers = submit(*({"source": str(src / name), "output": str(self.root)}
                           for name in names))
        self.assertEqual([item["ok"] for item in answers], [False]*4 + [True], answers)
        self.assertIn("OCR", answers[0]["error"])
        self.assertIn("不支持", answers[2]["error"])
        self.assertIn("找不到", answers[3]["error"])
        self.assertEqual([p.name for p in self.root.iterdir()], ["会议纪要.md"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
