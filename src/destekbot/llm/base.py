"""Sağlayıcıdan bağımsız LLM arayüzü.

Uygulamanın geri kalanı (RAG, ajan, değerlendirme) yalnızca bu arayüzü bilir.
Gemini ↔ OpenAI ↔ Azure değişimi tek ayardır (LLM_PROVIDER), kod değişmez.
"""

import logging
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, TypeVar

from destekbot.llm.errors import LLMError

log = logging.getLogger(__name__)
T = TypeVar("T")
EmbedKind = Literal["document", "query"]  # aranacak metin mi, arayan soru mu


@dataclass(frozen=True)
class Message:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class Usage:
    """Token sayıları: AI-10'daki maliyet takibinin ham verisi."""

    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class ChatResult:
    text: str
    usage: Usage
    model: str


class LLMProvider(ABC):
    name: str
    embed_model: str
    embed_dim: int
    embed_batch_size: int = 50  # sağlayıcılar tek istekte sınırlı sayıda metin kabul eder
    document_task: str = ""  # belge vektörü hangi görev türüyle üretiliyor (değişirse yeniden yükle)
    max_retries: int = 2  # ilk denemeden sonra en fazla kaç kez tekrar
    retry_base_delay: float = 1.0  # saniye; her denemede ikiye katlanır (1s, 2s, ...)
    max_total_seconds: float = 60.0  # bir çağrının (tüm denemeler + beklemeler) toplam süre sınırı
    attempt_timeout: float = 30.0  # tek denemenin en kötü süresi (sağlayıcının zaman aşımı)

    @abstractmethod
    def _chat(self, messages: list[Message], temperature: float) -> ChatResult:
        """Sağlayıcıya tek bir sohbet isteği. Hata çevirme/yeniden deneme burada değil."""

    @abstractmethod
    def _translate(self, exc: Exception) -> LLMError | None:
        """Sağlayıcının kendi hatasını ortak LLMError'a çevir; tanımıyorsan None döndür."""

    def _sleep(self, seconds: float) -> None:  # testlerde ezilir, gerçek bekleme olmasın
        time.sleep(seconds)

    def _now(self) -> float:  # testlerde ezilir (sahte saat)
        return time.monotonic()

    def _call(self, fn: Callable[[], T]) -> T:
        """İsteği çalıştırır: hatayı ortak türe çevirir, geçici hatada bekleyip tekrar dener.

        Toplam süre sınırı: her deneme kendi zaman aşımına sahip, ama 3 deneme + beklemeler
        kullanıcıyı dakikalarca bekletebilir. Yeni deneme yalnızca EN KÖTÜ durumda da (bekleme +
        deneme zaman aşımı sonuna kadar sürse) sınırı aşmayacaksa yapılır; yani sınır garantidir.
        """
        started = self._now()
        attempt = 0
        while True:
            try:
                return fn()
            except LLMError:
                raise
            except Exception as exc:
                err = self._translate(exc)
                if err is None:
                    raise  # tanımadığımız hata: programlama hatası olabilir, gizleme
                if not err.retryable or attempt >= self.max_retries:
                    raise err from exc
                delay = self.retry_base_delay * (2**attempt)
                if self._now() - started + delay + self.attempt_timeout >= self.max_total_seconds:
                    raise err from exc  # yeni denemeye süre bütçesi yetmez
                attempt += 1
                log.warning(
                    "%s geçici hata (%s), %.1fs sonra yeniden deneniyor (%d/%d)",
                    self.name, type(err).__name__, delay, attempt, self.max_retries,
                )
                self._sleep(delay)

    def chat(self, messages: list[Message], *, temperature: float = 0.0) -> ChatResult:
        """Mesajları gönder, cevabı ve token kullanımını döndür."""
        return self._call(lambda: self._chat(messages, temperature))

    @abstractmethod
    def _embed_batch(self, texts: list[str], kind: EmbedKind) -> list[list[float]]:
        """Tek bir toplu istek: en fazla embed_batch_size metin."""

    def embed(self, texts: list[str], *, kind: EmbedKind = "document") -> list[list[float]]:
        """Her metin için bir vektör döndür. Sıra korunur; büyük listeler parçalara bölünür.

        kind: soru aratılırken "query" verilir. Bazı modeller ikisini farklı gömer.
        """
        vectors: list[list[float]] = []
        for i in range(0, len(texts), self.embed_batch_size):
            batch = texts[i : i + self.embed_batch_size]
            vectors.extend(self._call(lambda b=batch: self._embed_batch(b, kind)))
        return vectors
