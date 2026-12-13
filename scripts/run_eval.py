"""Değerlendirme setini çalıştırır, özet tablo ve ayrıntılı rapor üretir.

Önce:      docker compose up -d   (ve belgeler yüklenmiş olmalı: python scripts/ingest.py)
Çalıştır:  python scripts/run_eval.py
Kararsızlık ölçümü:  python scripts/run_eval.py --only q09,q18 --repeat 5
           (aynı soru birkaç kez sorulur; model her seferinde aynı cevabı vermeyebilir)
Modele giden parça sayısı ve yeniden sıralama:  python scripts/run_eval.py --k 3 --rerank 5
           (--rerank 5: vektörün ilk 5 adayı yeniden puanlanır, en iyi k tanesi modele gider)
Rapor:     eval-reports/<zaman>.json (git'e girmez)
"""

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from destekbot.config import Settings
from destekbot.eval.runner import K, evaluate, load_questions, summarize
from destekbot.llm import get_provider
from destekbot.rag.reranker import CrossEncoderReranker

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "data" / "eval" / "questions.json"
REPORTS = ROOT / "eval-reports"
PAUSE_SECONDS = 6.0  # sorular arası bekleme: Gemini dakikalık istek sınırına takılmamak için


def pct(x: float) -> str:
    return f"{x * 100:5.1f}%"


def print_repeat_summary(results, repeat: int) -> None:
    """Her soru için kaç denemede doğru çıktı; ölçülemeyen (hatalı) denemeler ayrı yazılır."""
    by_id: dict[str, list] = {}
    for r in results:
        by_id.setdefault(r.question.id, []).append(r)
    for qid, rs in by_id.items():
        ok = sum(1 for r in rs if r.answer_ok)
        err = sum(1 for r in rs if r.error)
        print(f"{qid}: {ok}/{len(rs) - err} doğru" + (f" ({err} hata, sayılmadı)" if err else ""))
        for r in rs:
            if not r.error and not r.answer_ok:
                print(f"    ✗ {r.answer[:150]!r}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="virgülle ayrılmış soru kimlikleri, örn. q09,q18")
    ap.add_argument("--repeat", type=int, default=1, help="her soruyu kaç kez sor")
    ap.add_argument("--k", type=int, default=K, help="modele giden parça sayısı")
    ap.add_argument("--rerank", type=int, help="yeniden sıralanacak aday sayısı (verilmezse kapalı)")
    args = ap.parse_args()
    if args.k < 1 or (args.rerank is not None and args.rerank < K):
        ap.error(f"--k en az 1, --rerank en az {K} olmalı (arama derinliği {K})")

    settings = Settings()
    llm = get_provider(settings)
    questions = load_questions(QUESTIONS)
    if args.only:
        wanted = set(args.only.split(","))
        questions = [q for q in questions if q.id in wanted]
    questions = [q for q in questions for _ in range(args.repeat)]  # q09,q09,q09,q18,q18,...

    options = {}
    if args.rerank:
        options["reranker"] = CrossEncoderReranker.load(
            settings.rerank_model, settings.rerank_cache_dir or None
        )
        options["candidates"] = args.rerank

    with psycopg.connect(settings.database_url) as conn:
        register_vector(conn)
        results = evaluate(conn, llm, questions, pause=PAUSE_SECONDS, k=args.k, **options)

    if args.repeat > 1:
        print_repeat_summary(results, args.repeat)
        return

    print(f"{'id':<5}{'tür':<13}{'sıra':<6}{'bilgi':<7}{'kaynak':<8}{'sonuç':<7}soru")
    for r in results:
        q = r.question
        if r.error:
            line = f"{q.id:<5}{q.category:<13}HATA: {r.error}"
        elif r.answerable:
            line = (
                f"{q.id:<5}{q.category:<13}{r.rank or '-':<6}"
                f"{'✓' if r.fact_ok else '✗':<7}{'✓' if r.cited_ok else '✗':<8}"
                f"{'✓' if r.answer_ok else '✗':<7}{q.question}"
            )
        else:
            line = (
                f"{q.id:<5}{q.category:<13}{'':<6}{'':<7}{'':<8}"
                f"{'✓' if r.answer_ok else '✗':<7}{q.question}"
            )
        print(line)

    s = summarize(results)
    s["config"] = {"k": args.k, "rerank_candidates": args.rerank}
    print(f"\nAyar: modele {args.k} parça, yeniden sıralama "
          f"{f'{args.rerank} aday' if args.rerank else 'kapalı'}")
    print(f"\nModel: {llm.name} / {getattr(llm, '_chat_model', '?')} | Soru: {s['questions']} "
          f"(cevaplanabilir {s['answerable']}, cevapsız {s['unanswerable']})")
    print(f"Arama   hit@1 {pct(s['hit@1'])} | hit@3 {pct(s['hit@3'])} | hit@5 {pct(s['hit@5'])} "
          f"| MRR {s['mrr']:.3f}")
    print(f"Cevap   bilgi {pct(s['fact_ok'])} | kaynak {pct(s['cited_ok'])} "
          f"| cevapsızda 'bulamadım' {pct(s['refusal_ok'])}")
    print(f"Toplam doğru cevap: {pct(s['answer_ok'])} | hata: {s['errors']} "
          f"| token: {s['input_tokens']} giriş, {s['output_tokens']} çıkış")

    if s["errors"]:
        print(f"\n⚠ {s['errors']} soru hata verdi: bu ölçüm GÜVENİLMEZ, tekrar çalıştır.")

    REPORTS.mkdir(exist_ok=True)
    out = REPORTS / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    payload = {"summary": s, "results": [asdict(r) for r in results]}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Rapor: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
