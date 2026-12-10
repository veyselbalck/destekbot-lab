"""Testlerde gerçek LLM yerine kullanılan sahte sağlayıcı: ağ yok, para yok, sonuç hep aynı."""

import hashlib

from destekbot.llm.base import ChatResult, LLMProvider, Message, Usage


class FakeLLM(LLMProvider):
    name = "fake"
    embed_model = "fake-embed"

    def __init__(self, dim: int = 1536, batch_size: int = 50):
        self.embed_dim = dim
        self.embed_batch_size = batch_size
        self.batch_sizes: list[int] = []  # her toplu isteğin boyutu

    def _chat(self, messages: list[Message], temperature: float) -> ChatResult:
        return ChatResult(text="", usage=Usage(), model="fake")

    def _translate(self, exc: Exception):
        return None

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        self.batch_sizes.append(len(texts))
        out = []
        for t in texts:
            digest = hashlib.sha256(t.encode("utf-8")).digest()
            out.append([(digest[i % 32] + 1) / 256 for i in range(self.embed_dim)])
        return out
