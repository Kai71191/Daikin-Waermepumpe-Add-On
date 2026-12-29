"""An heißen Tagen kühlen.

Gestartet wird höchstens einmal am Tag. Wer danach von Hand einen anderen Modus
wählt, wird nicht überstimmt.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .const import CONF_DAY_TEMP, CONF_MODE, COOLING, MODE_COOLING
from .schedule import local_time

if TYPE_CHECKING:
    from .manager import AddonManager


class CoolingControl:
    """Stellt den Betriebsmodus auf Kühlen und am Ende wieder zurück."""

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        self.manager = manager
        self.code = "outside"
        # Tag, an dem zuletzt gestartet wurde
        self._day: str | None = None
        # Von der Integration gestartet und noch nicht beendet
        self.own = False
        # Zuletzt innerhalb der Kühlzeit: Das Ende steht noch aus
        self._open = False

    def load(self, data: dict[str, Any]) -> None:
        """Gespeicherten Stand übernehmen."""
        self._day = data.get("day")
        self.own = data.get("own", False)
        self._open = data.get("open", False)

    @callback
    def data(self) -> dict[str, Any]:
        """Stand zum Speichern."""
        return {"day": self._day, "own": self.own, "open": self._open}

    def snapshot(self, now: datetime) -> dict[str, Any]:
        """Angezeigter Stand."""
        return {
            "code": self.code,
            "options": self.options,
            "temperature": self.manager.number(CONF_DAY_TEMP),
        }

    @property
    def settings(self) -> dict[str, Any]:
        """Einstellungen."""
        return self.manager.settings[COOLING]

    @property
    def options(self) -> list[str]:
        """Modi, die die Wärmepumpe anbietet."""
        eid = self.manager.entities[CONF_MODE]
        state = self.manager.hass.states.get(eid) if eid else None
        return list(state.attributes.get("options") or []) if state else []

    @callback
    def settings_changed(self, changes: dict[str, Any]) -> None:
        """Nichts vorzubereiten, geprüft wird sofort danach."""

    async def async_update(self, now: datetime) -> None:
        """Zur Kühlzeit starten, danach zurückstellen."""
        settings = self.settings
        if not settings["enabled"]:
            self.code = "disabled"
            await self.async_release()
            return
        mode = self.manager.state(CONF_MODE)
        if mode in (None, STATE_UNAVAILABLE, STATE_UNKNOWN):
            self.code = "unavailable"
            return
        day = dt_util.as_local(now).date()
        zone = dt_util.get_default_time_zone()
        start = local_time(day, settings["from"], zone)
        end = local_time(day, settings["to"], zone)
        if not start <= now < end:
            self.code = "outside"
            if self._open and (
                mode != MODE_COOLING or await self._async_select(settings["after"])
            ):
                self._open = self.own = False
                self.manager.save()
            return
        if not self._open:
            self._open = True
            self.manager.save()
        if mode == MODE_COOLING:
            self.code = "cooling"
        elif self._day == day.isoformat():
            self.code = "manual"
        elif (temperature := self.manager.number(CONF_DAY_TEMP)) is None:
            self.code = "sensor"
        elif temperature <= settings["above"]:
            self.code = "cool"
        elif await self._async_select(MODE_COOLING):
            self.code = "cooling"
            self._day = day.isoformat()
            self.own = True
            self.manager.save()
        else:
            self.code = "failed"

    async def _async_select(self, option: str) -> bool:
        return await self.manager.async_call(
            CONF_MODE, "select_option", {"option": option}
        )

    async def async_release(self) -> None:
        """Selbst gestartetes Kühlen beenden, sonst nichts anfassen."""
        if self.own and self.manager.state(CONF_MODE) == MODE_COOLING:
            if not await self._async_select(self.settings["after"]):
                return
        if self.own or self._open:
            self.own = self._open = False
            self.manager.save()
