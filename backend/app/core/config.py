from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Deniska AI Learning Companion"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8010
    log_level: str = "INFO"
    admin_username: str | None = None
    admin_password: SecretStr | None = None
    data_dir: Path = Path("data")
    database_url: SecretStr | None = None
    frontend_origins: str = "http://localhost:5500,http://127.0.0.1:5500,https://deniska-ai-learning-agent.vercel.app"
    student_daily_ai_requests: int = 20
    student_daily_token_budget: int = 20000
    ai_provider: str = "disabled"
    ai_api_key: SecretStr | None = None
    ai_base_url: str | None = None
    ai_model: str | None = None
    ai_timeout_seconds: float = 45.0
    live_voice_enabled: bool = False
    # Must stay false unless this project is confirmed to have no billing account
    # and the selected Live model is eligible for its no-cost tier.
    live_voice_free_tier_confirmed: bool = False
    live_voice_student_terms_confirmed: bool = False
    live_voice_provider: str = "disabled"
    live_voice_model: str = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
    live_voice_cloudflare_account_id: str | None = None
    live_voice_cloudflare_api_token: SecretStr | None = None
    live_voice_azure_speech_key: SecretStr | None = None
    live_voice_azure_speech_region: str | None = None
    live_voice_max_session_seconds: int = 120
    live_voice_daily_budget_seconds: int = 300
    live_voice_max_turns_per_session: int = 6
    live_voice_vad_threshold: int = 260
    device_api_token: SecretStr | None = None
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
