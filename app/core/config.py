from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    OLLAMA_URL: str = "http://192.168.0.135:11434"
    OLLAMA_MODEL: str = "mistral:7b-instruct-q4_K_M"
    OLLAMA_MODEL_FAST: str = "phi4-mini"
    POSTGRES_URL: str
    REDIS_URL: str
    
    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()
