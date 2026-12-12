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
        self.texts: list[str] = []  # embedding'e giden metinler
        self.kinds: list[str] = []  # her toplu isteğin türü (document / query)
        self.reply = ""  # chat() bu metni döndürür
        self.chat_calls: list[list[Message]] = []  # chat'e giden mesajlar

    def _chat(self, messages: list[Message], temperature: float) -> ChatResult:
        self.chat_calls.append(messages)
        return ChatResult(text=self.reply, usage=Usage(10, 5), model="fake")

    def _translate(self, exc: Exception):
        return None

    def _embed_batch(self, texts: list[str], kind: str = "document") -> list[list[float]]:
        self.batch_sizes.append(len(texts))
        self.kinds.append(kind)
        self.texts.extend(texts)
        out = []
        for t in texts:
            digest = hashlib.sha256(t.encode("utf-8")).digest()
            out.append([(digest[i % 32] + 1) / 256 for i in range(self.embed_dim)])
        return out
