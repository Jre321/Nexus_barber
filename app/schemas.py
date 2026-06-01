from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class AppointmentIntent:
    requested_at: datetime | None
    service_name: str | None
    raw_message: str

