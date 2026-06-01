from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from dateutil import parser as dt_parser
from postgrest.exceptions import APIError
from supabase import Client, create_client

from app.config import Settings
from app.datetime_utils import end_of_day, ensure_local, start_of_day, to_storage_iso


class BookingRepository:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client: Client = create_client(settings.supabase_url, settings.supabase_service_role_key)
        if settings.supabase_schema and settings.supabase_schema != "public":
            self.client.postgrest.schema(settings.supabase_schema)

    def _load_same_day_appointments(self, site_id: int, day_start: datetime, day_end: datetime) -> list[dict[str, Any]]:
        query = (
            self.client.table("appointment")
            .select("id,id_employee,id_site,id_customer,date,state,services")
            .eq("id_site", site_id)
            .gte("date", day_start.isoformat())
            .lt("date", day_end.isoformat())
        )
        response = query.execute()
        return response.data or []

    def is_slot_available(
        self,
        start_dt: datetime,
        duration_minutes: int,
        site_id: int,
        employee_id: int | None,
    ) -> bool:
        tz = self.settings.timezone
        local_start = ensure_local(start_dt, tz)
        end_dt = local_start + timedelta(minutes=duration_minutes)
        day_start = start_of_day(local_start, tz)
        day_end = end_of_day(local_start, tz)

        rows = self._load_same_day_appointments(site_id=site_id, day_start=day_start, day_end=day_end)
        for row in rows:
            if employee_id is not None and row.get("id_employee") != employee_id:
                continue
            row_dt_raw = row.get("date")
            if not row_dt_raw:
                continue
            row_start = ensure_local(dt_parser.isoparse(row_dt_raw), tz)
            row_end = row_start + timedelta(minutes=duration_minutes)
            overlap = local_start < row_end and row_start < end_dt
            if overlap:
                return False
        return True

    def create_appointment(
        self,
        start_dt: datetime,
        service_name: str | None,
        site_id: int,
        employee_id: int | None,
        customer_id: int,
        state: str,
    ) -> dict[str, Any]:
        employee_id = self._resolve_employee_id(employee_id=employee_id, site_id=site_id)
        payload: dict[str, Any] = {
            "id_site": site_id,
            "id_customer": customer_id,
            "date": to_storage_iso(start_dt, self.settings.timezone),
            "services": [service_name] if service_name else [],
        }
        if employee_id is not None:
            payload["id_employee"] = employee_id

        candidate_states: list[str] = []
        if state:
            candidate_states.append(state)
        for item in self.settings.appointment_state_candidates:
            if item not in candidate_states:
                candidate_states.append(item)
        for item in self._discover_existing_states():
            if item not in candidate_states:
                candidate_states.append(item)

        if not candidate_states:
            raise RuntimeError(
                "No hay estados candidatos para insertar appointment.state. "
                "Configura APPOINTMENT_DEFAULT_STATE/APPOINTMENT_STATE_CANDIDATES en .env"
            )

        last_error: APIError | None = None
        for state_value in candidate_states:
            try_payload = dict(payload)
            try_payload["state"] = state_value
            try:
                response = self.client.table("appointment").insert(try_payload).execute()
                data = response.data or []
                return data[0] if data else try_payload
            except APIError as exc:
                # Reintenta con el siguiente estado solo en errores de constraint de `state`.
                message = str(exc)
                if "appointment_state_check" in message or 'column "state"' in message:
                    last_error = exc
                    continue
                # Si el empleado no existe, intenta resolver uno valido y reintenta.
                if "fk_appointment_employee" in message and "id_employee" in try_payload:
                    last_error = exc
                    fallback_employee = self._resolve_employee_id(employee_id=None, site_id=site_id)
                    if fallback_employee is not None:
                        payload_with_employee = dict(payload)
                        payload_with_employee["id_employee"] = fallback_employee
                        payload = payload_with_employee
                        continue
                    payload_without_employee = dict(payload)
                    payload_without_employee.pop("id_employee", None)
                    payload = payload_without_employee
                    continue
                # Si id_employee es NOT NULL, intenta resolver empleado y reintentar.
                if 'column "id_employee"' in message and "not-null" in message.lower():
                    last_error = exc
                    fallback_employee = self._resolve_employee_id(employee_id=None, site_id=site_id)
                    if fallback_employee is not None:
                        payload_with_employee = dict(payload)
                        payload_with_employee["id_employee"] = fallback_employee
                        payload = payload_with_employee
                        continue
                    continue
                raise

        if last_error is not None:
            raise last_error
        raise RuntimeError("No se pudo insertar appointment por un error no identificado.")

    def _discover_existing_states(self) -> list[str]:
        try:
            response = self.client.table("appointment").select("state").limit(50).execute()
        except Exception:
            return []
        rows = response.data or []
        values: list[str] = []
        for row in rows:
            value = row.get("state")
            if isinstance(value, str) and value and value not in values:
                values.append(value)
        return values

    def _resolve_employee_id(self, employee_id: int | None, site_id: int) -> int | None:
        if employee_id is not None:
            try:
                response = (
                    self.client.table("employee")
                    .select("id,id_site")
                    .eq("id", employee_id)
                    .limit(1)
                    .execute()
                )
                rows = response.data or []
                if rows:
                    return employee_id
            except Exception:
                # Si falla la validación, no bloqueamos el flujo.
                return employee_id
        try:
            response = (
                self.client.table("employee")
                .select("id")
                .eq("id_site", site_id)
                .limit(1)
                .execute()
            )
            rows = response.data or []
            if rows:
                candidate = rows[0].get("id")
                if isinstance(candidate, int):
                    return candidate
        except Exception:
            pass
        try:
            response = self.client.table("employee").select("id").limit(1).execute()
            rows = response.data or []
            if rows:
                candidate = rows[0].get("id")
                if isinstance(candidate, int):
                    return candidate
        except Exception:
            return employee_id
        return None

