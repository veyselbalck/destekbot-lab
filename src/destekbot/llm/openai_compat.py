"""OpenAI ve Azure OpenAI aynı istemci arayüzünü kullanır; tek sınıf ikisini de kapsar."""

import openai
from openai import AzureOpenAI, OpenAI

from destekbot.llm.base import ChatResult, EmbedKind, LLMProvider, Message, Usage
from destekbot.llm.errors import (
    LLMError,
    LLMQuotaError,
    LLMTimeoutError,
    LLMUnavailableError,
    from_status,
)


class OpenAIProvider(LLMProvider):
    def __init__(
        self,
        client: OpenAI,
        chat_model: str,
        embed_model: str,
        name: str = "openai",
        embed_dim: int = 1536,
        max_retries: int = 2,
    ):
        self.max_retries = max_retries
        self._client = client
        self._chat_model = chat_model  # Azure'da bu "deployment" adıdır
        self.embed_model = embed_model
        self.embed_dim = embed_dim
        self.name = name

    @classmethod
    def openai(
        cls,
        api_key: str,
        chat_model: str,
        embed_model: str,
        embed_dim: int = 1536,
        timeout: float = 30.0,
        max_retries: int = 2,
    ) -> "OpenAIProvider":
        if not api_key:
            raise ValueError("OPENAI_API_KEY boş. .env dosyasına anahtarı ekle.")
        # SDK'nın kendi yeniden denemesi kapalı (max_retries=0): tekrar denemeyi biz yönetiriz.
        client = OpenAI(api_key=api_key, timeout=timeout, max_retries=0)
        return cls(client, chat_model, embed_model, "openai", embed_dim, max_retries)

    @classmethod
    def azure(
        cls,
        api_key: str,
        endpoint: str,
        api_version: str,
        chat_deployment: str,
        embed_deployment: str,
        embed_dim: int = 1536,
        timeout: float = 30.0,
        max_retries: int = 2,
    ) -> "OpenAIProvider":
        if not (api_key and endpoint and chat_deployment):
            raise ValueError("Azure için AZURE_OPENAI_API_KEY/ENDPOINT/CHAT_DEPLOYMENT gerekli.")
        client = AzureOpenAI(
            api_key=api_key,
            azure_endpoint=endpoint,
            api_version=api_version,
            timeout=timeout,
            max_retries=0,
        )
        return cls(client, chat_deployment, embed_deployment, "azure", embed_dim, max_retries)

    def _chat(self, messages: list[Message], temperature: float) -> ChatResult:
        resp = self._client.chat.completions.create(
            model=self._chat_model,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            temperature=temperature,
        )
        u = resp.usage
        usage = Usage(
            input_tokens=u.prompt_tokens if u else 0,
            output_tokens=u.completion_tokens if u else 0,
        )
        return ChatResult(
            text=resp.choices[0].message.content or "", usage=usage, model=self._chat_model
        )

    def _embed_batch(self, texts: list[str], kind: EmbedKind) -> list[list[float]]:
        # OpenAI embedding modellerinde soru/belge ayrımı yok, kind kullanılmaz.
        # `dimensions` yalnızca text-embedding-3 ailesinde geçerlidir (ada-002 desteklemez).
        resp = self._client.embeddings.create(
            model=self.embed_model, input=texts, dimensions=self.embed_dim
        )
        return [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]

    def _translate(self, exc: Exception) -> LLMError | None:
        # Sıra önemli: APITimeoutError, APIConnectionError'ın alt sınıfıdır.
        if isinstance(exc, openai.APITimeoutError):
            return LLMTimeoutError(f"{self.name} zaman aşımı: {exc}")
        if isinstance(exc, openai.APIConnectionError):
            return LLMUnavailableError(f"{self.name} bağlantı hatası: {exc}")
        if isinstance(exc, openai.APIStatusError):
            # OpenAI kredi bitince de 429 döner ("insufficient_quota"); bekleyince geçmez,
            # bu yüzden hız sınırı (geçici) değil kredi (kalıcı) hatasıdır.
            if exc.status_code == 429 and exc.code == "insufficient_quota":
                return LLMQuotaError(f"{self.name} kredi/kota bitti: {exc.message}", status=429)
            return from_status(exc.status_code, exc.message)
        return None
