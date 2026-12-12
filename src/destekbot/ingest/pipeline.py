"""Yükleme hattı: manifest'teki belgeleri okur, parçalar, embedding çıkarır, veritabanına yazar.

Tekrar çalıştırmaya dayanıklıdır (idempotent):
- Değişmeyen belge atlanır (içerik + meta veri + embedding modeli özeti aynıysa).
- Yeni ya da değişen belge için model bir kez çağrılıp kapsam cümlesi üretilir (bkz. scope.py).
- Değişen belgenin eski parçaları silinir, yenileri tek işlemde (transaction) yazılır.
- Manifest'ten kalkan belge veritabanından da silinir.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import psycopg
from pgvector import Vector

from destekbot.ingest.chunker import split_text
from destekbot.ingest.readers import read_document
from destekbot.ingest.scope import SCOPE_VERSION, describe_scope
from destekbot.llm.base import LLMProvider

SCHEMA_FILE = Path(__file__).resolve().parents[3] / "db" / "schema.sql"


@dataclass
class Stats:
    added: int = 0
    updated: int = 0
    skipped: int = 0
    removed: int = 0
    chunks: int = 0  # bu çalışmada yazılan parça sayısı


def apply_schema(conn: psycopg.Connection, embed_dim: int) -> None:
    sql = SCHEMA_FILE.read_text(encoding="utf-8").replace("{{EMBED_DIM}}", str(embed_dim))
    conn.execute(sql)


def _content_hash(path: Path, entry: dict, llm: LLMProvider) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    h.update(json.dumps(entry, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    # Embedding modeli ya da boyutu değişirse eski vektörler geçersizdir: yeniden işle.
    h.update(f"{llm.name}:{llm.embed_model}:{llm.embed_dim}".encode())
    if llm.document_task:  # boşsa özet eskisiyle aynı kalır, gereksiz yeniden yükleme olmaz
        h.update(f":{llm.document_task}".encode())
    h.update(SCOPE_VERSION.encode())
    return h.hexdigest()


def ingest(conn: psycopg.Connection, llm: LLMProvider, documents_dir: Path) -> Stats:
    """conn autocommit=True olmalı: her belge kendi transaction'ında yazılır."""
    manifest = json.loads((documents_dir / "manifest.json").read_text(encoding="utf-8"))
    existing = dict(conn.execute("SELECT id, content_hash FROM documents").fetchall())
    stats = Stats()

    for entry in manifest:
        path = documents_dir / entry["file"]
        digest = _content_hash(path, entry, llm)
        if existing.get(entry["id"]) == digest:
            stats.skipped += 1
            continue

        sections = read_document(path, entry["format"])
        scope = describe_scope(llm, entry["title"], sections)
        pieces = [(s.title, part) for s in sections for part in split_text(s.text)]
        # Belge ve bölüm adını metne ekleriz: "VPN > Şifre kuralları" gibi bağlam aramayı iyileştirir.
        texts = [f"{entry['title']} > {title}\n{text}" for title, text in pieces]
        vectors = llm.embed(texts, kind="document")

        with conn.transaction():
            conn.execute("DELETE FROM documents WHERE id = %s", (entry["id"],))  # chunks da gider
            conn.execute(
                """INSERT INTO documents
                   (id, title, department, access, version, doc_date, source_file, content_hash, scope)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    entry["id"], entry["title"], entry["department"], entry["access"],
                    entry["version"], entry["date"], entry["file"], digest, scope,
                ),
            )
            with conn.cursor() as cur:
                cur.executemany(
                    """INSERT INTO chunks
                       (document_id, chunk_index, section, content, access, embedding)
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    [
                        (entry["id"], i, title, text, entry["access"], Vector(vec))
                        for i, ((title, text), vec) in enumerate(zip(pieces, vectors))
                    ],
                )
        stats.chunks += len(pieces)
        if entry["id"] in existing:
            stats.updated += 1
        else:
            stats.added += 1

    # Manifest'ten kalkan belgeleri sil
    keep = {e["id"] for e in manifest}
    for doc_id in set(existing) - keep:
        conn.execute("DELETE FROM documents WHERE id = %s", (doc_id,))
        stats.removed += 1
    return stats
