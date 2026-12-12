"""Ağsız testler: hata çevirme ve yeniden deneme. Sahte sağlayıcı istenen hatayı fırlatır."""

import pytest
from google.genai import errors as genai_errors

from destekbot.llm import (
    LLMAuthError,
    LLMBadRequestError,
    LLMModelNotFoundError,
    LLMQuotaError,
    LLMRateLimitError,
    LLMTimeoutError,
    LLMUnavailableError,
    Message,
)
from destekbot.llm.errors import from_status
from destekbot.llm.gemini import GeminiProvider
from tests.fakes import FakeLLM


class Boom(Exception):
    """Sağlayıcının kendi hatasını taklit eder."""


class FlakyLLM(FakeLLM):
    """İlk `fail_times` çağrıda `error` fırlatır, sonra başarılı olur."""

    def __init__(self, error: Exception, fail_times: int):
        super().__init__()
        self.error = error
        self.fail_times = fail_times
        self.calls = 0
        self.sleeps: list[float] = []

    def _chat(self, messages, temperature):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise self.error
        return super()._chat(messages, temperature)

    def _translate(self, exc):
        return LLMUnavailableError("geçici") if isinstance(exc, Boom) else None

    def _sleep(self, seconds):
        self.sleeps.append(seconds)  # gerçekten bekleme


MSG = [Message("user", "merhaba")]


@pytest.mark.parametrize(
    "status,expected",
    [
        (400, LLMBadRequestError),
        (401, LLMAuthError),
        (403, LLMAuthError),
        (402, LLMQuotaError),
        (404, LLMModelNotFoundError),
        (429, LLMRateLimitError),
        (504, LLMTimeoutError),
        (500, LLMUnavailableError),
        (503, LLMUnavailableError),
    ],
)
def test_durum_kodu_dogru_hataya_cevrilir(status, expected):
    assert type(from_status(status, "x")) is expected


def test_gecici_hata_tekrar_denenir_ve_basarili_olur():
    llm = FlakyLLM(Boom(), fail_times=2)
    assert llm.chat(MSG).model == "fake"
    assert llm.calls == 3
    assert llm.sleeps == [1.0, 2.0]  # üstel bekleme


def test_deneme_hakki_bitince_ortak_hata_firlar():
    llm = FlakyLLM(Boom(), fail_times=99)
    with pytest.raises(LLMUnavailableError):
        llm.chat(MSG)
    assert llm.calls == 3  # ilk deneme + 2 tekrar


def test_kalici_hata_tekrar_denenmez():
    class Kalici(FlakyLLM):
        def _translate(self, exc):
            return LLMQuotaError("kredi bitti", status=402)

    llm = Kalici(Boom(), fail_times=99)
    with pytest.raises(LLMQuotaError):
        llm.chat(MSG)
    assert llm.calls == 1 and llm.sleeps == []


def test_taninmayan_hata_oldugu_gibi_yukselir():
    llm = FlakyLLM(ValueError("kod hatası"), fail_times=99)
    with pytest.raises(ValueError):
        llm.chat(MSG)
    assert llm.calls == 1


def test_embed_de_ayni_korumayi_kullanir():
    class FlakyEmbed(FakeLLM):
        calls = 0

        def _embed_batch(self, texts, kind):
            self.calls += 1
            if self.calls == 1:
                raise Boom()
            return super()._embed_batch(texts, kind)

        def _translate(self, exc):
            return LLMRateLimitError("429", status=429)

        def _sleep(self, seconds):
            pass

    llm = FlakyEmbed()
    assert len(llm.embed(["a", "b"])) == 2
    assert llm.calls == 2


def test_gemini_402_kredi_hatasina_cevrilir():
    p = GeminiProvider("x", "m", "e")
    exc = genai_errors.ClientError(402, {"error": {"message": "prepayment credits are depleted"}})
    err = p._translate(exc)
    assert isinstance(err, LLMQuotaError) and err.status == 402


def test_gemini_ag_hatasi_zaman_asimina_cevrilir():
    class ReadTimeout(Exception):
        pass

    assert isinstance(GeminiProvider("x", "m", "e")._translate(ReadTimeout()), LLMTimeoutError)


def test_openai_hatalari_ortak_turlere_cevrilir():
    import httpx2
    import openai

    from destekbot.llm.openai_compat import OpenAIProvider

    p = OpenAIProvider.openai("x", "m", "e")
    req = httpx2.Request("POST", "https://api.openai.com/v1/chat/completions")

    assert isinstance(p._translate(openai.APITimeoutError(request=req)), LLMTimeoutError)
    assert isinstance(
        p._translate(openai.APIConnectionError(request=req)), LLMUnavailableError
    )
    resp = httpx2.Response(429, request=req)
    rate = p._translate(openai.RateLimitError("çok hızlı", response=resp, body=None))
    assert isinstance(rate, LLMRateLimitError) and rate.status == 429


def test_openai_429_kredi_bitti_ise_kalici_kota_hatasidir():
    import httpx2
    import openai

    from destekbot.llm.openai_compat import OpenAIProvider

    p = OpenAIProvider.openai("x", "m", "e")
    req = httpx2.Request("POST", "https://api.openai.com/v1/chat/completions")
    resp = httpx2.Response(429, request=req)
    body = {"code": "insufficient_quota", "message": "You exceeded your current quota"}
    err = p._translate(openai.RateLimitError("kota", response=resp, body=body))
    assert isinstance(err, LLMQuotaError)
    assert not err.retryable  # boşuna tekrar denenmez


class SlowFlakyLLM(FlakyLLM):
    """Her deneme `attempt_seconds` sürer (sahte saat): toplam süre sınırını sınamak için."""

    def __init__(self, attempt_seconds: float):
        super().__init__(Boom(), fail_times=99)
        self.attempt_seconds = attempt_seconds
        self.clock = 0.0

    def _now(self):
        return self.clock

    def _chat(self, messages, temperature):
        self.clock += self.attempt_seconds
        return super()._chat(messages, temperature)

    def _sleep(self, seconds):
        self.clock += seconds
        super()._sleep(seconds)


def test_toplam_sure_siniri_asilacaksa_tekrar_denenmez():
    llm = SlowFlakyLLM(attempt_seconds=30.0)
    llm.max_total_seconds = 60.0
    llm.attempt_timeout = 30.0
    with pytest.raises(LLMUnavailableError):
        llm.chat(MSG)
    # 1. deneme 30s sürdü; bir tane daha (1s bekleme + en fazla 30s deneme) 61s'yi bulur: denenmez
    assert llm.calls == 1


@pytest.mark.parametrize("attempt_seconds", [0.0, 5.0, 20.0, 29.0, 29.9, 30.0])
def test_toplam_sure_hicbir_durumda_siniri_asmaz(attempt_seconds):
    llm = SlowFlakyLLM(attempt_seconds=attempt_seconds)
    llm.max_total_seconds = 60.0
    llm.attempt_timeout = 30.0  # bir deneme en fazla bu kadar sürebilir
    with pytest.raises(LLMUnavailableError):
        llm.chat(MSG)
    assert llm.clock <= 60.0


def test_sure_siniri_hizli_denemeleri_etkilemez():
    llm = SlowFlakyLLM(attempt_seconds=0.1)
    llm.max_total_seconds = 60.0
    with pytest.raises(LLMUnavailableError):
        llm.chat(MSG)
    assert llm.calls == 3  # normal tekrar hakkı kullanıldı
