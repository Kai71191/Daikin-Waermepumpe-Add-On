"""Wärmepumpe über den Kontakt des Raumthermostats sperren.

Geschaltet wird nur an den Schaltpunkten. Wer zwischendurch von Hand schaltet,
wird bis zum nächsten Schaltpunkt nicht überstimmt.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .const import CONF_CONTACT, LOCK
from .schedule import Window, lock_windows

if TYPE_CHECKING:
    from .manager import AddonManager


class LockControl:
    """Kontakt ein: gesperrt. Kontakt aus: freigegeben."""

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        self.manager = manager
        # Zuletzt geschalteter Soll-Zustand
        self.applied: bool | None = None

    def load(self, data: dict[str, Any]) -> None:
        """Gespeicherten Stand übernehmen."""
        self.applied = data.get("applied")

    @callback
    def data(self) -> dict[str, Any]:
        """Stand zum Speichern."""
        return {"applied": self.applied}

    @property
    def settings(self) -> dict[str, Any]:
        """Einstellungen."""
        return self.manager.settings[LOCK]

    @callback
    def settings_changed(self, changes: dict[str, Any]) -> None:
        """Nichts vorzubereiten, geprüft wird sofort danach."""

    def _windows(self, now: datetime) -> list[Window]:
        today = dt_util.as_local(now).date()
        return lock_windows(
            self.settings["lock"],
            self.settings["release"],
            [today + timedelta(days=offset) for offset in (-1, 0, 1)],
            dt_util.get_default_time_zone(),
        )

    def wanted(self, now: datetime) -> bool:
        """Ob jetzt gesperrt sein soll."""
        return self.settings["enabled"] and any(
            start <= now < end for start, end in self._windows(now)
        )

    def next_times(self, now: datetime) -> tuple[datetime | None, datetime | None]:
        """Nächste Sperre und nächste Freigabe."""
        if not self.settings["enabled"]:
            return None, None
        windows = self._windows(now)
        return (
            min((start for start, _ in windows if start > now), default=None),
            min((end for _, end in windows if end > now), default=None),
        )

    def snapshot(self, now: datetime) -> dict[str, Any]:
        """Angezeigter Stand."""
        return {
            "locked": self.manager.switch_state(CONF_CONTACT),
            "next": self.next_times(now),
        }

    async def async_update(self, now: datetime) -> None:
        """Am Schaltpunkt schalten."""
        if not self.settings["enabled"]:
            await self.async_release()
            return
        wanted = self.wanted(now)
        if wanted != self.applied and await self._async_apply(wanted):
            self.applied = wanted
            self.manager.save()

    async def async_release(self) -> None:
        """Eine eigene Sperre aufheben, sonst nichts anfassen."""
        if self.applied and not await self._async_apply(False):
            return
        if self.applied is not None:
            self.applied = None
            self.manager.save()

    async def _async_apply(self, wanted: bool) -> bool:
        current = self.manager.switch_state(CONF_CONTACT)
        if current is None:
            return False
        return current is wanted or await self.manager.async_switch(
            CONF_CONTACT, wanted
        )
