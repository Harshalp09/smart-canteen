from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Smart Canteen Management System"
    secret_key: str = ""
    access_token_minutes: int = 20
    refresh_token_days: int = 14
    database_url: str = "mysql+pymysql://canteen_user:CHANGE_ME@127.0.0.1:3306/smart_canteen_final_db?charset=utf8mb4"
    cors_origins: str = "http://127.0.0.1:8000,http://localhost:8000"
    frontend_url: str = "http://127.0.0.1:8000"
    cookie_secure: bool = False
    cookie_samesite: str = "strict"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    ai_api_key: str = ""
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model: str = "gpt-4o-mini"
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
