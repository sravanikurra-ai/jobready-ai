"""Central settings. Every value comes from environment variables / .env,
so secrets never live in source code."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "JobReady AI"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "sqlite:///./data/jobready.db"

    max_upload_mb: int = 5
    allowed_extensions: str = "pdf,docx"
    upload_dir: str = "data/uploads"
    semantic_enabled: bool = True

    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-flash-latest"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    llm_timeout_seconds: int = 60

    web_provider: str = "ddgs"
    verify_links: bool = True
    mcp_search_command: str = "uvx"
    mcp_search_args: str = "duckduckgo-mcp-server"
    mcp_search_tool: str = "search"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_extension_set(self) -> set[str]:
        return {e.strip().lower() for e in self.allowed_extensions.split(",") if e.strip()}

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Cached so .env is read once, not on every request."""
    return Settings()