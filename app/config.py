from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlparse

from dotenv import load_dotenv


load_dotenv()


def _get_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "t", "yes", "y", "on"}


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str

    supabase_url: str
    supabase_service_role_key: str
    supabase_schema: str

    gemini_api_key: str
    gemini_model: str
    disable_genai: bool

    timezone: str

    default_site_id: int
    default_employee_id: int | None
    default_customer_id: int
    default_service_duration_minutes: int

    enable_working_hours_check: bool
    appointment_default_state: str
    appointment_state_candidates: list[str]


def get_settings() -> Settings:
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    supabase_service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    supabase_schema = os.getenv("SUPABASE_SCHEMA", "public").strip() or "public"

    gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash").strip() or "gemini-1.5-flash"
    disable_genai = _get_bool("DISABLE_GENAI", False)

    timezone = os.getenv("TIMEZONE", "America/Bogota").strip() or "America/Bogota"

    default_site_id_raw = os.getenv("DEFAULT_SITE_ID", "").strip()
    if not default_site_id_raw:
        raise RuntimeError("Falta DEFAULT_SITE_ID en el .env")
    default_site_id = int(default_site_id_raw)

    default_employee_id_raw = os.getenv("DEFAULT_EMPLOYEE_ID", "").strip()
    default_employee_id = int(default_employee_id_raw) if default_employee_id_raw else None

    default_customer_id_raw = os.getenv("DEFAULT_CUSTOMER_ID", "").strip()
    if not default_customer_id_raw:
        raise RuntimeError("Falta DEFAULT_CUSTOMER_ID en el .env")
    default_customer_id = int(default_customer_id_raw)

    default_service_duration_minutes = int(os.getenv("DEFAULT_SERVICE_DURATION_MINUTES", "30").strip() or "30")

    enable_working_hours_check = _get_bool("ENABLE_WORKING_HOURS_CHECK", False)
    appointment_default_state = os.getenv("APPOINTMENT_DEFAULT_STATE", "scheduled").strip() or "scheduled"
    appointment_state_candidates = [
        item.strip()
        for item in os.getenv("APPOINTMENT_STATE_CANDIDATES", "").split(",")
        if item.strip()
    ]

    if not telegram_bot_token:
        raise RuntimeError("Falta TELEGRAM_BOT_TOKEN en el .env")
    if not supabase_url or not supabase_service_role_key:
        raise RuntimeError("Faltan SUPABASE_URL o SUPABASE_SERVICE_ROLE_KEY en el .env")
    parsed = urlparse(supabase_url)
    if parsed.scheme not in {"http", "https"}:
        raise RuntimeError(
            "SUPABASE_URL invalida. Debe ser la URL HTTP del proyecto (ej: https://xxxx.supabase.co), "
            "no una cadena postgresql://"
        )
    if supabase_service_role_key.count(".") < 2:
        raise RuntimeError(
            "SUPABASE_SERVICE_ROLE_KEY invalida. Debe ser la service_role key completa (JWT) de Supabase."
        )
    if not disable_genai and not gemini_api_key:
        raise RuntimeError("Falta GEMINI_API_KEY en el .env (o activa DISABLE_GENAI=true)")

    return Settings(
        telegram_bot_token=telegram_bot_token,
        supabase_url=supabase_url,
        supabase_service_role_key=supabase_service_role_key,
        supabase_schema=supabase_schema,
        gemini_api_key=gemini_api_key,
        gemini_model=gemini_model,
        disable_genai=disable_genai,
        timezone=timezone,
        default_site_id=default_site_id,
        default_employee_id=default_employee_id,
        default_customer_id=default_customer_id,
        default_service_duration_minutes=default_service_duration_minutes,
        enable_working_hours_check=enable_working_hours_check,
        appointment_default_state=appointment_default_state,
        appointment_state_candidates=appointment_state_candidates,
    )

