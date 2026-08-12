from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql://iot:iot@localhost:5432/iot"
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str = "stm32"
    mqtt_password: str = ""
    mqtt_topic: str = "power/+/telemetry"
    api_key: str = "development-only"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()

