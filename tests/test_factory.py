"""Ağ kullanmayan testler: doğru sağlayıcı seçiliyor mu, eksik anahtar net hata veriyor mu."""

import pytest

from destekbot.config import Settings
from destekbot.llm import get_provider


def _settings(**kw) -> Settings:
    # _env_file=None: gerçek .env testi etkilemesin
    return Settings(_env_file=None, **kw)


def test_gemini_secilir():
    p = get_provider(_settings(llm_provider="gemini", gemini_api_key="x"))
    assert p.name == "gemini"


def test_openai_secilir():
    p = get_provider(_settings(llm_provider="openai", openai_api_key="x"))
    assert p.name == "openai"


def test_azure_secilir():
    p = get_provider(
        _settings(
            llm_provider="azure",
            azure_openai_api_key="x",
            azure_openai_endpoint="https://example.openai.azure.com",
            azure_openai_chat_deployment="chat",
        )
    )
    assert p.name == "azure"


@pytest.mark.parametrize("provider", ["gemini", "openai", "azure"])
def test_anahtar_yoksa_acik_hata(provider):
    with pytest.raises(ValueError):
        get_provider(_settings(llm_provider=provider))


def test_toplam_sure_siniri_ayardan_gelir():
    p = get_provider(_settings(llm_provider="gemini", gemini_api_key="x", llm_max_total_seconds=12, llm_timeout_seconds=5))
    assert p.max_total_seconds == 12 and p.attempt_timeout == 5
