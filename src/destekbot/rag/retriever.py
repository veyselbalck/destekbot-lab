"""Arama: soruyu vektöre çevirir, veritabanından en yakın parçaları getirir.

Üç mod var: "vector" (anlam araması, varsayılan), "bm25" (kelime araması, ölçüm için) ve
"hybrid" (ikisinin RRF ile birleşimi).

Yetki: kullanıcı yalnızca `access` listesi kendi rollerinden biriyle kesişen parçaları görür.
Filtre LLM'e gitmeden ÖNCE, veritabanında uygulanır: yetkisiz parça prompt'a hiç girmez.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import psycopg
from pgvector import Vector

from destekbot.llm.base import LLMProvider
from destekbot.rag import bm25
from destekbot.rag.fusion import rrf

MODES = ("vector", "bm25", "hybrid")
CANDIDATES = 20  # hibritte her aramanın ilk kaç sonucu birleştirmeye girer

# <=> pgvector'ün kosinüs uzaklığı operatörü; 1 - uzaklık = benzerlik (1'e yakın = çok benzer).
_SQL = """
SELECT c.document_id, d.title, c.section, c.content, 1 - (c.embedding <=> %(q)s) AS similarity,
       d.version, d.doc_date, d.scope
FROM chunks c
JOIN documents d ON d.id = c.document_id
WHERE c.access && %(roles)s::text[]
ORDER BY c.embedding <=> %(q)s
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
    scope: str = ""  # belgenin kapsam cümlesi: parça tek başına bağlamsız kalmasın


def search(
    conn: psycopg.Connection,
    llm: LLMProvider,
    question: str,
    k: int = 5,
    roles: Sequence[str] = (),
    mode: str = "vector",
) -> list[Hit]:
    """conn'a pgvector tipi tanıtılmış olmalı (register_vector).

    roles: kullanıcının rolleri. "herkes" belgeleri her zaman görünür, ayrıca yazmak gerekmez.
    Hit.similarity her modda vektör benzerliğidir, sıralama puanı değil.
    """
    if mode not in MODES:
        raise ValueError(f"bilinmeyen arama modu: {mode}")
    vec = Vector(llm.embed([question], kind="query")[0])
    allowed = sorted({"herkes", *roles})
    params = {"q": vec, "k": k, "roles": allowed}
    if mode == "vector":
        return [Hit(*row) for row in conn.execute(_SQL + "LIMIT %(k)s", params).fetchall()]

    # Kelime araması yetkili parçaların tamamını görmeli; rol filtresi yine SQL'de uygulanır.
    # Liste vektör sırasıyla gelir, yani vektör sıralaması 0, 1, 2, ...
    hits = [Hit(*row) for row in conn.execute(_SQL, params).fetchall()]
    texts = [f"{h.title} > {h.section}\n{h.content}" for h in hits]  # embedding ile aynı metin
    keyword = [i for i, _ in bm25.rank(question, texts)]
    if mode == "bm25":
        order = keyword
    else:
        depth = max(CANDIDATES, k)
        order = rrf([range(len(hits))[:depth], keyword[:depth]])
    return [hits[i] for i in order[:k]]
