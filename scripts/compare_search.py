"""Yalnızca ARAMAYI ölçer: vektör, BM25 ve hibrit aynı sorularda yan yana. Cevap ürettirmez.

Önce:      docker compose up -d
Çalıştır:  python scripts/compare_search.py
Yeniden sıralamayla:  python scripts/compare_search.py --rerank 20,10,5  (pip install -e .[rerank])
  "rr20" sütunu: vektör aramanın ilk 20 adayı cross-encoder ile yeniden puanlanır.
Her soru için tek embedding çağrısı yapılır (üç mod aynı vektörü kullanır).
"""

import argparse
import sys
import time
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from destekbot.config import Settings
from destekbot.eval.runner import K, Result, load_questions, rank_of, summarize
from destekbot.llm import get_provider
from destekbot.rag.reranker import CrossEncoderReranker
from destekbot.rag.retriever import MODES, search

QUESTIONS = Path(__file__).resolve().parent.parent / "data" / "eval" / "questions.json"
PAUSE_SECONDS = 0.7  # Gemini ücretsiz katman: dakikada 100 embedding isteği


class CachedEmbed:
    """search() yalnızca embed() kullanır; aynı soruyu ikinci kez sağlayıcıya göndermez."""

    def __init__(self, llm):
        self.llm = llm
        self.cache: dict[str, list[float]] = {}

    def embed(self, texts: list[str], *, kind: str) -> list[list[float]]:
        for t in texts:
            if t not in self.cache:
                time.sleep(PAUSE_SECONDS)
                self.cache[t] = self.llm.embed([t], kind=kind)[0]
        return [self.cache[t] for t in texts]


class TimedReranker:
    """Yeniden sıralamanın soru başına ne kadar süre eklediğini ölçer."""

    def __init__(self, inner):
        self.inner = inner
        self.seconds: list[float] = []

    def score(self, question, texts):
        start = time.perf_counter()
        scores = self.inner.score(question, texts)
        self.seconds.append(time.perf_counter() - start)
        return scores


def print_rerank_verdict(
    name: str, before: list[Result], after: list[Result], seconds: list[float]
) -> None:
    """Vektöre göre kaç soru yükseldi, kaç soru düştü. İlk K dışı, en kötü sıra sayılır."""
    def pos(r: Result) -> int:
        return r.rank or K + 1

    better = [a.question.id for b, a in zip(before, after) if pos(a) < pos(b)]
    worse = [a.question.id for b, a in zip(before, after) if pos(a) > pos(b)]
    lost = [a.question.id for b, a in zip(before, after) if b.rank and not a.rank]
    print(f"\n{name} / vektör: {len(better)} yükseldi {better}, {len(worse)} düştü {worse}")
    print(f"ilk {K} dışına düşen: {lost}")
    print(f"soru başına ek süre: ortalama {sum(seconds) / len(seconds):.2f} sn, "
          f"en uzun {max(seconds):.2f} sn")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--rerank", help="aday sayıları, virgülle (örn. 20,10,5): vektör + cross-encoder")
    args = ap.parse_args()
    settings = Settings()
    llm = CachedEmbed(get_provider(settings))
    questions = [q for q in load_questions(QUESTIONS) if q.doc]  # cevapsızlarda aranacak yer yok

    runs = {m: {"mode": m} for m in MODES}
    timed: dict[str, TimedReranker] = {}
    if args.rerank:
        model = CrossEncoderReranker.load(settings.rerank_model, settings.rerank_cache_dir or None)
        counts = [int(x) for x in args.rerank.split(",")]
        if min(counts) < K:
            ap.error(f"--rerank aday sayısı en az {K} olmalı")
        for n in counts:
            name = f"rr{n}"
            timed[name] = TimedReranker(model)
            runs[name] = {"mode": "vector", "reranker": timed[name], "candidates": n}
    results: dict[str, list[Result]] = {m: [] for m in runs}
    with psycopg.connect(settings.database_url) as conn:
        register_vector(conn)
        for q in questions:
            for mode, options in runs.items():
                hits = search(conn, llm, q.question, k=K, roles=q.roles, **options)
                results[mode].append(Result(q, rank=rank_of(q, hits)))

    print(f"Doğru bölümün sırası ('-' = ilk {K} içinde yok)\n")
    print(f"{'id':<5}" + "".join(f"{m:<9}" for m in runs) + "soru")
    for i, q in enumerate(questions):
        ranks = "".join(f"{results[m][i].rank or '-':<9}" for m in runs)
        print(f"{q.id:<5}{ranks}{q.question}")

    # "tam kelime" soruları (form kodu, kısaltma, özel ad) sonradan eklendi: ayrı da gösterilir
    groups = {
        "önceki sorular": [i for i, q in enumerate(questions) if q.category != "tam-kelime"],
        "tam kelime": [i for i, q in enumerate(questions) if q.category == "tam-kelime"],
        "hepsi": list(range(len(questions))),
    }
    for name, indexes in groups.items():
        print(f"\n{name} ({len(indexes)} soru)\n{'mod':<9}{'hit@1':<8}{'hit@3':<8}{'hit@5':<8}MRR")
        for mode in runs:
            s = summarize([results[mode][i] for i in indexes])
            print(f"{mode:<9}{s['hit@1']:<8.1%}{s['hit@3']:<8.1%}{s['hit@5']:<8.1%}{s['mrr']:.3f}")

    for name, reranker in timed.items():
        print_rerank_verdict(name, results["vector"], results[name], reranker.seconds)


if __name__ == "__main__":
    main()
