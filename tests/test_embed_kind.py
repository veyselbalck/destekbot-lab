"""Embedding'e metnin soru mu belge mi olduğu söylenir (Gemini task_type)."""

import pytest

from destekbot.llm.gemini import GeminiProvider
from destekbot.rag.retriever import search
from fakes import FakeLLM


def _gemini_config(model, **embed_args):
    """Sağlayıcının SDK'ya gönderdiği ayarı yakalar (ağ yok)."""
    sent = {}

    class Models:
        def embed_content(self, *, model, contents, config):
            sent["config"] = config
            vector = type("E", (), {"values": [1.0, 0.0]})()
            return type("R", (), {"embeddings": [vector] * len(contents)})()

    provider = GeminiProvider("x", "m", model, embed_dim=2)
    provider._client = type("C", (), {"models": Models()})()
    provider.embed(["metin"], **embed_args)
    return sent["config"]


def test_gemini_marks_documents_and_queries():
    assert _gemini_config("gemini-embedding-001").task_type == "RETRIEVAL_DOCUMENT"
    assert _gemini_config("gemini-embedding-001", kind="query").task_type == "RETRIEVAL_QUERY"


@pytest.mark.parametrize("kind", ["document", "query"])
def test_gemini_embedding_2_gets_no_task_type(kind):
    # gemini-embedding-2 task_type kabul etmez; model adı .env'den değişebilir
    assert _gemini_config("gemini-embedding-2", kind=kind).task_type is None


def test_search_embeds_the_question_as_a_query():
    llm = FakeLLM()
    conn = type("Conn", (), {"execute": lambda *a: type("Cur", (), {"fetchall": lambda _: []})()})()
    search(conn, llm, "soru")
    assert llm.kinds == ["query"]
