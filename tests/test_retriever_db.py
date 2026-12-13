"""Arama gerçek Postgres'te: yetki filtresi çalışıyor mu (yetkisiz parça hiç dönmemeli).

Gerçek veritabanı gerekir (docker compose up -d). Yoksa testler atlanır.
Test kendi şemasında (test_retriever) çalışır, gerçek verilere dokunmaz.
"""

from pathlib import Path

import psycopg
import pytest
from pgvector.psycopg import register_vector

from destekbot.config import Settings
from destekbot.ingest.pipeline import apply_schema, ingest
from destekbot.rag.retriever import CANDIDATES, search
from destekbot.sources import load_sources
from fakes import FakeLLM

DOCS = Path(__file__).resolve().parent.parent / "data" / "documents"
SOURCES = DOCS.parent / "sources"
QUESTION = "maaş kademeleri L3 kıdemli uzman bandı"


@pytest.fixture
def conn():
    try:
        c = psycopg.connect(Settings(_env_file=None).database_url, autocommit=True, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("Postgres çalışmıyor (docker compose up -d)")
    c.execute("DROP SCHEMA IF EXISTS test_retriever CASCADE")
    c.execute("CREATE SCHEMA test_retriever")
    c.execute("SET search_path TO test_retriever, public")
    apply_schema(c, 1536)
    register_vector(c)
    ingest(c, FakeLLM(), DOCS)
    yield c
    c.execute("DROP SCHEMA test_retriever CASCADE")
    c.close()


def _docs(hits):
    return {h.document_id for h in hits}


def test_no_roles_means_only_herkes_documents(conn):
    # k büyük: veritabanındaki TÜM parçalar aday, filtre dışında hiçbir şey eleme yapmasın
    hits = search(conn, FakeLLM(), QUESTION, k=100)
    assert hits and "ik-maas" not in _docs(hits)
    public = {d.id for d in load_sources(SOURCES) if d.access == ["herkes"]}
    assert _docs(hits) <= public


def test_ik_role_sees_ik_documents(conn):
    assert "ik-maas" in _docs(search(conn, FakeLLM(), QUESTION, k=100, roles=["ik"]))


def test_unrelated_role_does_not_unlock_documents(conn):
    hits = search(conn, FakeLLM(), QUESTION, k=100, roles=["e-ticaret"])
    assert "ik-maas" not in _docs(hits)
    assert "et-siparis" in _docs(hits)  # kendi rolünün belgesi açılır


def test_any_matching_role_is_enough(conn):
    # dt-ithalat: {dis-ticaret, satin-alma}; kullanıcı yalnızca satin-alma rolünde
    assert "dt-ithalat" in _docs(search(conn, FakeLLM(), "ithalat", k=100, roles=["satin-alma"]))


def test_hits_carry_version_and_date_for_conflict_handling(conn):
    hits = search(conn, FakeLLM(), "yıllık izin", k=5)
    assert all(h.version and h.doc_date for h in hits)


@pytest.mark.parametrize("mode", ["bm25", "hybrid"])
def test_keyword_search_modes_respect_the_role_filter(conn, mode):
    hits = search(conn, FakeLLM(), QUESTION, k=100, mode=mode)
    assert hits and "ik-maas" not in _docs(hits)
    assert "ik-maas" in _docs(search(conn, FakeLLM(), QUESTION, k=100, roles=["ik"], mode=mode))


def test_bm25_finds_the_section_by_its_words(conn):
    top = search(conn, FakeLLM(), "evlilik vefat", k=1, mode="bm25")[0]
    assert top.document_id == "ik-izin" and top.section.startswith("5.")


class ReversingReranker:
    """Sırayı ters çevirir: sonucun gerçekten reranker puanından geldiği görülsün."""

    def __init__(self):
        self.texts: list[str] = []

    def score(self, question, texts):
        self.texts = list(texts)
        return [float(i) for i in range(len(texts))]


def test_reranker_decides_the_order_of_the_first_candidates(conn):
    candidates = search(conn, FakeLLM(), QUESTION, k=CANDIDATES)
    hits = search(conn, FakeLLM(), QUESTION, k=5, reranker=ReversingReranker())
    assert hits == candidates[::-1][:5]


def test_reranker_reads_title_section_and_content(conn):
    reranker = ReversingReranker()
    search(conn, FakeLLM(), QUESTION, k=5, reranker=reranker)
    first = search(conn, FakeLLM(), QUESTION, k=1)[0]
    assert reranker.texts[0] == f"{first.title} > {first.section}\n{first.content}"


def test_unauthorized_chunks_never_reach_the_reranker(conn):
    salary = [h.content for h in search(conn, FakeLLM(), QUESTION, k=1000, roles=["ik"])
              if h.document_id == "ik-maas"]
    reranker = ReversingReranker()
    search(conn, FakeLLM(), QUESTION, k=1000, reranker=reranker)  # k büyük: bütün adaylar gider
    assert salary and reranker.texts
    assert not any(s in t for s in salary for t in reranker.texts)


def test_rerank_candidate_count_can_be_lowered(conn):
    reranker = ReversingReranker()
    search(conn, FakeLLM(), QUESTION, k=5, reranker=reranker, candidates=10)
    assert len(reranker.texts) == 10
