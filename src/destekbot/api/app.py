"""RAG API (FastAPI).

POST /ask    {"question": "..."}  ->  cevap + kaynak listesi
GET  /health                      ->  servis ayakta mı (Kubernetes probe'u için)

Çalıştır:  uvicorn destekbot.api.app:app --reload
"""

import logging
from collections.abc import Callable

import psycopg
from fastapi import FastAPI, HTTPException
from pgvector.psycopg import register_vector
from pydantic import BaseModel, Field

from destekbot.config import Settings
from destekbot.llm import LLMError, LLMProvider, get_provider
from destekbot.rag.answer import answer
from destekbot.rag.retriever import search

log = logging.getLogger(__name__)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class SourceOut(BaseModel):
    document_id: str
    title: str
    section: str
    similarity: float


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceOut]


def _connect(settings: Settings) -> psycopg.Connection:
    conn = psycopg.connect(settings.database_url, connect_timeout=5)
    register_vector(conn)
    return conn


def create_app(
    settings: Settings | None = None,
    llm: LLMProvider | None = None,
    connect: Callable[[], psycopg.Connection] | None = None,
) -> FastAPI:
    """llm ve connect testlerde sahte olarak verilir; verilmezse ayarlardan kurulur."""
    settings = settings or Settings()
    provider = llm or get_provider(settings)
    connect = connect or (lambda: _connect(settings))

    app = FastAPI(title="Atlas Bilgi Asistanı")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/ask", response_model=AskResponse)
    def ask(req: AskRequest) -> AskResponse:
        try:
            with connect() as conn:
                hits = search(conn, provider, req.question)
            result = answer(provider, req.question, hits)
        except LLMError as exc:
            # Soru metni (kişisel veri olabilir) loga yazılmaz; yalnızca hata türü.
            log.error("LLM hatası: %s (status=%s)", type(exc).__name__, exc.status)
            code = 503 if exc.retryable else 502
            raise HTTPException(code, f"Asistan şu an cevap veremiyor ({type(exc).__name__}).")
        except psycopg.OperationalError:
            log.error("Veritabanına bağlanılamadı")
            raise HTTPException(503, "Bilgi tabanına şu an ulaşılamıyor.")
        return AskResponse(
            answer=result.text,
            sources=[SourceOut(**vars(s)) for s in result.sources],
        )

    return app


def __getattr__(name: str):
    # `uvicorn destekbot.api.app:app` için: app'i yalnızca istendiğinde kurar, import anında değil
    # (testler bu modülü içe aktarırken gerçek LLM sağlayıcısı kurulmasın).
    if name == "app":
        return create_app()
    raise AttributeError(name)
