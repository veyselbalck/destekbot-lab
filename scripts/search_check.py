"""Arama doğrulaması: soruya en yakın 5 parçayı gösterir (RAG API'den önce el ile kontrol).

Çalıştır:  python scripts/search_check.py "yıllık izin kaç gün"
"""

import sys

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from destekbot.config import Settings
from destekbot.llm import get_provider

SQL = """
SELECT document_id, section, 1 - (embedding <=> %s) AS similarity
FROM chunks
ORDER BY embedding <=> %s
LIMIT 5
"""


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows konsolunda Türkçe karakterler bozulmasın
    question = " ".join(sys.argv[1:]) or "yıllık izin kaç gün"
    settings = Settings()
    llm = get_provider(settings)
    vec = Vector(llm.embed([question], kind="query")[0])

    with psycopg.connect(settings.database_url) as conn:
        register_vector(conn)
        rows = conn.execute(SQL, (vec, vec)).fetchall()

    print(f"Soru: {question}\n")
    for doc_id, section, sim in rows:
        print(f"  {sim:.3f}  {doc_id:<20} {section}")


if __name__ == "__main__":
    main()
