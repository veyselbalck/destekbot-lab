"""Arama: soruyu vektöre çevirir, veritabanından en yakın parçaları getirir.

Şimdilik yalnızca vektör arama. Hibrit arama + yeniden sıralama sonraki işte (AI-5).

Yetki: kullanıcı yalnızca `access` listesi kendi rollerinden biriyle kesişen parçaları görür.
Filtre LLM'e gitmeden ÖNCE, veritabanında uygulanır: yetkisiz parça prompt'a hiç girmez.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import psycopg
from pgvector import Vector

from destekbot.llm.base import LLMProvider

# <=> pgvector'ün kosinüs uzaklığı operatörü; 1 - uzaklık = benzerlik (1'e yakın = çok benzer).
_SQL = """
SELECT c.document_id, d.title, c.section, c.content, 1 - (c.embedding <=> %(q)s) AS similarity,
       d.version, d.doc_date
FROM chunks c
JOIN documents d ON d.id = c.document_id
WHERE c.access && %(roles)s::text[]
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
    version: str = ""  # çelişkili belgelerde hangisinin yeni olduğunu modele söylemek için
    doc_date: date | None = None


def search(
    conn: psycopg.Connection,
    llm: LLMProvider,
    question: str,
    k: int = 5,
    roles: Sequence[str] = (),
) -> list[Hit]:
    """conn'a pgvector tipi tanıtılmış olmalı (register_vector).

    roles: kullanıcının rolleri. "herkes" belgeleri her zaman görünür, ayrıca yazmak gerekmez.
    """
    vec = Vector(llm.embed([question])[0])
    allowed = sorted({"herkes", *roles})
    rows = conn.execute(_SQL, {"q": vec, "k": k, "roles": allowed}).fetchall()
    return [Hit(*row) for row in rows]
