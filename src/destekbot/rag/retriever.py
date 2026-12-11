"""Arama: soruyu vektöre çevirir, veritabanından en yakın parçaları getirir.

Şimdilik yalnızca vektör arama. Hibrit arama + yeniden sıralama sonraki işte (AI-5),
yetki filtresi de ayrı bir işte gelecek: bu yüzden arama tek bir yerde durur, sonradan genişler.
"""

from dataclasses import dataclass

import psycopg
from pgvector import Vector

from destekbot.llm.base import LLMProvider

# <=> pgvector'ün kosinüs uzaklığı operatörü; 1 - uzaklık = benzerlik (1'e yakın = çok benzer).
_SQL = """
SELECT c.document_id, d.title, c.section, c.content, 1 - (c.embedding <=> %(q)s) AS similarity
FROM chunks c
JOIN documents d ON d.id = c.document_id
ORDER BY c.embedding <=> %(q)s
LIMIT %(k)s
"""


@dataclass(frozen=True)
class Hit:
    document_id: str
    title: str
    section: str
    content: str
    similarity: float


def search(conn: psycopg.Connection, llm: LLMProvider, question: str, k: int = 5) -> list[Hit]:
    """conn'a pgvector tipi tanıtılmış olmalı (register_vector)."""
    vec = Vector(llm.embed([question])[0])
    rows = conn.execute(_SQL, {"q": vec, "k": k}).fetchall()
    return [Hit(*row) for row in rows]
