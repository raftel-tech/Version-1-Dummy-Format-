from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, Optional

import httpx
import redis
from llama_index.core import Settings as LlamaSettings
from llama_index.embeddings.voyageai import VoyageEmbedding
from llama_index.llms.openai import OpenAI as LlamaOpenAI
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from .config import get_settings

logger = logging.getLogger(__name__)


def configure_llamaindex_defaults() -> None:
    settings = get_settings()
    # Use Voyage AI embeddings - latest model for best quality
    # voyage-3: 1024-dim, state-of-the-art, improved retrieval quality
    LlamaSettings.embed_model = VoyageEmbedding(
        model_name="voyage-3",
        voyage_api_key=settings.voyage_api_key,
        batch_size=7,  # Voyage AI rate limit: 7 requests/sec with payment method
        truncation=True,  # Auto-truncate long texts
    )
    LlamaSettings.llm = LlamaOpenAI(
        api_key=settings.openai_api_key,
        model="gpt-3.5-turbo",
        temperature=0.3,
        max_retries=3,  # Rate limiting protection
        timeout=30.0,
    )
    LlamaSettings.chunk_size = 2048
    LlamaSettings.chunk_overlap = 100


def get_openai_client() -> OpenAI:
    settings = get_settings()
    return OpenAI(api_key=settings.openai_api_key)


def get_redis_client() -> Optional[redis.Redis]:
    settings = get_settings()
    if not settings.redis_url:
        return None
    return redis.from_url(settings.redis_url, decode_responses=True)


class SerperClient:
    BASE_URL = "https://google.serper.dev/search"

    def __init__(self) -> None:
        self._settings = get_settings()
        self._client = httpx.Client(
            headers={"X-API-KEY": self._settings.serper_api_key, "Content-Type": "application/json"},
            timeout=15.0,
        )

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def search(self, query: str, **kwargs: Any) -> Dict[str, Any]:
        payload = {"q": query, "tbs": "qdr:d", **kwargs}
        logger.debug("Serper search query=%s kwargs=%s", query, kwargs)
        response = self._client.post(self.BASE_URL, content=json.dumps(payload))
        response.raise_for_status()
        return response.json()


def cached_call(cache_key: str, ttl: int, loader) -> Any:
    cache_client = get_redis_client()
    if cache_client:
        cached_value = cache_client.get(cache_key)
        if cached_value:
            logger.debug("Cache hit for key=%s", cache_key)
            return json.loads(cached_value)

    result = loader()

    if cache_client:
        cache_client.setex(cache_key, ttl, json.dumps(result, default=_json_default))
    return result


def _json_default(obj: Any) -> Any:
    if isinstance(obj, (time.struct_time,)):
        return list(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")

