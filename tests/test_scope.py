"""Belge kapsam cümlesi: üretimi ve parçalara eklenmesi (ağ ve veritabanı yok)."""

from destekbot.ingest.readers import Section
from destekbot.ingest.scope import SCOPE_MAX_CHARS, describe_scope
from destekbot.rag.answer import build_messages
from destekbot.rag.retriever import Hit, search
from fakes import FakeLLM


def test_model_sees_the_whole_document_and_reply_is_one_line():
    llm = FakeLLM()
    llm.reply = "  Trendyol mağazalarını\nkapsar.  "
    sections = [Section("1. Kapsam", "Trendyol satışları."), Section("2. Stok", "Stok senkronu.")]
    assert describe_scope(llm, "Pazaryeri Prosedürü", sections) == "Trendyol mağazalarını kapsar."
    sent = llm.chat_calls[0][-1].content
    assert "Pazaryeri Prosedürü" in sent and "Trendyol satışları." in sent and "Stok senkronu." in sent


def test_a_very_long_reply_is_cut():
    llm = FakeLLM()
    llm.reply = "uzun " * 500
    assert len(describe_scope(llm, "Belge", [Section("1.", "metin")])) <= SCOPE_MAX_CHARS


def test_the_model_is_given_the_scope_with_the_chunk():
    hit = Hit("d", "Belge", "1. Bölüm", "metin", 0.5, scope="Trendyol satışları.")
    assert "Kapsam: Trendyol satışları.\nmetin" in build_messages("soru", [hit])[1].content


def test_search_ignores_the_scope():
    # ölçüldü: kapsam cümlesi aramaya girince parçalar birbirine benziyor ve sıralama bozuluyor
    rows = [("d1", "Belge", "Bölüm", "genel metin", 0.5, "1", None, "Trendyol satışlarını kapsar.")]
    conn = type("Conn", (), {"execute": lambda *a: type("Cur", (), {"fetchall": lambda _: rows})()})()
    assert search(conn, FakeLLM(), "Trendyol", mode="bm25") == []
