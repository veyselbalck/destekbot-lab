from destekbot.config import Settings
from destekbot.llm.base import LLMProvider


def get_provider(settings: Settings | None = None) -> LLMProvider:
    """LLM_PROVIDER ayarına göre doğru sağlayıcıyı kurar."""
    s = settings or Settings()
    provider = _build(s)
    provider.max_total_seconds = s.llm_max_total_seconds
    provider.attempt_timeout = s.llm_timeout_seconds
    return provider


def _build(s: Settings) -> LLMProvider:

    if s.llm_provider == "gemini":
        from destekbot.llm.gemini import GeminiProvider

        return GeminiProvider(
            s.gemini_api_key,
            s.gemini_chat_model,
            s.gemini_embed_model,
            s.embed_dim,
            s.llm_timeout_seconds,
            s.llm_max_retries,
        )

    from destekbot.llm.openai_compat import OpenAIProvider

    if s.llm_provider == "openai":
        return OpenAIProvider.openai(
            s.openai_api_key,
            s.openai_chat_model,
            s.openai_embed_model,
            s.embed_dim,
            s.llm_timeout_seconds,
            s.llm_max_retries,
        )

    return OpenAIProvider.azure(
        s.azure_openai_api_key,
        s.azure_openai_endpoint,
        s.azure_openai_api_version,
        s.azure_openai_chat_deployment,
        s.azure_openai_embed_deployment,
        s.embed_dim,
        s.llm_timeout_seconds,
        s.llm_max_retries,
    )
