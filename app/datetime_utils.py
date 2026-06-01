from __future__ import annotations

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


_WEEKDAYS_ES = (
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
)
_MONTHS_ES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)

_RELATIVE_DAY_OFFSET = {
    "hoy": 0,
    "mañana": 1,
    "manana": 1,
    "pasado mañana": 2,
    "pasado manana": 2,
}


def get_tz(tz_name: str) -> ZoneInfo:
    return ZoneInfo(tz_name)


def now_local(tz_name: str) -> datetime:
    return datetime.now(get_tz(tz_name))


def ensure_local(dt: datetime, tz_name: str) -> datetime:
    tz = get_tz(tz_name)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=tz)
    return dt.astimezone(tz)


def start_of_day(dt: datetime, tz_name: str) -> datetime:
    local = ensure_local(dt, tz_name)
    return local.replace(hour=0, minute=0, second=0, microsecond=0)


def end_of_day(dt: datetime, tz_name: str) -> datetime:
    return start_of_day(dt, tz_name) + timedelta(days=1)


def to_storage_iso(dt: datetime, tz_name: str) -> str:
    """ISO con offset de Colombia para que Postgres guarde la hora correcta."""
    return ensure_local(dt, tz_name).isoformat()


def format_for_user(dt: datetime, tz_name: str) -> str:
    local = ensure_local(dt, tz_name)
    weekday = _WEEKDAYS_ES[local.weekday()]
    month = _MONTHS_ES[local.month - 1]
    hour_12 = local.strftime("%I").lstrip("0") or "12"
    minute = local.strftime("%M")
    meridiem = "a. m." if local.hour < 12 else "p. m."
    return f"{weekday} {local.day} de {month} de {local.year}, {hour_12}:{minute} {meridiem}"


def _relative_day_offset(text: str) -> int:
    low = text.lower()
    for phrase, offset in sorted(_RELATIVE_DAY_OFFSET.items(), key=lambda x: -len(x[0])):
        if phrase in low:
            return offset
    return 0


def _parse_hour_minute(text: str) -> tuple[int, int] | None:
    low = text.lower()

    match = re.search(
        r"(?:a\s+las\s+)?(\d{1,2})\s*:\s*(\d{2})\s*(a\.?\s*m\.?|p\.?\s*m\.?|am|pm)?",
        low,
        re.IGNORECASE,
    )
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2))
        meridiem = (match.group(3) or "").lower()
        return _to_24h(hour, minute, meridiem)

    match = re.search(
        r"(?:a\s+las\s+)?(\d{1,2})\s*(a\.?\s*m\.?|p\.?\s*m\.?|am|pm)",
        low,
        re.IGNORECASE,
    )
    if match:
        hour = int(match.group(1))
        meridiem = match.group(2).lower()
        return _to_24h(hour, 0, meridiem)

    match = re.search(r"(?:a\s+las\s+)?(\d{1,2})(?!\s*:\s*\d)", low)
    if match:
        hour = int(match.group(1))
        if 1 <= hour <= 11 and ("pm" in low or "p. m" in low or "p.m" in low):
            return _to_24h(hour, 0, "pm")
        if 1 <= hour <= 11 and ("am" in low or "a. m" in low or "a.m" in low):
            return _to_24h(hour, 0, "am")
        if 1 <= hour <= 7:
            return hour, 0
        if 8 <= hour <= 11:
            return hour + 12, 0
        if hour == 12:
            return 12, 0
        return hour, 0

    return None


def _to_24h(hour: int, minute: int, meridiem: str) -> tuple[int, int]:
    if not meridiem:
        return hour % 24, minute
    mer = meridiem.replace(".", "").replace(" ", "").lower()
    if mer.startswith("p"):
        if hour != 12:
            hour += 12
    elif mer.startswith("a"):
        if hour == 12:
            hour = 0
    return hour % 24, minute


def parse_user_datetime(text: str, tz_name: str) -> datetime | None:
    """
    Interpreta fecha/hora en zona Colombia.
    Prioriza: palabras relativas (hoy/mañana) + hora explícita del mensaje.
    """
    tz = get_tz(tz_name)
    now = now_local(tz_name)
    day_offset = _relative_day_offset(text)
    time_parts = _parse_hour_minute(text)

    if time_parts is not None:
        hour, minute = time_parts
        target_date = (now + timedelta(days=day_offset)).date()
        return datetime(
            target_date.year,
            target_date.month,
            target_date.day,
            hour,
            minute,
            tzinfo=tz,
        )

    return None


def normalize_parsed_datetime(dt: datetime, tz_name: str, source_text: str) -> datetime:
    """
    Si un parser externo devolvió hora sin contexto de día, corrige con hoy/mañana en Colombia.
    """
    local = ensure_local(dt, tz_name)
    now = now_local(tz_name)
    day_offset = _relative_day_offset(source_text)
    time_parts = _parse_hour_minute(source_text)

    if time_parts is not None:
        hour, minute = time_parts
        target_date = (now + timedelta(days=day_offset)).date()
        # Si la fecha parseada no coincide con hoy/mañana esperado, usar día relativo + hora del texto.
        if local.date() != target_date or (local.hour, local.minute) != (hour, minute):
            return datetime(
                target_date.year,
                target_date.month,
                target_date.day,
                hour,
                minute,
                tzinfo=get_tz(tz_name),
            )

    return local
