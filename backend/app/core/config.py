from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://baton:baton_dev_password@localhost:5432/baton"
    app_env: str = "development"
    log_level: str = "INFO"

    jwt_secret_key: str = "dev-only-change-in-production-32-bytes-minimum"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    cookie_secure: bool = False
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    s3_endpoint_url: str | None = None
    s3_bucket_name: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None

    llm_api_key: str | None = None
    llm_model: str = "gemini-2.5-flash"

    def validate_production(self) -> None:
        if self.app_env == "production":
            if (
                self.jwt_secret_key == "dev-only-change-in-production-32-bytes-minimum"
                or len(self.jwt_secret_key) < 32
            ):
                raise RuntimeError("Strong JWT_SECRET_KEY (>= 32 chars) is required in production")
            if not (self.s3_bucket_name and self.s3_access_key_id and self.s3_secret_access_key):
                raise RuntimeError("S3_BUCKET_NAME, S3_ACCESS_KEY_ID, and S3_SECRET_ACCESS_KEY are required in production")


settings = Settings()
