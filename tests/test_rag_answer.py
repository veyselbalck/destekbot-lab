"""Cevap üretme mantığı: prompt, kaynak atıfı, "bulamadım" yolu. Veritabanı ve ağ yok."""

from destekbot.rag.answer import NOT_FOUND, UNSOURCED, answer, build_messages, cited_sources
from destekbot.rag.retriever import Hit
from fakes import FakeLLM

HITS = [
    Hit("ik-izin", "Yıllık İzin Yönetmeliği", "2. İzin süreleri", "1-5 yıl: 14 gün.", 0.75),
    Hit("bt-vpn", "VPN Politikası", "3. Şifre sıfırlama", "Portaldan sıfırlanır.", 0.60),
    Hit("sa-limitler", "Satın Alma Limitleri", "1. Onay limitleri", "3 teklif şart.", 0.55),
]


def test_prompt_numbers_the_chunks_and_includes_question():
    msgs = build_messages("kaç gün izin?", HITS)
    assert msgs[0].role == "system" and msgs[1].role == "user"
    user = msgs[1].content
    assert "[1] Yıllık İzin Yönetmeliği > 2. İzin süreleri" in user
    assert "[3] Satın Alma Limitleri" in user
    assert user.endswith("SORU: kaç gün izin?")


def test_cited_sources_only_returns_cited_in_order_without_duplicates():
    sources = cited_sources("Üç teklif gerekir [3]. İzin 14 gündür [1][3].", HITS)
    assert [s.document_id for s in sources] == ["sa-limitler", "ik-izin"]


def test_cited_sources_ignores_out_of_range_numbers():
    assert cited_sources("Bilgi [0] ve [9] ve [4].", HITS) == []


def test_answer_returns_text_and_cited_sources():
    llm = FakeLLM()
    llm.reply = "14 gündür [1]."
    result = answer(llm, "kaç gün izin?", HITS)
    assert result.text == "14 gündür [1]."
    assert [s.document_id for s in result.sources] == ["ik-izin"]
    assert len(llm.chat_calls) == 1


def test_not_found_reply_has_no_sources():
    llm = FakeLLM()
    llm.reply = NOT_FOUND
    result = answer(llm, "yemekhane menüsü ne?", HITS)
    assert result.text == NOT_FOUND
    assert result.sources == []


def test_no_hits_skips_llm_call():
    llm = FakeLLM()
    result = answer(llm, "herhangi bir soru", [])
    assert result.text == NOT_FOUND
    assert llm.chat_calls == []


def test_answer_without_any_citation_is_not_served():
    llm = FakeLLM()
    llm.reply = "Yıllık izin 14 gündür."  # atıf yok: kaynaksız bilgi kullanıcıya gitmemeli
    result = answer(llm, "kaç gün izin?", HITS)
    assert result.text == UNSOURCED
    assert result.sources == []


def test_answer_citing_nonexistent_chunk_is_not_served():
    llm = FakeLLM()
    llm.reply = "14 gündür [9]."  # var olmayan parça numarası
    assert answer(llm, "kaç gün izin?", HITS).text == UNSOURCED
