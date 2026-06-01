from __future__ import annotations

import json
from datetime import datetime

from dateutil import parser as dt_parser

from app.config import Settings
from app.datetime_utils import normalize_parsed_datetime, now_local, parse_user_datetime
from app.schemas import AppointmentIntent


def _regex_service_name(text: str) -> str | None:
    import re

    patterns = [
        r"(corte de cabello)",
        r"(barba)",
        r"(afeitado)",
        r"(tinte)",
        r"(cejas)",
    ]
    low = text.lower()
    for pattern in patterns:
        match = re.search(pattern, low)
        if match:
            return match.group(1)
    return None


def _parse_iso_datetime(iso: str, tz_name: str, source_text: str) -> datetime | None:
    try:
        parsed = dt_parser.isoparse(iso.strip())
        return normalize_parsed_datetime(parsed, tz_name, source_text)
    except Exception:
        return None


def _extract_with_gemini(text: str, settings: Settings) -> AppointmentIntent:
    try:
        import google.generativeai as genai
    except Exception as exc:
        raise RuntimeError("No se pudo importar google-generativeai en este entorno.") from exc

    now_col = now_local(settings.timezone)
    genai.configure(api_key=settings.gemini_api_key)
    model = genai.GenerativeModel(settings.gemini_model)
    prompt = (
        "Extrae intención de cita para barbería en Colombia y devuelve SOLO JSON válido con llaves: "
        "requested_at_iso (string ISO8601 con offset -05:00 o null), service_name (string o null). "
        f"Zona horaria: {settings.timezone}. "
        f"Fecha y hora actual en Colombia: {now_col.isoformat()}. "
        "Reglas: "
        "- Si el usuario dice solo hora (ej: 12:00pm), usa la fecha de hoy en Colombia. "
        "- 'mañana' o 'manana' = día siguiente en Colombia. "
        "- 'hoy' = fecha actual en Colombia. "
        f"Mensaje: {text}"
    )
    response = model.generate_content(prompt)
    raw = (response.text or "").strip()
    cleaned = raw.replace("```json", "").replace("```", "").strip()
    payload = json.loads(cleaned)
    requested_at = None
    iso = payload.get("requested_at_iso")
    if isinstance(iso, str) and iso.strip():
        requested_at = _parse_iso_datetime(iso, settings.timezone, text)
    service_name = payload.get("service_name")
    if isinstance(service_name, str):
        service_name = service_name.strip() or None
    else:
        service_name = None
    return AppointmentIntent(requested_at=requested_at, service_name=service_name, raw_message=text)


def extract_appointment_intent(text: str, settings: Settings) -> AppointmentIntent:
    # Parser local Colombia (más fiable para "a las 12:00pm", "mañana", etc.)
    local_parsed = parse_user_datetime(text, settings.timezone)

    if not settings.disable_genai:
        try:
            intent = _extract_with_gemini(text, settings)
            if intent.requested_at is not None:
                return intent
        except Exception:
            pass

    if local_parsed is not None:
        return AppointmentIntent(
            requested_at=local_parsed,
            service_name=_regex_service_name(text),
            raw_message=text,
        )

    return AppointmentIntent(
        requested_at=None,
        service_name=_regex_service_name(text),
        raw_message=text,
    )
