from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "AutoHire AI"
    APP_ENV: str = "development"

    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-2.5-flash"

    TELEGRAM_API_ID: int = 0
    TELEGRAM_API_HASH: str = ""

    # Daily report (Step 4/5) - email via Gmail SMTP. Leave blank to save draft only.
    REPORT_EMAIL_TO: str = ""
    GMAIL_ADDRESS: str = ""
    GMAIL_APP_PASSWORD: str = ""
    TIMEZONE: str = "Asia/Kolkata"
    DAILY_RUN_HOUR: int = 7
    DAILY_RUN_MINUTE: int = 0
    MIN_MATCH_FOR_RESUME: int = 70

    # Job-alert emails (Naukri / Internshala / LinkedIn) read from the same Gmail inbox
    JOB_ALERT_SENDERS: str = "naukri.com,internshala.com,linkedin.com"

    DATABASE_URL: str

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


settings = Settings()
