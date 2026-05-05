from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    cao_expert_url: str = "https://cao-expert.akorda.nl"
    anthropic_api_key: str = ""
    judge_model: str = "claude-opus-4-7"
    ask_delay_seconds_min: float = 5.0
    ask_delay_seconds_max: float = 10.0

    answer_stable_seconds: float = 2.0
    ask_timeout_seconds: float = 120.0

    allowed_url_patterns: tuple[str, ...] = Field(
        default=(
            "/chat",
            "/cao",
            "/login",
        )
    )


def load_settings() -> Settings:
    return Settings()
