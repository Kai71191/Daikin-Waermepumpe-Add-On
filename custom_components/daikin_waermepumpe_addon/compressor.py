"""Verdichterstarts zählen und Takten melden."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .const import COMPRESSOR, CONF_COMPRESSOR

if TYPE_CHECKING:
    from .manager import AddonManager

KEEP = timedelta(hours=26)


class CompressorWatch:
    """Merkt sich die Läufe des Verdichters.

    Fällt die Verbindung kurz aus, zählt das nicht als neuer Start: Verglichen
    wird immer mit dem letzten bekannten Zustand.
    """

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        self.manager = manager
        # Läufe als [Start, Ende oder None]
        self.runs: list[list[datetime | None]] = []
        self.last_alert: datetime | None = None
        self._last: str | None = None

    def load(self, data: dict[str, Any]) -> None:
        """Gespeicherten Stand übernehmen."""
        self.runs = [
            [dt_util.parse_datetime(start), end and dt_util.parse_datetime(end)]
            for start, end in data.get("runs", [])
        ]
        self._last = data.get("last")
        if alert := data.get("last_alert"):
            self.last_alert = dt_util.parse_datetime(alert)

    @callback
    def data(self) -> dict[str, Any]:
        """Stand zum Speichern."""
        return {
            "runs": [
                [moment and moment.isoformat() for moment in run] for run in self.runs
            ],
            "last": self._last,
            "last_alert": self.last_alert and self.last_alert.isoformat(),
        }

    def snapshot(self, now: datetime) -> dict[str, Any]:
        """Angezeigter Stand."""
        return {
            "count": self.count(now),
            "today": self.today(now),
            "cycling": self.cycling(now),
            "last_alert": self.last_alert,
        }

    @property
    def settings(self) -> dict[str, Any]:
        """Einstellungen."""
        return self.manager.settings[COMPRESSOR]

    @callback
    def settings_changed(self, changes: dict[str, Any]) -> None:
        """Nichts vorzubereiten."""

    @callback
    def changed(self, state: str | None, now: datetime) -> None:
        """Neuen Zustand übernehmen."""
        if state not in (STATE_ON, STATE_OFF) or state == self._last:
            return
        self._last = state
        if state == STATE_ON:
            self.runs.append([now, None])
        elif self.runs and self.runs[-1][1] is None:
            self.runs[-1][1] = now
        self.runs = [r for r in self.runs if r[1] is None or r[1] > now - KEEP]
        self.manager.save()

    def _starts_since(self, moment: datetime) -> int:
        return sum(1 for start, _ in self.runs if start and start > moment)

    def count(self, now: datetime) -> int:
        """Starts im eingestellten Zeitraum."""
        return self._starts_since(now - timedelta(minutes=self.settings["minutes"]))

    def today(self, now: datetime) -> int:
        """Starts seit Mitternacht."""
        return self._starts_since(dt_util.start_of_local_day(dt_util.as_local(now)))

    def cycling(self, now: datetime) -> bool:
        """Ob die Wärmepumpe gerade taktet."""
        return self.settings["enabled"] and self.count(now) >= self.settings["starts"]

    async def async_update(self, now: datetime) -> None:
        """Verpasste Änderungen nachholen und bei Bedarf melden."""
        self.changed(self.manager.state(CONF_COMPRESSOR), now)
        if not self.settings["notify"] or not self.cycling(now):
            return
        pause = timedelta(hours=self.settings["pause"])
        if self.last_alert and now - self.last_alert < pause:
            return
        self.last_alert = now
        self.manager.save()
        await self.manager.async_notify("Wärmepumpe taktet", self.message(now))

    def message(self, now: datetime) -> str:
        """Text der Meldung."""
        minutes = self.settings["minutes"]
        span = (
            f"{minutes // 60} Stunden"
            if minutes % 60 == 0 and minutes > 60
            else f"{minutes} Minuten"
        )
        text = (
            f"Der Verdichter ist in den letzten {span} {self.count(now)}-mal gestartet."
        )
        lengths = [
            str(max(1, round((end - start).total_seconds() / 60)))
            for start, end in self.runs
            if start and end and start > now - timedelta(minutes=minutes)
        ]
        if lengths:
            text += f" Laufzeiten: {', '.join(lengths[-6:])} Minuten."
        return text
