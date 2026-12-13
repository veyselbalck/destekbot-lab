"""Değerlendirme puanlaması: sıra bulma, bilgi kontrolü, özet sayılar. Ağ ve veritabanı yok."""

from pathlib import Path

import pytest

from destekbot.eval.runner import (
    Question,
    Result,
    evaluate_one,
    facts_present,
    load_questions,
    rank_of,
    summarize,
)
from destekbot.rag import answer as answer_module
from destekbot.rag.retriever import Hit
from fakes import FakeLLM


def hit(doc, section):
    return Hit(doc, "Başlık", section, "metin", 0.5)


def q(doc="ik-izin", section="2.", must=("14",)):
    return Question("q", "dogrudan", "soru", doc, section, list(must))


def test_rank_of_finds_position_by_doc_and_section_prefix():
    hits = [hit("bt-vpn", "2. Şifre"), hit("ik-izin", "3. İzin talebi"), hit("ik-izin", "2. İzin süreleri")]
    assert rank_of(q(), hits) == 3


def test_rank_of_none_when_missing():
    assert rank_of(q(), [hit("bt-vpn", "2. Şifre")]) is None


def test_same_doc_wrong_section_is_not_a_hit():
    assert rank_of(q(section="2."), [hit("ik-izin", "3. İzin talebi")]) is None


def test_facts_present_is_case_insensitive_and_needs_all():
    assert facts_present("Şifre 90 günde bir DEĞİŞİR", ["90"])
    assert not facts_present("14 gün", ["14", "20"])


def test_facts_present_rejects_forbidden_stale_info():
    text = "Normal öncelikte 8 iş saati [1]. (Laptopta 4 iş saati [2])"
    assert facts_present(text, ["4"])
    assert not facts_present(text, ["4"], ["8 iş saati"])


def test_summarize_counts_and_ignores_unanswerable_in_retrieval():
    ok = Result(q(), rank=1, fact_ok=True, cited_ok=True)
    miss = Result(q(), rank=None, fact_ok=False, cited_ok=False)
    no_ans = Result(q(doc=None, section=None, must=()), refusal_ok=True)
    s = summarize([ok, miss, no_ans])
    assert s["answerable"] == 2 and s["unanswerable"] == 1
    assert s["hit@1"] == 0.5 and s["hit@5"] == 0.5
    assert s["mrr"] == 0.5
    assert s["refusal_ok"] == 1.0
    assert s["answer_ok"] == pytest.approx(2 / 3)


def test_errored_questions_are_excluded_from_rates_but_counted():
    good = Result(q(), rank=1, fact_ok=True, cited_ok=True)
    err = Result(q(), error="LLMRateLimitError")  # ölçülemedi: "yanlış" sayılmamalı
    assert not err.answer_ok
    s = summarize([good, err])
    assert s["errors"] == 1 and s["questions"] == 2 and s["answerable"] == 1
    assert s["hit@1"] == 1.0 and s["answer_ok"] == 1.0


def test_summarize_with_only_errors_does_not_divide_by_zero():
    s = summarize([Result(q(), error="LLMTimeoutError")])
    assert s["errors"] == 1 and s["hit@1"] == 0.0 and s["answer_ok"] == 0.0


def test_evaluate_one_passes_question_roles_to_search(monkeypatch):
    from destekbot.eval import runner

    seen = {}

    def fake_search(conn, llm, question, k=5, roles=()):
        seen["roles"] = roles
        return []

    monkeypatch.setattr(runner, "search", fake_search)
    llm = FakeLLM()
    evaluate_one(None, llm, Question("q", "yetki", "soru", None, None, [], roles=["ik"]))
    assert seen["roles"] == ["ik"]


def test_evaluate_one_scores_a_good_answer(monkeypatch):
    from destekbot.eval import runner

    hits = [hit("ik-izin", "2. İzin süreleri")]
    monkeypatch.setattr(runner, "search", lambda conn, llm, question, k=5, roles=(): hits)
    llm = FakeLLM()
    llm.reply = "14 gündür [1]."
    r = evaluate_one(None, llm, q())
    assert r.rank == 1 and r.fact_ok and r.cited_ok and r.answer_ok
    assert r.input_tokens == 10 and r.output_tokens == 5


def test_evaluate_one_unanswerable_needs_refusal_without_sources(monkeypatch):
    from destekbot.eval import runner

    monkeypatch.setattr(runner, "search", lambda conn, llm, question, k=5, roles=(): [hit("ik-izin", "2. X")])
    llm = FakeLLM()
    llm.reply = answer_module.NOT_FOUND
    r = evaluate_one(None, llm, q(doc=None, section=None, must=()))
    assert r.refusal_ok and r.answer_ok
    llm.reply = "Uydurma cevap [1]."
    assert not evaluate_one(None, llm, q(doc=None, section=None, must=())).refusal_ok


def test_question_file_is_valid_and_ids_unique():
    qs = load_questions(Path(__file__).resolve().parent.parent / "data" / "eval" / "questions.json")
    assert len(qs) == len({x.id for x in qs}) >= 20
    for x in qs:
        assert (x.doc is None) == (x.section is None) == (not x.must_contain)


def test_evaluate_passes_search_options_to_search(monkeypatch):
    from destekbot.eval import runner

    seen = {}

    def fake_search(conn, llm, question, k=5, roles=(), **options):
        seen.update(k=k, **options)
        return []

    monkeypatch.setattr(runner, "search", fake_search)
    runner.evaluate(None, FakeLLM(), [q()], k=3, reranker="R", candidates=5)
    assert seen == {"k": 5, "reranker": "R", "candidates": 5}  # arama derinliği en az 5


def test_facts_present_ignores_citation_numbers():
    assert not facts_present("Şirket %5 eşleştirir [3].", ["3"])  # "3" yalnızca atıfta
    assert facts_present("Şirket %3 eşleştirir [1].", ["3"])


def test_model_gets_only_k_chunks_but_rank_is_measured_to_five(monkeypatch):
    from destekbot.eval import runner

    hits = [hit("bt-vpn", "1."), hit("bt-vpn", "2."), hit("bt-vpn", "3."), hit("ik-izin", "2. X")]
    monkeypatch.setattr(runner, "search", lambda conn, llm, question, k=5, roles=(): hits[:k])
    llm = FakeLLM()
    llm.reply = "14 [1]."
    r = evaluate_one(None, llm, q(), k=3)
    assert r.rank == 4  # sıra ilk 5'te aranır: hit@5 gerçekten hit@5 kalır
    prompt = llm.chat_calls[0][-1].content
    assert "[3]" in prompt and "[4]" not in prompt  # modele yalnızca 3 parça gitti
