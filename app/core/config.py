from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    OLLAMA_URL: str = "http://192.168.0.135:11434"
    OLLAMA_MODEL: str = "mistral:7b-instruct-q4_K_M"
    OLLAMA_MODEL_FAST: str = "phi4-mini"
    POSTGRES_URL: str
    REDIS_URL: str
    
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_ALLOWED_USERS: str = ""
    CREWAI_URL: str = "http://192.168.0.113:8001"
    FASTAPI_URL: str = "http://localhost:8000"
    
    @property
    def allowed_telegram_users(self) -> list[int]:
        if not self.TELEGRAM_ALLOWED_USERS:
            return []
        return [int(x.strip()) for x in self.TELEGRAM_ALLOWED_USERS.split(",") if x.strip()]
    
    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()
