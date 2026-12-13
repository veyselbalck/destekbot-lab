"""Değerlendirme: soru setini RAG hattından geçirir, arama ve cevap kalitesini ölçer.

Ölçümler deterministiktir (LLM hakem yok, o sonraki aşama):
- Arama: beklenen (belge, bölüm) ilk k sonuçta mı, kaçıncı sırada? -> hit@k, MRR
- Cevap: beklenen bilgi metinde geçiyor mu (must_contain), eski/çelişkili bilgi geçmiyor mu
  (must_not_contain), beklenen belge kaynakta gösterilmiş mi?
- Cevapsız sorular: model "bulamadım" demeli ve kaynak göstermemeli.
"""

import json
import logging
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

import psycopg

from destekbot.llm import LLMError, LLMProvider
from destekbot.rag.answer import NOT_FOUND, answer
from destekbot.rag.retriever import Hit, search

log = logging.getLogger(__name__)
K = 5


@dataclass(frozen=True)
class Question:
    id: str
    category: str
    question: str
    doc: str | None  # None: belgelerde cevabı olmayan soru
    section: str | None  # bölüm numarası öneki, örn. "2."
    must_contain: list[str]
    must_not_contain: list[str] = field(default_factory=list)  # eski/çelişkili bilgi geçmemeli
    roles: list[str] = field(default_factory=list)  # soruyu soran kullanıcının rolleri (yetki testi)


@dataclass
class Result:
    question: Question
    rank: int | None = None  # beklenen parçanın aramadaki sırası (1'den başlar), yoksa None
    answer: str = ""
    cited: list[str] = field(default_factory=list)  # "belge > bölüm"
    fact_ok: bool = False
    cited_ok: bool = False
    refusal_ok: bool = False  # yalnızca cevapsız sorularda anlamlı
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None

    @property
    def answerable(self) -> bool:
        return self.question.doc is not None

    @property
    def answer_ok(self) -> bool:
        if self.error:
            return False
        return (self.fact_ok and self.cited_ok) if self.answerable else self.refusal_ok


def load_questions(path: Path) -> list[Question]:
    return [Question(**q) for q in json.loads(path.read_text(encoding="utf-8"))]


def _matches(q: Question, document_id: str, section: str) -> bool:
    return document_id == q.doc and section.startswith(q.section or "")


def rank_of(q: Question, hits: list[Hit]) -> int | None:
    for i, h in enumerate(hits, start=1):
        if _matches(q, h.document_id, h.section):
            return i
    return None


def facts_present(text: str, must_contain: list[str], must_not_contain: Sequence[str] = ()) -> bool:
    low = re.sub(r"\[\d+\]", "", text).lower()  # "[3]" atıf numarasıdır, "3" bilgisi değil
    return all(m.lower() in low for m in must_contain) and not any(
        m.lower() in low for m in must_not_contain
    )


def evaluate_one(
    conn: psycopg.Connection, llm: LLMProvider, q: Question, k: int = K, **search_options
) -> Result:
    """k: modele giden parça sayısı. search_options: search()'e aynen geçer (örn. reranker).

    Arama en az K derinlikte yapılır ki k küçükken de hit@5 ve MRR aynı anlama gelsin.
    """
    res = Result(q)
    try:
        hits = search(conn, llm, q.question, k=max(k, K), roles=q.roles, **search_options)
        res.rank = rank_of(q, hits) if q.doc else None
        ans = answer(llm, q.question, hits[:k])
    except LLMError as exc:
        res.error = type(exc).__name__
        return res
    res.answer = ans.text
    res.cited = [f"{s.document_id} > {s.section}" for s in ans.sources]
    res.input_tokens, res.output_tokens = ans.usage.input_tokens, ans.usage.output_tokens
    if q.doc:
        res.fact_ok = facts_present(ans.text, q.must_contain, q.must_not_contain)
        res.cited_ok = any(_matches(q, s.document_id, s.section) for s in ans.sources)
    else:
        res.refusal_ok = NOT_FOUND in ans.text and not ans.sources
    return res


def summarize(results: list[Result]) -> dict:
    """Sayıları tek yerde toplar.

    Hata veren sorular (ağ, kota...) oranlara girmez: "sistem yanlış yaptı" ile "ölçemedik"
    ayrı şeylerdir. Hata sayısı ayrıca raporlanır. Cevapsız sorular arama metriklerine girmez.
    """
    measured = [r for r in results if not r.error]
    answerable = [r for r in measured if r.answerable]
    unanswerable = [r for r in measured if not r.answerable]

    def frac(rs: list[Result], pred) -> float:
        return sum(1 for r in rs if pred(r)) / len(rs) if rs else 0.0

    def hit_at(k: int) -> float:
        return frac(answerable, lambda r: r.rank is not None and r.rank <= k)

    return {
        "questions": len(results),
        "answerable": len(answerable),
        "unanswerable": len(unanswerable),
        "hit@1": hit_at(1),
        "hit@3": hit_at(3),
        "hit@5": hit_at(5),
        "mrr": (sum(1 / r.rank for r in answerable if r.rank) / len(answerable)) if answerable else 0.0,
        "fact_ok": frac(answerable, lambda r: r.fact_ok),
        "cited_ok": frac(answerable, lambda r: r.cited_ok),
        "refusal_ok": frac(unanswerable, lambda r: r.refusal_ok),
        "answer_ok": frac(measured, lambda r: r.answer_ok),
        "errors": len(results) - len(measured),
        "input_tokens": sum(r.input_tokens for r in results),
        "output_tokens": sum(r.output_tokens for r in results),
    }


def evaluate(
    conn: psycopg.Connection,
    llm: LLMProvider,
    questions: list[Question],
    pause: float = 0.0,
    k: int = K,
    **search_options,
) -> list[Result]:
    """pause: sorular arası bekleme (sn). Sağlayıcının dakikalık istek sınırına takılmamak için."""
    results = []
    for i, q in enumerate(questions):
        if i and pause:
            time.sleep(pause)
        results.append(evaluate_one(conn, llm, q, k=k, **search_options))
    return results
