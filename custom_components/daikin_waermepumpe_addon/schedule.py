"""Reine Zeitlogik."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from typing import Any

from homeassistant.util import dt as dt_util

type Window = tuple[datetime, datetime]


def local_time(day: date, text: str, tz: tzinfo) -> datetime:
    """Uhrzeit eines Tages in UTC."""
    return datetime.combine(day, time.fromisoformat(text), tzinfo=tz).astimezone(UTC)


def lock_windows(
    lock: str, release: str, days: Iterable[date], tz: tzinfo
) -> list[Window]:
    """Sperrfenster, die an den angegebenen Tagen beginnen.

    Liegt die Freigabe nicht nach der Sperre, ist die des nächsten Tages gemeint.
    Bei gleichen Zeiten wird nicht gesperrt.
    """
    if lock == release:
        return []
    shift = timedelta(days=0 if release > lock else 1)
    return [
        (local_time(day, lock, tz), local_time(day + shift, release, tz))
        for day in days
    ]


def in_season(start: str, end: str, day: date) -> bool:
    """Ob der Tag im Zeitraum liegt. Er darf über den Jahreswechsel gehen."""
    today = day.strftime("%m-%d")
    if start <= end:
        return start <= today <= end
    return today >= start or today <= end


def _points(forecast: Iterable[dict[str, Any]]) -> Iterator[tuple[datetime, float]]:
    """Gültige Stunden der Vorhersage in UTC."""
    for item in forecast:
        try:
            at = datetime.fromisoformat(str(item["datetime"]))
            temp = float(item["temperature"])
        except KeyError, TypeError, ValueError:
            continue
        yield (at if at.tzinfo else at.replace(tzinfo=UTC)).astimezone(UTC), temp


def hours_of(forecast: Iterable[dict[str, Any]], day: date) -> dict[str, float]:
    """Vorhersagestunden eines Ortstags."""
    zone = dt_util.get_default_time_zone()
    return {
        at.isoformat(): temp
        for at, temp in _points(forecast)
        if at.astimezone(zone).date() == day
    }


def temperature_at(hours: dict[str, float], at: datetime) -> float | None:
    """Vorhergesagte Temperatur zwischen zwei Stundenwerten."""
    hour = timedelta(hours=1)
    near = sorted((datetime.fromisoformat(key), temp) for key, temp in hours.items())
    before = next((p for p in reversed(near) if at - hour < p[0] <= at), None)
    after = next((p for p in near if at <= p[0] < at + hour), None)
    if before is None or after is None or before == after:
        found = before or after
        return found[1] if found else None
    share = (at - before[0]) / (after[0] - before[0])
    return round(before[1] + (after[1] - before[1]) * share, 1)


def warmest(
    forecast: Iterable[dict[str, Any]], start: datetime, end: datetime, now: datetime
) -> tuple[datetime, float] | None:
    """Wärmste Vorhersagestunde im Fenster, bei Gleichstand die früheste.

    Bereits vergangene Stunden zählen nicht mit.
    """
    best: tuple[datetime, float] | None = None
    for at, temp in _points(forecast):
        if not start <= at < end or at + timedelta(hours=1) <= now:
            continue
        if best is None or temp > best[1]:
            best = (at, temp)
    return best
