"""Text exports from Chinese and international editions of Office and WPS."""
from email import policy
from email.parser import BytesParser
import os
from pathlib import Path
import re
from urllib.parse import quote


def decode(data, charset=None):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    for encoding in (charset, "utf-8-sig", "gb18030"):
        if encoding:
            try:
                return data.decode(encoding)
            except (LookupError, UnicodeDecodeError):
                pass
    from charset_normalizer import from_bytes
    return str(from_bytes(data).best() or data.decode("cp1252", errors="replace"))


def html(data, charset=None):
    from markitdown.converters import HtmlConverter
    declared = re.search(br"""charset\s*=\s*['"]?([\w-]+)""", data[:4096], re.I)
    if declared and not charset:
        charset = declared[1].decode("ascii")
    return HtmlConverter().convert_string(decode(data, charset)).markdown


def web_archive(path, is_mail=False):
    with path.open("rb") as stream:
        message = BytesParser(policy=policy.default).parse(stream)
    if is_mail:
        # walk() descends into forwarded messages, including their attachments.
        body = message.get_body(preferencelist=("html", "plain"))
        parts = [body] if body is not None else []
    else:
        # An Excel web archive can put each sheet in a separate HTML part.
        parts = [p for p in message.walk() if not p.is_attachment()
                 and p.get_content_type() == "text/html"]
    sections = []
    for part in parts:
        render = html if part.get_content_type() == "text/html" else decode
        text = render(part.get_payload(decode=True), part.get_content_charset()).strip()
        if text:
            sections.append(text)
    return "\n\n".join(sections)


def rich_text(path):
    from striprtf.striprtf import rtf_to_text
    data = path.read_bytes().lstrip()
    if not data.startswith(br"{\rtf"):
        raise ValueError("Invalid RTF")
    codepage = re.search(br"\\ansicpg(\d+)", data[:512])
    text = rtf_to_text(decode(data, "cp" + codepage[1].decode() if codepage else None))
    # RTF encodes supplementary characters as two signed UTF-16 code units.
    return text.encode("utf-16-le", errors="surrogatepass").decode("utf-16-le")


def media(path, folder, image):
    """Preserve a slide exported as an image or movie using a local Markdown link."""
    caption = ""
    if path.suffix.lower() == ".svg":
        from defusedxml.ElementTree import fromstring
        root = fromstring(path.read_bytes())
        if root.tag.rsplit("}", 1)[-1] != "svg":
            raise ValueError("Invalid SVG")
        caption = "\n\n".join("".join(t.itertext()) for t in root.findall(".//{*}text"))
    elif image:
        from PIL import Image
        with Image.open(path) as source:
            source.verify()
    else:
        with path.open("rb") as stream:
            header = stream.read(16)
        if not (header[4:8] in {b"ftyp", b"moov", b"mdat"} or header[8:12] == b"AVI "
                or header.startswith(bytes.fromhex("3026b2758e66cf11a6d900aa0062ce6c"))):
            raise ValueError("Invalid video")
    try:
        target = quote(Path(os.path.relpath(path, folder)).as_posix())
    except ValueError:  # source and output on different drives
        target = path.absolute().as_uri()
    label = re.sub(r"([\\\[\]])", r"\\\1", path.name)
    link = ("!" if image else "") + f"[{label}]({target})"
    return link + ("\n\n" + caption if caption else "")
