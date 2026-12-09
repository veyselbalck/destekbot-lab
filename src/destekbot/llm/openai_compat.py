"""OpenAI ve Azure OpenAI aynı istemci arayüzünü kullanır; tek sınıf ikisini de kapsar."""

from openai import AzureOpenAI, OpenAI

from destekbot.llm.base import ChatResult, LLMProvider, Message, Usage


class OpenAIProvider(LLMProvider):
    def __init__(
        self,
        client: OpenAI,
        chat_model: str,
        embed_model: str,
        name: str = "openai",
        embed_dim: int = 1536,
    ):
        self._client = client
        self._chat_model = chat_model  # Azure'da bu "deployment" adıdır
        self.embed_model = embed_model
        self.embed_dim = embed_dim
        self.name = name

    @classmethod
    def openai(
        cls, api_key: str, chat_model: str, embed_model: str, embed_dim: int = 1536
    ) -> "OpenAIProvider":
        if not api_key:
            raise ValueError("OPENAI_API_KEY boş. .env dosyasına anahtarı ekle.")
        return cls(OpenAI(api_key=api_key), chat_model, embed_model, "openai", embed_dim)

    @classmethod
    def azure(
        cls,
        api_key: str,
        endpoint: str,
        api_version: str,
        chat_deployment: str,
        embed_deployment: str,
        embed_dim: int = 1536,
    ) -> "OpenAIProvider":
        if not (api_key and endpoint and chat_deployment):
            raise ValueError("Azure için AZURE_OPENAI_API_KEY/ENDPOINT/CHAT_DEPLOYMENT gerekli.")
        client = AzureOpenAI(api_key=api_key, azure_endpoint=endpoint, api_version=api_version)
        return cls(client, chat_deployment, embed_deployment, "azure", embed_dim)

    def chat(self, messages: list[Message], *, temperature: float = 0.0) -> ChatResult:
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

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        # `dimensions` yalnızca text-embedding-3 ailesinde geçerlidir (ada-002 desteklemez).
        resp = self._client.embeddings.create(
            model=self.embed_model, input=texts, dimensions=self.embed_dim
        )
        return [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]
