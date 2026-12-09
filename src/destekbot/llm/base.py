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

    @abstractmethod
    def chat(self, messages: list[Message], *, temperature: float = 0.0) -> ChatResult:
        """Mesajları gönder, cevabı ve token kullanımını döndür."""

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Her metin için bir vektör (embedding) döndür. Sıra korunur."""
