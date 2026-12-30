"""Local document conversion for the MarkItDown desktop client."""
import contextlib
import json
from itertools import count
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from zipfile import is_zipfile


class DocumentError(Exception):
    pass


def offline(event, args):
    # This desktop interface does not use any web services.
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise OSError("未启用联网服务")


def save(folder, stem, markdown):
    # Stage in the destination directory. On Windows rename never replaces an
    # existing path, including one concurrently created by another window.
    with NamedTemporaryFile(prefix=".markitdown-", suffix=".tmp", delete=False,
                            dir=folder, mode="w", encoding="utf-8", newline="\n") as f:
        try:
            f.write(markdown)
            f.close()
            for i in count():
                suffix = f" ({i})" if i else ""
                target = folder / (stem + suffix + ".md")
                try:
                    if os.name == "nt":
                        os.rename(f.name, target)
                    else:
                        os.link(f.name, target)
                    return str(target)
                except FileExistsError:
                    continue
        finally:
            f.close()
            Path(f.name).unlink(missing_ok=True)


def convert(engine, source, output):
    path = Path(source)
    ext = path.suffix.lower()
    if ext not in (".pdf .docx .pptx .xls .xlsx .html .htm .csv .txt .json "
                    ".xml .epub .msg .ipynb").split():
        raise DocumentError("暂不支持该格式。旧版 Word 或 PPT 请先另存为 .docx 或 .pptx。")
    if not path.is_file():
        raise DocumentError("找不到原文件，请检查文件位置。")
    if output and not Path(output).is_dir():
        raise DocumentError("保存文件夹不存在，请重新选择。")
    if ext in {".docx", ".pptx", ".xlsx", ".epub"} and not is_zipfile(path):
        raise DocumentError("无法读取文档，请检查文件格式或先解除密码保护。")
    if ext == ".pdf":
        with path.open("rb") as src:
            if b"%PDF-" not in src.read(1024):
                raise DocumentError("这份文件缺少 PDF 标识，请检查格式。")
    markdown = engine.convert_local(str(path)).markdown
    if ext == ".pdf" and markdown.lstrip().startswith("%PDF-"):
        raise DocumentError("PDF 解析失败，请检查文件是否损坏或加密。")
    if not re.sub(r"<!--.*?-->", "", markdown, flags=re.S).strip():
        raise DocumentError("未提取到文字。扫描件或纯图片请先用 OCR 识别文字。")
    return save(Path(output) if output else path.parent, path.stem, markdown)


def main():
    sys.addaudithook(offline)
    sys.stdin.reconfigure(encoding="utf-8-sig")
    sys.stdout.reconfigure(encoding="utf-8")
    with contextlib.redirect_stdout(sys.stderr):
        from markitdown import MarkItDown
        engine = MarkItDown(enable_plugins=False)

    for line in sys.stdin:
        try:
            req = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                result = convert(engine, req["source"], req["output"])
            reply = {"ok": True, "path": result}
        except DocumentError as exc:
            reply = {"ok": False, "error": str(exc)}
        except PermissionError:
            reply = {"ok": False, "error": "没有读写权限，请关闭占用文件的程序或更改保存位置。"}
        except OSError:
            reply = {"ok": False, "error": "读写失败，请检查文件路径、权限和磁盘空间。"}
        except Exception as exc:
            if any(word in str(exc).lower() for word in ("password", "encrypted")):
                error = "这份文档有密码保护，请先解锁并另存后重试。"
            else:
                error = "无法解析文档，请检查文件格式或另存一份后重试。"
            reply = {"ok": False, "error": error}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
