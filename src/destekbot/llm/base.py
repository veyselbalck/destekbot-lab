"""Sağlayıcıdan bağımsız LLM arayüzü.

Uygulamanın geri kalanı (RAG, ajan, değerlendirme) yalnızca bu arayüzü bilir.
Gemini ↔ OpenAI ↔ Azure değişimi tek ayardır (LLM_PROVIDER), kod değişmez.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal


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

    @abstractmethod
    def chat(self, messages: list[Message], *, temperature: float = 0.0) -> ChatResult:
        """Mesajları gönder, cevabı ve token kullanımını döndür."""

    @abstractmethod
    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Tek bir toplu istek: en fazla embed_batch_size metin."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Her metin için bir vektör döndür. Sıra korunur; büyük listeler parçalara bölünür."""
        vectors: list[list[float]] = []
        for i in range(0, len(texts), self.embed_batch_size):
            vectors.extend(self._embed_batch(texts[i : i + self.embed_batch_size]))
        return vectors
