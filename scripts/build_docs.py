"""Kaynak belgeleri (data/sources/*.md) gerçek dosyalara çevirir:
data/documents/ altına .md, .docx ve .pdf üretir, ayrıca manifest.json yazar.

Çalıştır:  python scripts/build_docs.py
Gerekli:   pip install -e ".[docs]"
"""

import json
import os
import re
from pathlib import Path

from destekbot.sources import SourceDoc, load_sources

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "sources"
OUT = ROOT / "data" / "documents"
FONT_DIR = Path(os.environ.get("FONT_DIR", "C:/Windows/Fonts"))  # Türkçe karakter için Arial


def blocks(body: str):
    """Gövdeyi (tür, metin) çiftlerine ayırır: h1, h2, bullet, number, para."""
    for line in body.splitlines():
        line = line.rstrip()
        if not line:
            continue
        if line.startswith("## "):
            yield "h2", line[3:]
        elif line.startswith("# "):
            yield "h1", line[2:]
        elif line.startswith("- "):
            yield "bullet", line[2:]
        elif re.match(r"\d+\. ", line):
            yield "number", line
        else:
            yield "para", line


def write_md(doc: SourceDoc, path: Path) -> None:
    path.write_text(doc.body, encoding="utf-8")


def write_docx(doc: SourceDoc, path: Path) -> None:
    from docx import Document

    d = Document()
    d.core_properties.title = doc.title

    def add_runs(par, text: str) -> None:
        for i, part in enumerate(text.split("**")):
            if part:
                par.add_run(part).bold = i % 2 == 1

    for kind, text in blocks(doc.body):
        if kind == "h1":
            d.add_heading(text, level=0)
        elif kind == "h2":
            d.add_heading(text, level=1)
        elif kind == "bullet":
            add_runs(d.add_paragraph(style="List Bullet"), text)
        else:  # number ve para: numarayı metinde bırak
            add_runs(d.add_paragraph(), text)
    d.save(path)


def write_pdf(doc: SourceDoc, path: Path) -> None:
    from fpdf import FPDF

    regular, bold = FONT_DIR / "arial.ttf", FONT_DIR / "arialbd.ttf"
    if not regular.exists():
        raise FileNotFoundError(f"{regular} yok. FONT_DIR ortam değişkenini ayarla.")

    pdf = FPDF()
    pdf.set_title(doc.title)
    pdf.add_font("Arial", "", str(regular))
    pdf.add_font("Arial", "B", str(bold))
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()

    def cell(text: str, size: int, style: str = "", indent: int = 0, gap: int = 2) -> None:
        pdf.set_font("Arial", style, size)
        pdf.set_x(pdf.l_margin + indent)
        pdf.multi_cell(0, size * 0.55, text, markdown=True, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(gap)

    for kind, text in blocks(doc.body):
        if kind == "h1":
            cell(text, 18, "B", gap=4)
        elif kind == "h2":
            pdf.ln(2)
            cell(text, 13, "B")
        elif kind == "bullet":
            cell("•  " + text, 11, indent=5, gap=1)
        else:
            cell(text, 11)
    pdf.output(str(path))


WRITERS = {"md": write_md, "docx": write_docx, "pdf": write_pdf}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for doc in load_sources(SRC):
        filename = f"{doc.stem}.{doc.format}"
        WRITERS[doc.format](doc, OUT / filename)
        manifest.append(
            {
                "id": doc.id,
                "title": doc.title,
                "department": doc.department,
                "access": doc.access,
                "format": doc.format,
                "version": doc.version,
                "date": doc.date,
                "file": filename,
            }
        )
        print(f"  {filename}")
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"{len(manifest)} belge üretildi -> {OUT}")


if __name__ == "__main__":
    main()
