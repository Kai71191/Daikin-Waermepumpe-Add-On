"""Heizstab im gewählten Zeitraum mit PV-Überschuss betreiben."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .const import (
    CONF_GRID,
    CONF_HEATER,
    CONF_SOC,
    CONF_WATER_TARGET,
    CONF_WATER_TEMP,
    HEATER,
)
from .schedule import in_season, season_dates

if TYPE_CHECKING:
    from .manager import AddonManager

# Ohne Temperatur oder Netzleistung schaltet der Heizstab danach aus
SENSOR_LOST = timedelta(minutes=5)
# Von Hand ausgeschaltet: So lange wartet die Automatik
MANUAL_PAUSE = timedelta(hours=1)
# Frühestens danach wird derselbe Befehl wiederholt
RESEND = timedelta(minutes=1)


class HeaterControl:
    """Schaltet den Heizstab und senkt auf Wunsch das Soll der Wärmepumpe."""

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        self.manager = manager
        self.code = "surplus"
        # Von der Integration eingeschaltet
        self.own = False
        self.paused_until: datetime | None = None
        # Soll der Wärmepumpe vor dem Absenken, None: nicht abgesenkt
        self.saved_target: float | None = None
        self._lowered_to: float | None = None
        self._surplus_since: datetime | None = None
        self._draw_since: datetime | None = None
        self._lost_since: datetime | None = None
        self._sent: tuple[bool, datetime] | None = None

    def load(self, data: dict[str, Any]) -> None:
        """Gespeicherten Stand übernehmen."""
        self.own = data.get("own", False)
        self.saved_target = data.get("saved_target")
        self._lowered_to = data.get("lowered_to")
        if paused := data.get("paused_until"):
            self.paused_until = dt_util.parse_datetime(paused)

    @callback
    def data(self) -> dict[str, Any]:
        """Stand zum Speichern."""
        return {
            "own": self.own,
            "saved_target": self.saved_target,
            "lowered_to": self._lowered_to,
            "paused_until": self.paused_until and self.paused_until.isoformat(),
        }

    def snapshot(self, now: datetime) -> dict[str, Any]:
        """Angezeigter Stand."""
        return {
            "code": self.code,
            "paused_until": self.paused_until,
            "season": self.season_dates(now),
        }

    @property
    def settings(self) -> dict[str, Any]:
        """Einstellungen."""
        return self.manager.settings[HEATER]

    def in_season(self, now: datetime) -> bool:
        """Ob der Heizstab heute laufen darf."""
        if not self.settings["limit_season"]:
            return True
        day = dt_util.as_local(now).date()
        return in_season(self.settings["start"], self.settings["end"], day)

    def season_dates(self, now: datetime) -> tuple[date, date]:
        """Laufender oder nächster Zeitraum mit Jahr."""
        return season_dates(
            self.settings["start"], self.settings["end"], dt_util.as_local(now).date()
        )

    def active(self, now: datetime) -> bool:
        """Ob der Heizstab zurzeit für das Warmwasser zuständig ist."""
        return (
            self.manager.ready(HEATER)
            and self.settings["enabled"]
            and self.in_season(now)
        )

    @callback
    def settings_changed(self, changes: dict[str, Any]) -> None:
        """Wartezeiten mit den neuen Grenzen neu beginnen."""
        if {"surplus", "draw"} & set(changes):
            self._surplus_since = self._draw_since = None
        if changes.get("enabled"):
            self.paused_until = None

    # ------------------------------------------------------------ Ereignisse

    @callback
    def mark(self, now: datetime) -> None:
        """Merken, seit wann Überschuss, Netzbezug oder ein Ausfall besteht."""
        power = self.manager.number(CONF_GRID)
        settings = self.settings
        # Einspeisung ist negativ
        surplus = power is not None and power <= -settings["surplus"]
        draw = power is not None and power > settings["draw"]
        lost = power is None or self.manager.number(CONF_WATER_TEMP) is None
        self._surplus_since = (self._surplus_since or now) if surplus else None
        self._draw_since = (self._draw_since or now) if draw else None
        self._lost_since = (self._lost_since or now) if lost else None

    @callback
    def switched(self, before: str | None, after: str | None, now: datetime) -> None:
        """Schalten von Hand erkennen."""
        # Eigener Befehl der letzten Minute, sonst None
        ours = None
        if self._sent and now - self._sent[1] < RESEND:
            ours = self._sent[0]
        if before == STATE_ON and after == STATE_OFF:
            if ours is not False:
                self.paused_until = now + MANUAL_PAUSE
            self.own = False
            self.manager.save()
        elif before == STATE_OFF and after == STATE_ON and ours is not True:
            self.own = False
            self.paused_until = None
            self.manager.save()

    # --------------------------------------------------------------- Prüfung

    async def async_update(self, now: datetime) -> None:
        """Soll-Zustand bestimmen und schalten."""
        self.mark(now)
        if self.paused_until and now >= self.paused_until:
            self.paused_until = None
        await self._async_target(self.active(now) and self.settings["lower"])
        is_on = self.manager.switch_state(CONF_HEATER)
        if is_on is None:
            self.code = "unavailable"
        elif is_on:
            if reason := self._stop_reason(now):
                self.code = reason
                if await self._async_send(False, now):
                    self.own = False
                    self.manager.save()
            else:
                self.code = "heating"
        else:
            self.code = self._wait_reason(now) or "heating"
            if self.code == "heating" and await self._async_send(True, now):
                self.own = True
                self.manager.save()

    def _stop_reason(self, now: datetime) -> str | None:
        settings = self.settings
        if not settings["enabled"]:
            return "disabled" if self.own else None
        water = self.manager.number(CONF_WATER_TEMP)
        if water is not None and water >= settings["off_above"]:
            return "warm"
        if not self.in_season(now):
            # Außerhalb des Zeitraums bleibt ein von Hand gestarteter Stab an.
            return "season" if self.own else None
        if self._lost_since and now - self._lost_since >= SENSOR_LOST:
            return "sensor"
        if self._draw_since and now - self._draw_since >= self._delay:
            if not self._battery_reaches("soc_off"):
                return "draw"
        return None

    def _wait_reason(self, now: datetime) -> str | None:
        settings = self.settings
        if not settings["enabled"]:
            return "disabled"
        if not self.in_season(now):
            return "season"
        if self.paused_until:
            return "paused"
        water = self.manager.number(CONF_WATER_TEMP)
        if water is None or self.manager.number(CONF_GRID) is None:
            return "sensor"
        if water >= settings["on_below"]:
            return "warm"
        if self._surplus_since is None:
            return "surplus"
        if self._uses_battery and not self._battery_reaches("soc_min"):
            return "soc"
        if now - self._surplus_since < self._delay:
            return "waiting"
        return None

    @property
    def _uses_battery(self) -> bool:
        return bool(self.manager.entities[CONF_SOC]) and self.settings["use_soc"]

    def _battery_reaches(self, limit: str) -> bool:
        """Ob der Akku beachtet wird und mindestens diesen Stand hat."""
        if not self._uses_battery:
            return False
        soc = self.manager.number(CONF_SOC)
        return soc is not None and soc >= self.settings[limit]

    @property
    def _delay(self) -> timedelta:
        return timedelta(seconds=self.settings["delay"])

    async def _async_send(self, on: bool, now: datetime) -> bool:
        if self._sent and self._sent[0] is on and now - self._sent[1] < RESEND:
            return False
        self._sent = (on, now)
        return await self.manager.async_switch(CONF_HEATER, on)

    async def async_release(self) -> None:
        """Selbst eingeschalteten Heizstab ausschalten."""
        if self.own and self.manager.switch_state(CONF_HEATER):
            self._sent = (False, dt_util.utcnow())
            if await self.manager.async_switch(CONF_HEATER, False):
                self.own = False

    # ------------------------------------------------------- Soll absenken

    async def _async_target(self, lower: bool) -> None:
        """Soll der Wärmepumpe im Zeitraum absenken und danach zurückstellen."""
        manager = self.manager
        if not manager.entities[CONF_WATER_TARGET]:
            return
        if (current := manager.number(CONF_WATER_TARGET)) is None:
            return
        if lower:
            before = current if self.saved_target is None else self.saved_target
            goal = min(self.settings["lower_to"], before)
            if goal == self._lowered_to or (
                self.saved_target is None and goal == before
            ):
                return
            if await manager.async_set_target(goal):
                self.saved_target, self._lowered_to = before, goal
                manager.save()
        else:
            await self.async_restore_target()

    async def async_restore_target(self) -> None:
        """Abgesenktes Soll zurückstellen."""
        if self.saved_target is None or not self.manager.entities[CONF_WATER_TARGET]:
            return
        if await self.manager.async_set_target(self.saved_target):
            self.saved_target = self._lowered_to = None
            self.manager.save()
