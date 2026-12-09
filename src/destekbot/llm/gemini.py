from google import genai
from google.genai import types

from destekbot.llm.base import ChatResult, LLMProvider, Message, Usage


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str, chat_model: str, embed_model: str):
        if not api_key:
            raise ValueError("GEMINI_API_KEY boş. .env dosyasına anahtarı ekle.")
        self._client = genai.Client(api_key=api_key)
        self._chat_model = chat_model
        self._embed_model = embed_model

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

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        resp = self._client.models.embed_content(model=self._embed_model, contents=texts)
        return [list(e.values) for e in resp.embeddings]
