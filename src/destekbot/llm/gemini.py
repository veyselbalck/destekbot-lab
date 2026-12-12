import math

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from destekbot.llm.base import ChatResult, EmbedKind, LLMProvider, Message, Usage
from destekbot.llm.errors import LLMError, LLMTimeoutError, LLMUnavailableError, from_status

FULL_DIM = 3072  # gemini-embedding-001'in doğal boyutu
TASK_TYPES = {"document": "RETRIEVAL_DOCUMENT", "query": "RETRIEVAL_QUERY"}


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(
        self,
        api_key: str,
        chat_model: str,
        embed_model: str,
        embed_dim: int = 1536,
        timeout: float = 30.0,
        max_retries: int = 2,
    ):
        if not api_key:
            raise ValueError("GEMINI_API_KEY boş. .env dosyasına anahtarı ekle.")
        # Gemini SDK zaman aşımını milisaniye ister; yeniden denemeyi biz yönetiriz (base._call).
        self._client = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=int(timeout * 1000))
        )
        self.max_retries = max_retries
        self._chat_model = chat_model
        self.embed_model = embed_model
        self.embed_dim = embed_dim

    def _chat(self, messages: list[Message], temperature: float) -> ChatResult:
        # Gemini'de system mesajı ayrı alandır; user/assistant ise "user"/"model" rolleridir.
        system = "\n".join(m.content for m in messages if m.role == "system") or None
        contents = [
            types.Content(
                role="model" if m.role == "assistant" else "user",
                parts=[types.Part(text=m.content)],
            )
            for m in messages
            if m.role != "system"
        ]
        resp = self._client.models.generate_content(
            model=self._chat_model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system, temperature=temperature
            ),
        )
        meta = resp.usage_metadata
        usage = Usage(
            input_tokens=(meta.prompt_token_count or 0) if meta else 0,
            output_tokens=(meta.candidates_token_count or 0) if meta else 0,
        )
        return ChatResult(text=resp.text or "", usage=usage, model=self._chat_model)

    def _task_type(self, kind: EmbedKind) -> str | None:
        # task_type'ı yalnızca gemini-embedding-001 kabul eder; yeni modeller metin öneki ister.
        return TASK_TYPES[kind] if "embedding-001" in self.embed_model else None

    @property
    def document_task(self) -> str:
        return self._task_type("document") or ""

    def _embed_batch(self, texts: list[str], kind: EmbedKind) -> list[list[float]]:
        resp = self._client.models.embed_content(
            model=self.embed_model,
            contents=texts,
            config=types.EmbedContentConfig(
                output_dimensionality=self.embed_dim, task_type=self._task_type(kind)
            ),
        )
        vectors = [list(e.values) for e in resp.embeddings]
        # Kısaltılmış vektörler birim uzunlukta gelmez; kosinüs araması için normalize ederiz.
        if self.embed_dim != FULL_DIM:
            vectors = [_normalize(v) for v in vectors]
        return vectors

    def _translate(self, exc: Exception) -> LLMError | None:
        if isinstance(exc, genai_errors.APIError):
            return from_status(exc.code, getattr(exc, "message", None) or str(exc))
        # Ağ düzeyi hatalar SDK'nın altındaki HTTP kütüphanesinden gelir; sınıf adına bakarız.
        name = type(exc).__name__
        if "Timeout" in name:
            return LLMTimeoutError(f"Gemini zaman aşımı: {exc}")
        if "Connect" in name or "Network" in name:
            return LLMUnavailableError(f"Gemini bağlantı hatası: {exc}")
        return None
