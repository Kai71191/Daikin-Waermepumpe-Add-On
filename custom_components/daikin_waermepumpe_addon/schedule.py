"""Reine Zeitlogik, ohne Abhängigkeit von Home Assistant."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from typing import Any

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


def _day(year: int, month_day: str) -> date:
    month, day = map(int, month_day.split("-"))
    try:
        return date(year, month, day)
    except ValueError:
        # 29. Februar außerhalb eines Schaltjahrs
        return date(year, month, day - 1)


def season_dates(start: str, end: str, today: date) -> tuple[date, date]:
    """Laufender oder, falls keiner läuft, nächster Zeitraum mit Jahr."""
    for year in (today.year - 1, today.year, today.year + 1):
        first = _day(year, start)
        last = _day(year if start <= end else year + 1, end)
        if last >= today:
            break
    return first, last


def warmest(
    forecast: Iterable[dict[str, Any]], start: datetime, end: datetime, now: datetime
) -> tuple[datetime, float] | None:
    """Wärmste Vorhersagestunde im Fenster, bei Gleichstand die früheste.

    Bereits vergangene Stunden zählen nicht mit.
    """
    best: tuple[datetime, float] | None = None
    for item in forecast:
        try:
            at = datetime.fromisoformat(str(item["datetime"]))
            temp = float(item["temperature"])
        except KeyError, TypeError, ValueError:
            continue
        if at.tzinfo is None:
            at = at.replace(tzinfo=UTC)
        at = at.astimezone(UTC)
        if not start <= at < end or at + timedelta(hours=1) <= now:
            continue
        if best is None or temp > best[1]:
            best = (at, temp)
    return best
