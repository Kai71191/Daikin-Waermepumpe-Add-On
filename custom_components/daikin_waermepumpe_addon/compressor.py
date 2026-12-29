"""Verdichterstarts zählen, Takten melden und auf Wunsch unterbrechen."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .const import COMPRESSOR, CONF_COMPRESSOR, CONF_MODE, CONF_OPERATION

if TYPE_CHECKING:
    from .manager import AddonManager

KEEP = timedelta(hours=26)
STANDBY = "standby"
# So lange darf die Wärmepumpe brauchen, um den neuen Modus zurückzumelden
SETTLE = timedelta(minutes=1)
# In diesen Modi wird nicht unterbrochen: Kühlen steuert der Kühlbetrieb, und im
# Sommerbetrieb läuft der Verdichter nur für Warmwasser.
_KEEP_MODES = ("standby", "bereitschaft", "cooling", "kühlen", "summer", "sommer")
# Warmwasser und Abtauen erst zu Ende bringen
_BUSY = ("water", "wasser", "dhw", "defrost", "abtau")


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
        # Laufende Unterbrechung: {"at", "until", "mode"}; mode kommt danach zurück
        self.break_: dict[str, Any] | None = None
        # Ende der letzten Unterbrechung. Frühere Starts lösen keine neue aus.
        self._resumed: datetime | None = None

    def load(self, data: dict[str, Any]) -> None:
        """Gespeicherten Stand übernehmen."""
        self.runs = [
            [dt_util.parse_datetime(start), end and dt_util.parse_datetime(end)]
            for start, end in data.get("runs", [])
        ]
        self._last = data.get("last")
        if alert := data.get("last_alert"):
            self.last_alert = dt_util.parse_datetime(alert)
        self.break_ = data.get("break")
        if resumed := data.get("resumed"):
            self._resumed = dt_util.parse_datetime(resumed)

    @callback
    def data(self) -> dict[str, Any]:
        """Stand zum Speichern."""
        return {
            "runs": [
                [moment and moment.isoformat() for moment in run] for run in self.runs
            ],
            "last": self._last,
            "last_alert": self.last_alert and self.last_alert.isoformat(),
            "break": self.break_,
            "resumed": self._resumed and self._resumed.isoformat(),
        }

    def snapshot(self, now: datetime) -> dict[str, Any]:
        """Angezeigter Stand."""
        return {
            "count": self.count(now),
            "today": self.today(now),
            "cycling": self.cycling(now),
            "last_alert": self.last_alert,
            "break": self.break_,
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
        if self.manager.entities[CONF_MODE]:
            await self._async_break(now)
        if not self.settings["notify"] or not self.cycling(now):
            return
        pause = timedelta(hours=self.settings["pause"])
        if self.last_alert and now - self.last_alert < pause:
            return
        self.last_alert = now
        self.manager.save()
        await self.manager.async_notify("Wärmepumpe taktet", self.message(now))

    # ---------------------------------------------------------- Unterbrechung

    @property
    def standby_until(self) -> datetime | None:
        """Ende der laufenden Unterbrechung."""
        return datetime.fromisoformat(self.break_["until"]) if self.break_ else None

    def _can_break(self) -> bool:
        """Ob Bereitschaft gewünscht ist und zum Modus passt."""
        mode = self.manager.state(CONF_MODE)
        return (
            self.settings["enabled"]
            and self.settings["standby"]
            and bool(self.manager.entities[CONF_MODE])
            and mode not in (None, STATE_UNAVAILABLE, STATE_UNKNOWN)
            and mode.casefold() not in _KEEP_MODES
        )

    async def _async_break(self, now: datetime) -> None:
        """Bei Takten in Bereitschaft schalten und danach zurück."""
        manager = self.manager
        mode = manager.state(CONF_MODE)
        standby = manager.cooling.option(STANDBY)
        if self.break_:
            if mode in (None, STATE_UNAVAILABLE, STATE_UNKNOWN):
                return
            settled = now - datetime.fromisoformat(self.break_["at"]) >= SETTLE
            if settled and mode != standby:
                # Von Hand oder durch den Kühlbetrieb umgestellt: so lassen
                self._end_break(now)
            elif (
                now >= datetime.fromisoformat(self.break_["until"])
                or not self.settings["enabled"]
                or not self.settings["standby"]
            ):
                await self.async_resume(now)
            return
        since = now - timedelta(minutes=self.settings["minutes"])
        if self._resumed:
            since = max(since, self._resumed)
        if (
            not self._can_break()
            or self._starts_since(since) < self.settings["starts"]
            # Einen laufenden Verdichter nicht abwürgen, er stoppt gleich selbst
            or manager.switch_state(CONF_COMPRESSOR) is not False
            or any(w in (manager.state(CONF_OPERATION) or "").casefold() for w in _BUSY)
        ):
            return
        if await manager.async_set_mode(standby):
            until = now + timedelta(minutes=self.settings["standby_minutes"])
            self.break_ = {
                "at": now.isoformat(),
                "until": until.isoformat(),
                "mode": mode,
            }
            manager.save()

    @callback
    def _end_break(self, now: datetime) -> None:
        self.break_ = None
        self._resumed = now
        self.manager.save()

    async def async_resume(self, now: datetime) -> None:
        """Bereitschaft beenden und den vorherigen Modus wiederherstellen."""
        if self.break_ and await self.manager.async_set_mode(self.break_["mode"]):
            self._end_break(now)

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
        if self.break_ or self._can_break():
            text += (
                " Sobald er steht, geht die Wärmepumpe für"
                f" {self.settings['standby_minutes']} Minuten in Bereitschaft."
            )
        return text
