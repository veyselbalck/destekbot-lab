"""RAG API: doğru cevap biçimi, hata kodları. Arama ve LLM sahte; veritabanı gerekmez."""

import contextlib

import psycopg
import pytest
from fastapi.testclient import TestClient

from destekbot.api import app as app_module
from destekbot.config import Settings
from destekbot.llm import LLMQuotaError, LLMRateLimitError
from destekbot.rag.retriever import Hit
from fakes import FakeLLM

HITS = [Hit("ik-izin", "Yıllık İzin Yönetmeliği", "2. İzin süreleri", "14 gün.", 0.75)]


calls: list[dict] = []  # API'nin search'e verdiği ek argümanlar


class _FakeConn(contextlib.AbstractContextManager):
    def __exit__(self, *exc):
        return None


@pytest.fixture
def llm():
    return FakeLLM()


@pytest.fixture
def client(llm, monkeypatch):
    calls.clear()

    def fake_search(conn, llm, q, **kwargs):
        calls.append(kwargs)
        return HITS

    monkeypatch.setattr(app_module, "search", fake_search)
    app = app_module.create_app(Settings(_env_file=None), llm=llm, connect=lambda: _FakeConn())
    return TestClient(app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ask_returns_answer_with_sources(client, llm):
    llm.reply = "14 gündür [1]."
    r = client.post("/ask", json={"question": "yıllık izin kaç gün"})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == "14 gündür [1]."
    assert body["sources"][0]["document_id"] == "ik-izin"
    assert body["sources"][0]["section"] == "2. İzin süreleri"


@pytest.mark.parametrize("question", ["", "ab", "x" * 501])
def test_ask_rejects_bad_question(client, question):
    assert client.post("/ask", json={"question": question}).status_code == 422


def test_transient_llm_error_is_503(client, llm, monkeypatch):
    def boom(*a, **k):
        raise LLMRateLimitError("429", status=429)

    monkeypatch.setattr(llm, "_chat", boom)
    r = client.post("/ask", json={"question": "yıllık izin kaç gün"})
    assert r.status_code == 503
    assert "LLMRateLimitError" in r.json()["detail"]


def test_permanent_llm_error_is_502(client, llm, monkeypatch):
    def boom(*a, **k):
        raise LLMQuotaError("402", status=402)

    monkeypatch.setattr(llm, "_chat", boom)
    assert client.post("/ask", json={"question": "yıllık izin kaç gün"}).status_code == 502


def test_database_down_is_503(llm):
    def no_db():
        raise psycopg.OperationalError("bağlanamadı")

    app = app_module.create_app(Settings(_env_file=None), llm=llm, connect=no_db)
    r = TestClient(app).post("/ask", json={"question": "yıllık izin kaç gün"})
    assert r.status_code == 503


def test_anonymous_request_gets_no_extra_roles(client, llm):
    # Giriş (Keycloak) gelene kadar API yalnızca "herkes" belgelerini görür: rol geçirilmemeli.
    llm.reply = "14 gündür [1]."
    client.post("/ask", json={"question": "yıllık izin kaç gün"})
    assert calls == [{}]
