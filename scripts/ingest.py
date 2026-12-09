"""Belgeleri veritabanına yükler. Tekrar çalıştırmak güvenlidir.

Önce:      docker compose up -d
Çalıştır:  python scripts/ingest.py
"""

from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from destekbot.config import Settings
from destekbot.ingest.pipeline import apply_schema, ingest
from destekbot.llm import get_provider

DOCUMENTS = Path(__file__).resolve().parent.parent / "data" / "documents"


def main() -> None:
    settings = Settings()
    llm = get_provider(settings)
    with psycopg.connect(settings.database_url, autocommit=True) as conn:
        apply_schema(conn, settings.embed_dim)
        register_vector(conn)  # eklenti kurulduktan sonra: vector tipini Python'a tanıt
        stats = ingest(conn, llm, DOCUMENTS)
        total = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]

    print(
        f"Eklendi: {stats.added} | Güncellendi: {stats.updated} | "
        f"Atlandı: {stats.skipped} | Silindi: {stats.removed}"
    )
    print(f"Bu çalışmada yazılan parça: {stats.chunks} | Veritabanındaki toplam parça: {total}")


if __name__ == "__main__":
    main()
