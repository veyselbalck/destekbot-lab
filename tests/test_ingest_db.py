"""Yükleme hattı gerçek Postgres'te: idempotent mi, yetki alanı taşınıyor mu, silme çalışıyor mu.

Gerçek veritabanı gerekir (docker compose up -d). Yoksa testler atlanır.
Test kendi şemasında (test_ingest) çalışır, gerçek verilere dokunmaz.
"""

import json
import shutil
from pathlib import Path

import psycopg
import pytest
from pgvector.psycopg import register_vector

from destekbot.config import Settings
from destekbot.ingest.pipeline import apply_schema, ingest
from destekbot.rag.retriever import search
from fakes import FakeLLM

DOCS = Path(__file__).resolve().parent.parent / "data" / "documents"
COUNT = len(json.loads((DOCS / "manifest.json").read_text(encoding="utf-8")))


@pytest.fixture
def conn():
    try:
        c = psycopg.connect(Settings(_env_file=None).database_url, autocommit=True, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("Postgres çalışmıyor (docker compose up -d)")
    c.execute("DROP SCHEMA IF EXISTS test_ingest CASCADE")
    c.execute("CREATE SCHEMA test_ingest")
    c.execute("SET search_path TO test_ingest, public")
    apply_schema(c, 1536)
    register_vector(c)
    yield c
    c.execute("DROP SCHEMA test_ingest CASCADE")
    c.close()


def _count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_ilk_yukleme_ve_tekrar_calistirma(conn):
    llm = FakeLLM()
    first = ingest(conn, llm, DOCS)
    assert first.added == COUNT and first.skipped == 0
    chunks = _count(conn, "chunks")
    assert chunks == first.chunks > COUNT

    second = ingest(conn, llm, DOCS)  # aynı belgeler: hiçbir şey değişmemeli
    assert second.skipped == COUNT and second.added == 0 and second.chunks == 0
    assert _count(conn, "chunks") == chunks  # kopya yok


def test_yetki_alani_parcalara_tasinir(conn):
    ingest(conn, FakeLLM(), DOCS)
    rows = conn.execute("SELECT DISTINCT access FROM chunks WHERE document_id = 'ik-maas'").fetchall()
    assert rows == [(["ik"],)]  # maaş belgesinin tüm parçaları yalnızca İK'ya açık


def test_degisen_belge_yeniden_islenir_ve_kalkan_silinir(conn, tmp_path):
    work = tmp_path / "documents"
    shutil.copytree(DOCS, work)
    llm = FakeLLM()
    ingest(conn, llm, work)

    manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
    manifest[0]["access"] = ["ik"]  # erişim değişti: belge yeniden işlenmeli
    removed_id = manifest.pop()["id"]  # son belge manifest'ten kalktı
    (work / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    stats = ingest(conn, llm, work)
    assert stats.updated == 1 and stats.removed == 1 and stats.skipped == COUNT - 2
    assert _count(conn, "documents") == COUNT - 1
    assert conn.execute("SELECT count(*) FROM chunks WHERE document_id = %s", (removed_id,)).fetchone()[0] == 0
    assert conn.execute(
        "SELECT DISTINCT access FROM chunks WHERE document_id = %s", (manifest[0]["id"],)
    ).fetchall() == [(["ik"],)]


def test_embedding_turu_degisince_belgeler_yeniden_islenir(conn):
    ingest(conn, FakeLLM(), DOCS)
    llm = FakeLLM()
    llm.document_task = "RETRIEVAL_DOCUMENT"  # vektörler artık farklı üretiliyor
    stats = ingest(conn, llm, DOCS)
    assert stats.updated == COUNT and stats.skipped == 0
    assert set(llm.kinds) == {"document"}


def test_her_belge_icin_bir_kez_kapsam_uretilir_ve_saklanir(conn):
    llm = FakeLLM()
    llm.reply = "Yalnızca deneme kapsamı."
    ingest(conn, llm, DOCS)
    assert len(llm.chat_calls) == COUNT
    assert not any("deneme kapsamı" in t for t in llm.texts)  # arama metnine girmez, yalnızca cevapta
    assert search(conn, llm, "izin", k=1)[0].scope == "Yalnızca deneme kapsamı."

    ingest(conn, llm, DOCS)  # değişmeyen belge için model yeniden çağrılmaz
    assert len(llm.chat_calls) == COUNT
