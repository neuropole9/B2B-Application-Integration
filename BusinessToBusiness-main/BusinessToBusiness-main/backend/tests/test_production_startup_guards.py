"""Offline regression coverage: invalid production config fails before any I/O.

These tests do not claim live PostgreSQL, SMTP or Google Drive verification.
"""
import asyncio
import pytest
from fastapi import HTTPException
from app.config import settings
from app.main import app, lifespan

@pytest.mark.parametrize("field,value,message", [
    ("database_url", "sqlite:///invalid-production.db", "PostgreSQL"),
    ("secret_key", "short", "SECRET_KEY"),
    ("cookie_secure", False, "COOKIE_SECURE"),
    ("company_gstin", "", "COMPANY_GSTIN"),
    ("bank_account_number", "", "BANK_ACCOUNT_NUMBER"),
    ("public_app_url", "http://example.invalid", "HTTPS"),
    ("media_storage_provider", "local", "google_drive"),
    ("email_backend", "console", "EMAIL_BACKEND"),
    ("smtp_host", None, "SMTP_HOST"),
    ("smtp_from", "", "SMTP_FROM"),
    ("google_drive_client_id", None, "GOOGLE_DRIVE_CLIENT_ID"),
    ("google_drive_refresh_token", None, "GOOGLE_DRIVE_REFRESH_TOKEN"),
    ("google_drive_root_folder_id", None, "GOOGLE_DRIVE_ROOT_FOLDER_ID"),
])
def test_invalid_production_configuration_is_rejected_before_startup(monkeypatch, field, value, message):
    valid = {
        "environment": "production",
        "database_url": "postgresql+psycopg://fixture:fixture@localhost/fixture",
        "secret_key": "synthetic-startup-guard-test-key-000000000000000000",
        "cookie_secure": True,
        "public_app_url": "https://example.invalid",
        "media_storage_provider": "google_drive",
        "email_backend": "smtp", "smtp_host": "smtp.example.invalid",
        "smtp_from": "fixture@example.invalid",
        "google_drive_client_id": "synthetic", "google_drive_client_secret": "synthetic",
        "google_drive_refresh_token": "synthetic", "google_drive_root_folder_id": "synthetic",
    }
    for name in ["company_name", "company_gstin", "company_pan", "company_address", "company_phone",
                 "company_email", "bank_name", "bank_account_name", "bank_account_number", "bank_ifsc"]:
        valid[name] = "synthetic-fixture"
    for name, entry in valid.items():
        monkeypatch.setattr(settings, name, entry)
    monkeypatch.setattr(settings, field, value)
    async def start():
        async with lifespan(app):
            pytest.fail("Invalid configuration reached application startup")
    with pytest.raises((RuntimeError, HTTPException)) as error:
        asyncio.run(start())
    assert message in str(error.value)
