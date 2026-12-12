"""Yalnızca ARAMAYI ölçer: vektör, BM25 ve hibrit aynı sorularda yan yana. Cevap ürettirmez.

Önce:      docker compose up -d
Çalıştır:  python scripts/compare_search.py
Her soru için tek embedding çağrısı yapılır (üç mod aynı vektörü kullanır).
"""

import sys
import time
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from destekbot.config import Settings
from destekbot.eval.runner import K, Result, load_questions, rank_of, summarize
from destekbot.llm import get_provider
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


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    settings = Settings()
    llm = CachedEmbed(get_provider(settings))
    questions = [q for q in load_questions(QUESTIONS) if q.doc]  # cevapsızlarda aranacak yer yok

    results: dict[str, list[Result]] = {m: [] for m in MODES}
    with psycopg.connect(settings.database_url) as conn:
        register_vector(conn)
        for q in questions:
            for mode in MODES:
                hits = search(conn, llm, q.question, k=K, roles=q.roles, mode=mode)
                results[mode].append(Result(q, rank=rank_of(q, hits)))

    print(f"Doğru bölümün sırası ('-' = ilk {K} içinde yok)\n")
    print(f"{'id':<5}" + "".join(f"{m:<9}" for m in MODES) + "soru")
    for i, q in enumerate(questions):
        ranks = "".join(f"{results[m][i].rank or '-':<9}" for m in MODES)
        print(f"{q.id:<5}{ranks}{q.question}")

    # "tam kelime" soruları (form kodu, kısaltma, özel ad) sonradan eklendi: ayrı da gösterilir
    groups = {
        "önceki sorular": [i for i, q in enumerate(questions) if q.category != "tam-kelime"],
        "tam kelime": [i for i, q in enumerate(questions) if q.category == "tam-kelime"],
        "hepsi": list(range(len(questions))),
    }
    for name, indexes in groups.items():
        print(f"\n{name} ({len(indexes)} soru)\n{'mod':<9}{'hit@1':<8}{'hit@3':<8}{'hit@5':<8}MRR")
        for mode in MODES:
            s = summarize([results[mode][i] for i in indexes])
            print(f"{mode:<9}{s['hit@1']:<8.1%}{s['hit@3']:<8.1%}{s['hit@5']:<8.1%}{s['mrr']:.3f}")


if __name__ == "__main__":
    main()
