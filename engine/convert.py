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

import office_text
import office_tables
import office_xml


def load_formats():
    groups = json.loads(Path(__file__).with_name("formats.json").read_text(encoding="utf-8"))
    return {"." + ext: reader for group in groups.values()
            for reader, extensions in group.items() for ext in extensions}


FORMATS = load_formats()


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


def office_markdown(path, ext):
    if ext in {".docx", ".xlsx", ".pptx"}:
        from markitdown import StreamInfo
        from markitdown._archive import open_archive
        from markitdown.converters import DocxConverter, XlsxConverter, PptxConverter
        converters = {".docx": DocxConverter, ".xlsx": XlsxConverter, ".pptx": PptxConverter}
        # Use only the matching converter. Generic ZIP fallback can mistakenly
        # return the contents of an arbitrary archive renamed to .docx.
        with path.open("rb") as stream:
            with open_archive(stream) as archive:
                strict = b"purl.oclc.org/ooxml/" in archive.read_bytes("_rels/.rels")
            if not strict:
                stream.seek(0)
                return converters[ext]().convert(stream, StreamInfo(extension=ext)).markdown

    # Older applications also write RTF and HTML under .doc or .xls names.
    with path.open("rb") as stream:
        header = stream.read(4096).lstrip()
    if header.startswith(br"{\rtf") or ext == ".rtf":
        return office_text.rich_text(path)
    if header.startswith((b"<", b"\xef\xbb\xbf", b"\xff\xfe", b"\xfe\xff")):
        if re.search(br"<(?:!doctype\s+html|html|body|head)\b", header, re.I) or header.lower().startswith(b"<table"):
            return office_text.html(path.read_bytes())
        content = office_xml.flat(path)
        if content is not None:
            return content

    # Detect the actual Word/Excel/PowerPoint streams, including WPS containers.
    # Never open the file in an Office process or run macros.
    from undoc import ErrorKind, UndocError, parse_file
    try:
        with parse_file(path) as doc:
            if not doc.plain_text().strip():
                return ""
            return doc.to_markdown(include_images=False)
    except UndocError as exc:
        if exc.kind == ErrorKind.ENCRYPTED:
            raise DocumentError("这份文档有密码保护，请先解锁并另存后重试。") from exc
        raise DocumentError("无法读取办公文档，请检查文件格式、文件是否损坏或有密码保护。") from exc


def extract(engine, path, ext, folder):
    reader = FORMATS[ext]
    if ext in {".docx", ".pptx", ".xlsx", ".epub"} and not is_zipfile(path):
        raise DocumentError("无法读取文档，请检查文件格式或先解除密码保护。")
    if ext == ".pdf":
        with path.open("rb") as src:
            if b"%PDF-" not in src.read(1024):
                raise DocumentError("这份文件缺少 PDF 标识，请检查格式。")
    if reader == "office":
        return office_markdown(path, ext)
    if reader == "table":
        return office_tables.export(path, ext)
    if reader == "xml":
        if ext != ".xml":
            return office_xml.read(path, ext)
        content = office_xml.flat(path)
        return content if content is not None else engine.convert_local(str(path)).markdown
    if reader == "mime":
        return office_text.web_archive(path, is_mail=ext == ".eml")
    if reader == "outlook":
        from markitdown import StreamInfo
        from markitdown.converters import OutlookMsgConverter
        with path.open("rb") as stream:
            return OutlookMsgConverter().convert(stream, StreamInfo(extension=".msg")).markdown
    if reader in {"image", "video"}:
        return office_text.media(path, folder, reader == "image")
    if reader == "markitdown":
        return engine.convert_local(str(path)).markdown
    raise DocumentError("格式配置错误，请重新构建程序。")


def convert(engine, source, output):
    path = Path(source)
    ext = path.suffix.lower()
    if ext not in FORMATS:
        raise DocumentError("暂不支持该格式，请查看帮助中的格式列表。")
    if not path.is_file():
        raise DocumentError("找不到原文件，请检查文件位置。")
    folder = Path(output) if output else path.parent
    if not folder.is_dir():
        raise DocumentError("保存文件夹不存在，请重新选择。")
    markdown = extract(engine, path, ext, folder)
    if ext == ".pdf" and markdown.lstrip().startswith("%PDF-"):
        raise DocumentError("PDF 解析失败，请检查文件是否损坏或加密。")
    if not re.sub(r"<!--.*?-->", "", markdown, flags=re.S).strip():
        raise DocumentError("未提取到文字。扫描件或纯图片请先用 OCR 识别文字。")
    return save(folder, path.stem, markdown)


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
