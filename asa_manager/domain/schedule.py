from __future__ import annotations

import re
from datetime import datetime, time as dt_time, timedelta
from typing import Optional


def parse_time_hhmm(value: str) -> Optional[dt_time]:
    if not value:
        return None
    clean = value.strip()
    if not re.match(r"^(?:[01]\d|2[0-3]):[0-5]\d$", clean):
        return None
    hour_str, minute_str = clean.split(":")
    return dt_time(hour=int(hour_str), minute=int(minute_str))


def normalize_time_hhmm(value: str, fallback: str = "03:00") -> str:
    parsed = parse_time_hhmm(value)
    if not parsed:
        return fallback
    return f"{parsed.hour:02d}:{parsed.minute:02d}"


def next_scheduled_datetime(now: datetime, schedule_time: dt_time) -> datetime:
    candidate = now.replace(
        hour=schedule_time.hour,
        minute=schedule_time.minute,
        second=0,
        microsecond=0,
    )
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate
