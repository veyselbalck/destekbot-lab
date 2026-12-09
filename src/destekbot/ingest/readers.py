"""Belge okuyucular: PDF, DOCX ve MD dosyalarını aynı biçime çevirir: bölüm başlığı + metin.

Her biçimin kendi okuyucusu var çünkü bölüm başlığını bulma yolu farklı:
- MD:   "## " ile başlayan satırlar
- DOCX: "Heading" stilindeki paragraflar (Word başlığı gerçekten başlık olarak işaretler)
- PDF:  başlık bilgisi kaybolur; "3. Başlık" biçimindeki kısa satırlardan tahmin edilir
"""

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Section:
    title: str
    text: str


class _Collector:
    """Satırları bölümlere toplar."""

    def __init__(self) -> None:
        self.sections: list[Section] = []
        self._title = "Giriş"
        self._lines: list[str] = []

    def start(self, title: str) -> None:
        self.flush()
        self._title = title.strip()

    def add(self, line: str) -> None:
        self._lines.append(line)

    def flush(self) -> None:
        text = "\n".join(self._lines).strip()
        if text:
            self.sections.append(Section(self._title, text))
        self._lines = []


def read_markdown(path: Path) -> list[Section]:
    c = _Collector()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            c.start(line[3:])
        elif line.startswith("# "):
            continue  # belge başlığı: manifest'te zaten var
        else:
            c.add(line)
    c.flush()
    return c.sections


def read_docx(path: Path) -> list[Section]:
    from docx import Document

    c = _Collector()
    for p in Document(str(path)).paragraphs:
        style, text = p.style.name, p.text.strip()
        if not text or style == "Title":
            continue
        if style.startswith("Heading"):
            c.start(text)
        elif style == "List Bullet":
            c.add("- " + text)
        else:
            c.add(text)
    c.flush()
    return c.sections


# "3. Sevkiyat belgeleri" gibi kısa, ':' ve sonda '.' içermeyen satır = bölüm başlığı
_PDF_HEADING = re.compile(r"^\d+\.\s+\S[^:]{0,70}$")


def read_pdf(path: Path) -> list[Section]:
    from pypdf import PdfReader

    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    c = _Collector()
    seen_heading = False  # ilk başlıktan önceki satırlar belge başlığıdır, atılır
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if _PDF_HEADING.match(line) and not line.endswith("."):
            c.start(line)
            seen_heading = True
        elif seen_heading:
            c.add(line.replace("•", "-", 1) if line.startswith("•") else line)
    c.flush()
    return c.sections


READERS = {"md": read_markdown, "docx": read_docx, "pdf": read_pdf}


def read_document(path: Path, fmt: str) -> list[Section]:
    try:
        reader = READERS[fmt]
    except KeyError:
        raise ValueError(f"Desteklenmeyen biçim: {fmt!r} ({path.name})") from None
    return reader(path)
