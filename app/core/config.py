from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    APP_NAME: str = "Jeevan"
    DEBUG: bool = True
    VERSION: str = "1.0.0"

    # Supabase (Auth + Storage)
    SUPABASE_URL: str = ""
    SUPABASE_SECRET_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "prescriptions"

    # Google Vision
    GOOGLE_CLOUD_CREDENTIALS_PATH: str = ""

    # PostgreSQL (Supabase connection string)
    DATABASE_URL: str = ""

    # Gemini AI
    GEMINI_API_KEY: str = ""

    class Config:
        env_file = ".env"

settings = Settings()
