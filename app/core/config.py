from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    APP_NAME: str = "Jeevan"
    # Off unless .env turns it on: debug mode shows error details to callers.
    DEBUG: bool = False
    # Websites allowed to call the API from a browser, comma-separated. Empty = none.
    CORS_ORIGINS: str = ""
    VERSION: str = "1.0.0"

    # Supabase (Auth + Storage)
    SUPABASE_URL: str = ""
    SUPABASE_SECRET_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "prescriptions"

    # Google Vision
    GOOGLE_CLOUD_CREDENTIALS_PATH: str = ""

    # PostgreSQL (Supabase connection string)
    DATABASE_URL: str = ""

    # Groq — first choice for the prescription summary
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # Gemini AI — second try if Groq fails or has no key
    GEMINI_API_KEY: str = ""

    class Config:
        env_file = ".env"

settings = Settings()
