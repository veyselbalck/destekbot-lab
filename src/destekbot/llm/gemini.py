import math

from google import genai
from google.genai import types

from destekbot.llm.base import ChatResult, LLMProvider, Message, Usage

FULL_DIM = 3072  # gemini-embedding-001'in doğal boyutu


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str, chat_model: str, embed_model: str, embed_dim: int = 1536):
        if not api_key:
            raise ValueError("GEMINI_API_KEY boş. .env dosyasına anahtarı ekle.")
        self._client = genai.Client(api_key=api_key)
        self._chat_model = chat_model
        self.embed_model = embed_model
        self.embed_dim = embed_dim

    def chat(self, messages: list[Message], *, temperature: float = 0.0) -> ChatResult:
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

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        resp = self._client.models.embed_content(
            model=self.embed_model,
            contents=texts,
            config=types.EmbedContentConfig(output_dimensionality=self.embed_dim),
        )
        vectors = [list(e.values) for e in resp.embeddings]
        # Kısaltılmış vektörler birim uzunlukta gelmez; kosinüs araması için normalize ederiz.
        if self.embed_dim != FULL_DIM:
            vectors = [_normalize(v) for v in vectors]
        return vectors
