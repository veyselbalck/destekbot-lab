"""Okuyucular: PDF/DOCX/MD çıktısındaki bölümler kaynak Markdown'daki bölümlerle aynı mı?

Kaynak (data/sources) gerçeğin referansıdır. Üç biçimin okuyucusu da aynı başlıkları
bulmalı. Bulamazsa biçime özgü bir okuma hatası var demektir.
"""

import json
from pathlib import Path

import pytest

from destekbot.ingest.readers import read_document

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "data" / "documents"
MANIFEST = json.loads((DOCS / "manifest.json").read_text(encoding="utf-8"))


def _source_titles(entry) -> list[str]:
    src = ROOT / "data" / "sources" / (Path(entry["file"]).stem + ".md")
    return [ln[3:].strip() for ln in src.read_text(encoding="utf-8").splitlines() if ln.startswith("## ")]


@pytest.mark.parametrize("entry", MANIFEST, ids=lambda e: e["file"])
def test_bolum_basliklari_kaynakla_ayni(entry):
    sections = read_document(DOCS / entry["file"], entry["format"])
    assert [s.title for s in sections] == _source_titles(entry)
    assert all(len(s.text) > 20 for s in sections)


def test_pdf_turkce_karakterleri_dogru_okur():
    maas = next(e for e in MANIFEST if e["id"] == "ik-maas")
    text = " ".join(s.text for s in read_document(DOCS / maas["file"], "pdf"))
    assert "ödenir" in text and "Yıllık" in text
