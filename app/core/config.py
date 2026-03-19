from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    APP_NAME: str = "Jeevan"
    DEBUG: bool = True
    VERSION: str = "1.0.0"

    # Firebase
    FIREBASE_CREDENTIALS_PATH: str = ""

    # Google Vision
    GOOGLE_CLOUD_CREDENTIALS_PATH: str = ""

    # PostgreSQL
    DATABASE_URL: str = ""
    
    GEMINI_API_KEY: str = ""

    class Config:
        env_file = ".env"

settings = Settings()