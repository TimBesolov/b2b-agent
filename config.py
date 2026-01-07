from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # OpenAI / LLM
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"

    # Telegram (Telethon)
    telegram_api_id: int | None = None
    telegram_api_hash: str | None = None
    telegram_bot_token: str | None = None

    # Database
    database_url: str = f"sqlite:///{(Path(__file__).parent / 'b2b_agent.db').as_posix()}"

    # Telegram monitor
    monitor_channels: list[str] = ["test_channel_username"]
    monitor_keywords: list[str] = ["сэндвич-панели", "сэндвич панели", "утеплитель", "металлопрокат"]
    monitor_interval_seconds: int = 3600  # 1 час

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()


