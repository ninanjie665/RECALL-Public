import re
import shutil
import subprocess
import tempfile
import threading
import zipfile
from pathlib import Path

from ..schemas import Package

ACCEPT = {
    ".pdf",
    ".doc",
    ".docx",
    ".ppt",
    ".pptx",
    ".txt",
    ".md",
    ".markdown",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".json",
}


def package(path, raw_data=False):
    if path.suffix not in {".json", ".md", ".markdown"}:
        return
    raw = path.read_text("utf-8-sig")
    if path.suffix != ".json":
        m = re.search(r"(?ms)^" + chr(96) * 3 + r"recall\s*\n(.*?)^" + chr(96) * 3, raw)
        if not m:
            return
        raw = m[1]
    if raw_data:
        import json

        return json.loads(raw)
    return Package.model_validate_json(raw)


def ocr(path):
    if not shutil.which("tesseract"):
        raise ValueError("需要 OCR，请安装 Tesseract 及中英文语言包后重试")
    return subprocess.run(
        ["tesseract", str(path), "stdout", "-l", "chi_sim+eng"],
        capture_output=True,
        check=True,
        timeout=90,
    ).stdout.decode("utf8")


# PDFium must be called serially by the OCR worker and the source viewer.
_pdf_lock = threading.Lock()


def render_pdf(path, index):
    import pypdfium2 as pdf

    with _pdf_lock:
        doc = pdf.PdfDocument(path)
        try:
            page = doc[index]
            w, h = page.get_width(), page.get_height()
            if not (0 < w <= 12000 and 0 < h <= 12000 and w * h <= 6000000):
                raise ValueError("页面尺寸超出预览限制")
            bitmap = page.render(scale=min(2, 2400 / max(w, h)))
            try:
                return bitmap.to_pil().copy()
            finally:
                bitmap.close()
        finally:
            doc.close()


def pages(path):
    ext = path.suffix
    if ext in (".txt", ".md", ".markdown"):
        try:
            raw = path.read_text("utf-8-sig")
        except UnicodeDecodeError:
            raw = path.read_text("gb18030")
        yield from raw.split("\f")
    elif ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(path)
        for i, p in enumerate(reader.pages):
            try:
                s = p.extract_text() or ""
                if not s.strip() and shutil.which("tesseract"):
                    with tempfile.TemporaryDirectory() as folder:
                        png = Path(folder) / "page.png"
                        render_pdf(path, i).save(png)
                        s = ocr(png)
            except Exception:
                s = ""
            yield s
    elif ext in (".doc", ".ppt"):
        if not shutil.which("soffice"):
            raise ValueError("请安装 LibreOffice 或转成新版格式")
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(
                [
                    "soffice",
                    "-env:UserInstallation=" + (Path(folder) / "profile").as_uri(),
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    folder,
                    str(path),
                ],
                check=True,
                timeout=100,
                capture_output=True,
            )
            yield from pages(Path(folder) / (path.stem + ".pdf"))
    elif ext in (".docx", ".pptx"):
        with zipfile.ZipFile(path) as z:
            if sum(f.file_size for f in z.infolist()) > 160000000:
                raise ValueError("解压后文件过大")
        if ext == ".docx":
            from docx import Document
            from docx.table import Table

            doc = Document(path)
            lines = []
            for item in doc.iter_inner_content():
                if isinstance(item, Table):
                    lines.extend(" | ".join(c.text for c in r.cells) for r in item.rows)
                else:
                    if (item.contains_page_break or 'w:type="page"' in item._p.xml) and lines:
                        yield "\n".join(lines)
                        lines = []
                    lines.append(
                        ("# " if item.style.name.startswith("Heading") else "") + item.text
                    )
            yield "\n".join(lines)
        else:
            from pptx import Presentation

            for slide in Presentation(path).slides:
                lines = []
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        lines.append(("# " if shape == slide.shapes.title else "") + shape.text)
                    if shape.has_table:
                        lines.extend(" | ".join(c.text for c in r.cells) for r in shape.table.rows)
                yield "\n".join(lines)
    else:
        yield ocr(path)


def sections(content, previous):
    buf = []
    for line in content.splitlines():
        if (
            re.match(
                r"^(#{1,6}\s+|第.{1,10}[章节]|chapter\s+\d+|\d+\.\d+(?:\.\d+)*\s+\S)",
                line.strip(),
                re.I,
            )
            and len(line) < 100
        ):
            if buf:
                yield previous, "\n".join(buf)
            previous = line.strip().lstrip("# ").strip() or previous
            buf = []
        buf.append(line)
    if buf:
        yield previous, "\n".join(buf)
