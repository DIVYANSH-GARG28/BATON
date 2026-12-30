import pytest

from app.core.config import Settings


def test_production_config_rejects_default_jwt_and_missing_s3():
    s = Settings(app_env="production")
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        s.validate_production()

    s2 = Settings(app_env="production", jwt_secret_key="x" * 32)
    with pytest.raises(RuntimeError, match="S3_BUCKET_NAME"):
        s2.validate_production()


def test_production_config_accepts_complete_settings():
    s = Settings(
        app_env="production",
        jwt_secret_key="x" * 32,
        s3_bucket_name="baton-prod",
        s3_access_key_id="AKIAEXAMPLE",
        s3_secret_access_key="secret",
    )
    s.validate_production()
