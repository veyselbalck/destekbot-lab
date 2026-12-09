"""Kaynak belge dosyalarını (data/sources/*.md) okur: üstteki '---' arasındaki meta veri + gövde."""

import re
from dataclasses import dataclass
from pathlib import Path

REQUIRED = ("id", "title", "department", "access", "format", "version", "date")
FORMATS = {"md", "docx", "pdf"}


@dataclass(frozen=True)
class SourceDoc:
    id: str
    title: str
    department: str
    access: list[str]  # ["herkes"] ya da rol listesi, ör. ["ik"]
    format: str
    version: str
    date: str
    body: str
    stem: str  # dosya adı (uzantısız)


def parse_source(path: Path) -> SourceDoc:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.DOTALL)
    if not m:
        raise ValueError(f"{path.name}: başında '---' meta veri bloğu yok")
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    missing = [k for k in REQUIRED if not meta.get(k)]
    if missing:
        raise ValueError(f"{path.name}: eksik meta alanları: {missing}")
    if meta["format"] not in FORMATS:
        raise ValueError(f"{path.name}: bilinmeyen format {meta['format']!r}")
    return SourceDoc(
        id=meta["id"],
        title=meta["title"],
        department=meta["department"],
        access=[a.strip() for a in meta["access"].split(",")],
        format=meta["format"],
        version=meta["version"],
        date=meta["date"],
        body=m.group(2).strip() + "\n",
        stem=path.stem,
    )


def load_sources(directory: Path) -> list[SourceDoc]:
    return [parse_source(p) for p in sorted(directory.glob("*.md"))]
