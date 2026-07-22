from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int

    ADMIN_EMAIL: str = "admin@parkease.com"
    ADMIN_PASSWORD: str = "admin123"
    ADMIN_NAME: str = "Admin"
    CHECK_IN_GRACE_MINUTES: int = 15
    # Soft hold when a user taps a bay before confirming booking
    SLOT_HOLD_SECONDS: int = 60

    # Public site URL used in checkout payment QR codes
    PUBLIC_BASE_URL: str = "http://127.0.0.1:8000"
    # UPI VPA shown only as fallback info when Razorpay is off
    UPI_VPA: str = ""
    UPI_PAYEE_NAME: str = "ParkEase"

    # Razorpay (test or live). Required for real UPI/card checkout.
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
