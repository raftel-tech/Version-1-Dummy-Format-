import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


def _load_dotenv() -> None:
    env_path_candidates = [
        Path.cwd() / ".env",
        Path.cwd() / "adsds",
        Path.cwd() / "config" / ".env",
    ]
    for env_path in env_path_candidates:
        if env_path.exists():
            load_dotenv(dotenv_path=env_path, override=True)


@lru_cache(maxsize=1)
def get_settings() -> "Settings":
    _load_dotenv()
    return Settings()


class Settings:
    def __init__(self) -> None:
        # API Keys (Required)
        self.openai_api_key = _require_env("OPENAI_API_KEY")
        self.voyage_api_key = _require_env("VOYAGE_API_KEY")
        self.serper_api_key = _require_env("SERPER_API_KEY")
        
        # Neo4j Configuration (for Digital Persona)
        self.neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.neo4j_user = os.getenv("NEO4J_USER", "neo4j")
        self.neo4j_password = os.getenv("NEO4J_PASSWORD", "societybuilder123")
        self.neo4j_database = os.getenv("NEO4J_DATABASE", "neo4j")
        
        # Redis (Optional)
        self.redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        
        # RAG Configuration
        self.default_internal_ratio = float(os.getenv("RAG_INTERNAL_RATIO", "0.7"))  # 70% internal, 30% web
        
        # LlamaIndex Configuration
        self.llamaindex_cache_dir = Path(
            os.getenv("LLAMAINDEX_CACHE_DIR", Path.cwd() / ".llamaindex_cache")
        )
        self.llamaindex_cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Feature Flags
        self.enable_gpt4_for_personas = os.getenv("ENABLE_GPT4_FOR_PERSONAS", "false").lower() == "true"
        self.enable_neo4j = os.getenv("ENABLE_NEO4J", "true").lower() == "true"


def _require_env(key: str) -> str:
    value: Optional[str] = os.getenv(key)
    if not value:
        raise EnvironmentError(f"Missing required environment variable: {key}")
    return value

