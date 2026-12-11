"""Değerlendirme setini çalıştırır, özet tablo ve ayrıntılı rapor üretir.

Önce:      docker compose up -d   (ve belgeler yüklenmiş olmalı: python scripts/ingest.py)
Çalıştır:  python scripts/run_eval.py
Rapor:     eval-reports/<zaman>.json (git'e girmez)
"""

import json
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from destekbot.config import Settings
from destekbot.eval.runner import evaluate, load_questions, summarize
from destekbot.llm import get_provider

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "data" / "eval" / "questions.json"
REPORTS = ROOT / "eval-reports"
PAUSE_SECONDS = 6.0  # sorular arası bekleme: Gemini dakikalık istek sınırına takılmamak için


def pct(x: float) -> str:
    return f"{x * 100:5.1f}%"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    settings = Settings()
    llm = get_provider(settings)
    questions = load_questions(QUESTIONS)

    with psycopg.connect(settings.database_url) as conn:
        register_vector(conn)
        results = evaluate(conn, llm, questions, pause=PAUSE_SECONDS)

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
