"""Ayarlar: ortam değişkenlerinden ve .env dosyasından okunur. Kodda gizli bilgi yok."""

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_provider: Literal["gemini", "openai", "azure"] = "gemini"

    # Embedding boyutu: pgvector HNSW indeksi en fazla 2000 boyut destekler, bu yüzden 1536.
    embed_dim: int = 1536
    # Yerel geliştirme veritabanı (docker-compose.yml). Üretimde ortam değişkeniyle ezilir.
    database_url: str = "postgresql://destekbot:destekbot_dev@localhost:5433/destekbot"

    # Her LLM isteği için süre sınırı (sn) ve geçici hatada en fazla kaç kez tekrar denenir.
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2
    # Bir LLM çağrısının tüm denemeler dahil toplam süre sınırı (sn).
    llm_max_total_seconds: float = 60.0

    # Yeniden sıralama modeli (yerelde çalışır) ve indirileceği klasör (boşsa kütüphane varsayılanı)
    rerank_model: str = "BAAI/bge-reranker-v2-m3"
    rerank_cache_dir: str = ""

    gemini_api_key: str = ""
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    gemini_embed_model: str = "gemini-embedding-001"

    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4o-mini"
    openai_embed_model: str = "text-embedding-3-small"

    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_api_version: str = "2024-10-21"
    azure_openai_chat_deployment: str = ""
    azure_openai_embed_deployment: str = ""
