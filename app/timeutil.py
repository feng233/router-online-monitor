"""Timezone aware day helpers used by both the API and the poller."""

from __future__ import annotations

import os
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

TZ_NAME = os.environ.get("TZ", "Asia/Shanghai")
try:
    TZ = ZoneInfo(TZ_NAME)
except Exception:  # pragma: no cover - only on systems without tzdata
    TZ_NAME = "Asia/Shanghai"
    TZ = ZoneInfo(TZ_NAME)


def today_str(now: int | None = None) -> str:
    """Return the current date in the app timezone."""
    if now is None:
        now = int(datetime.now(tz=TZ).timestamp())
    return datetime.fromtimestamp(now, TZ).strftime("%Y-%m-%d")


def parse_date(value: str) -> date:
    return date.fromisoformat(value)


def day_bounds(value: date | str) -> tuple[int, int]:
    """Epoch seconds for local midnight and the next local midnight."""
    if isinstance(value, str):
        value = parse_date(value)
    start = datetime.combine(value, time(0, 0), tzinfo=TZ)
    end = datetime.combine(value + timedelta(days=1), time(0, 0), tzinfo=TZ)
    return int(start.timestamp()), int(end.timestamp())


def day_ticks(value: date | str) -> list[dict]:
    """Two-hour axis ticks, positioned by real epoch offsets."""
    if isinstance(value, str):
        value = parse_date(value)
    start, end = day_bounds(value)
    span = max(1, end - start)
    ticks = []
    for hour in range(0, 25, 2):
        if hour == 24:
            ts = end
        else:
            ts = int(datetime.combine(value, time(hour, 0), tzinfo=TZ).timestamp())
        ticks.append(
            {
                "pct": round((ts - start) / span * 100, 4),
                "label": f"{hour:02d}:00",
            }
        )
    return ticks


def hhmm(ts: int) -> str:
    return datetime.fromtimestamp(ts, TZ).strftime("%H:%M")


def human_duration(seconds: int) -> str:
    seconds = max(0, int(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes, _ = divmod(rem, 60)
    if hours and minutes:
        return f"{hours}小时{minutes}分"
    if hours:
        return f"{hours}小时"
    if minutes:
        return f"{minutes}分钟"
    return f"{seconds}秒"
