"""Warmwasser zur wärmsten Stunde des Tages mit der Wärmepumpe nachladen."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import (
    CONF_HEATER,
    CONF_OUTDOOR,
    CONF_WATER_BUTTON,
    CONF_WATER_TARGET,
    CONF_WATER_TEMP,
    CONF_WEATHER,
    LOGGER,
    WATER,
)
from .schedule import local_time, warmest

if TYPE_CHECKING:
    from .manager import AddonManager

# So oft wird die Vorhersage bis zur Prüfung aufgefrischt
REFRESH = timedelta(hours=1)
RETRY = timedelta(minutes=10)
# So viel Grad unter dem Höchstwert gilt als wieder fallend
FALLING = 0.5
# So lange vor Ende des Fensters wird nicht weiter gewartet
LAST_CALL = timedelta(minutes=10)
FETCH_TIMEOUT = 20


class WaterControl:
    """Plant einmal am Tag die wärmste Stunde und prüft dann die Temperatur."""

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        self.manager = manager
        # {"day", "at", "temp", "done"}; temp ist None ohne Vorhersage
        self.plan: dict[str, Any] | None = None
        # Ergebnis der letzten Prüfung: {"at", "code", "is", "target"}
        self.result: dict[str, Any] | None = None
        self.last_start: str | None = None
        self._retry_at: datetime | None = None
        self._fetch_at: datetime | None = None
        # Höchste Außentemperatur seit Beginn der Prüfung
        self._highest: float | None = None

    def load(self, data: dict[str, Any]) -> None:
        """Gespeicherten Stand übernehmen."""
        self.plan = data.get("plan")
        self.result = data.get("result")
        self.last_start = data.get("last_start")

    @callback
    def data(self) -> dict[str, Any]:
        """Stand zum Speichern."""
        return {
            "plan": self.plan,
            "result": self.result,
            "last_start": self.last_start,
        }

    def snapshot(self, now: datetime) -> dict[str, Any]:
        """Angezeigter Stand."""
        return {
            "warmest": self.warmest_text(now),
            "plan": self.today(now),
            "result": self.result,
            "last_start": self.last_start,
            "target": self.normal_target,
            "current": self.manager.number(CONF_WATER_TEMP),
        }

    def today(self, now: datetime) -> dict[str, Any] | None:
        """Plan für heute, solange die Funktion eingeschaltet ist."""
        day = dt_util.as_local(now).date().isoformat()
        if not self.settings["enabled"] or not self.plan or self.plan["day"] != day:
            return None
        return dict(self.plan)

    def warmest_text(self, now: datetime) -> str | None:
        """Uhrzeit, zu der es heute voraussichtlich am wärmsten ist."""
        plan = self.today(now)
        at = plan and dt_util.parse_datetime(plan["at"])
        if not plan or not at:
            return None
        text = dt_util.as_local(at).strftime("%H:%M")
        return text if plan["temp"] is not None else f"{text} (ohne Vorhersage)"

    @property
    def normal_target(self) -> float | None:
        """Soll der Wärmepumpe; während der Absenkung das Soll für danach."""
        if (saved := self.manager.heater.saved_target) is not None:
            return saved
        return self.manager.number(CONF_WATER_TARGET)

    async def async_set_normal_target(self, value: float) -> None:
        """Soll ändern; während der Absenkung gilt es erst danach."""
        heater = self.manager.heater
        if heater.saved_target is None:
            if not await self.manager.async_set_target(value):
                raise HomeAssistantError("Das Soll wurde nicht übernommen.")
            return
        heater.saved_target = value
        self.manager.save()
        self.manager.publish()

    @property
    def settings(self) -> dict[str, Any]:
        """Einstellungen."""
        return self.manager.settings[WATER]

    @callback
    def settings_changed(self, changes: dict[str, Any]) -> None:
        """Mit neuem Fenster neu planen, wenn heute noch nichts geprüft wurde."""
        self._retry_at = None
        if {"from", "to", "enabled"} & set(changes):
            self._fetch_at = None
            if self.plan and not self.plan["done"]:
                self.plan = None

    async def async_update(self, now: datetime) -> None:
        """Wärmste Stunde bestimmen und zu dieser Zeit prüfen."""
        if not self.settings["enabled"]:
            return
        day = dt_util.as_local(now).date()
        zone = dt_util.get_default_time_zone()
        start = local_time(day, self.settings["from"], zone)
        end = local_time(day, self.settings["to"], zone)
        if self.plan and self.plan["day"] != day.isoformat():
            self.plan = None
        if now < end and self._forecast_due(now):
            await self._async_plan(day, start, end, now)
        plan = self.plan
        if plan is None or plan["done"] or now < self._planned(plan):
            return
        if self._retry_at and now < self._retry_at:
            return
        code, final = await self._async_check(plan, now, end)
        if now >= end:
            final = True
        if final or not self.result or self.result["code"] != code:
            self.result = {
                "at": now.isoformat(),
                "code": code,
                "is": self.manager.number(CONF_WATER_TEMP),
                "target": self.manager.number(CONF_WATER_TARGET),
            }
            self.manager.save()
        plan["done"] = final

    @staticmethod
    def _planned(plan: dict[str, Any]) -> datetime:
        return datetime.fromisoformat(plan["at"])

    # --------------------------------------------------------------- Planung

    def _forecast_due(self, now: datetime) -> bool:
        """Ob die Vorhersage geholt oder aufgefrischt werden soll."""
        if self._fetch_at and now < self._fetch_at:
            return False
        plan = self.plan
        return plan is None or (not plan["done"] and now < self._planned(plan))

    async def _async_plan(
        self, day: date, start: datetime, end: datetime, now: datetime
    ) -> None:
        """Wärmste Stunde im Fenster; ohne Vorhersage dessen Mitte."""
        eid = self.manager.entities[CONF_WEATHER]
        found: tuple[datetime, float | None] | None = None
        if eid:
            found = warmest(await self._async_forecast(eid), start, end, now)
        self._fetch_at = now + (REFRESH if found or not eid else RETRY)
        if found is None:
            if self.plan or (eid and now < start):
                return
            found = start + (end - start) / 2, None
        planned = {
            "day": day.isoformat(),
            "at": found[0].isoformat(),
            "temp": found[1],
            "done": False,
        }
        if planned != self.plan:
            self.plan = planned
            self._highest = None
            self.manager.save()

    # --------------------------------------------------------------- Prüfung

    async def _async_check(
        self, plan: dict[str, Any], now: datetime, end: datetime
    ) -> tuple[str, bool]:
        """Ergebnis und ob es für heute endgültig ist."""
        manager = self.manager
        current = manager.number(CONF_WATER_TEMP)
        target = manager.number(CONF_WATER_TARGET)
        if (
            current is None
            or target is None
            or manager.state(CONF_WATER_BUTTON) in (None, STATE_UNAVAILABLE)
        ):
            return "sensor", False
        if manager.heater.active(now) and not self.settings["in_season"]:
            return "season", True
        if not self._warm_outside(plan, now, end):
            return "outdoor", False
        if round(target - current, 2) < self.settings["diff"]:
            return "warm", True
        if manager.switch_state(CONF_HEATER):
            # Hört der Heizstab vorher auf, übernimmt die Wärmepumpe doch noch.
            return "heater", False
        if now >= end:
            return "missed", True
        if not await manager.async_press_water():
            self._retry_at = now + timedelta(minutes=1)
            return "failed", False
        self.last_start = now.isoformat()
        return "started", True

    def _warm_outside(self, plan: dict[str, Any], now: datetime, end: datetime) -> bool:
        """Ob es draußen annähernd so warm ist wie vorhergesagt.

        Gewartet wird nur, wenn es kälter ist und noch wärmer werden kann. Fällt
        die Temperatur schon wieder, ist der wärmste Zeitpunkt vorbei.
        """
        outside = self.manager.number(CONF_OUTDOOR)
        if (
            not self.settings["compare"]
            or plan["temp"] is None
            or outside is None
            or plan.get("reached")
        ):
            return True
        self._highest = (
            outside if self._highest is None else max(outside, self._highest)
        )
        if (
            outside >= plan["temp"] - self.settings["tolerance"]
            or self._highest - outside >= FALLING
            or now >= end - LAST_CALL
        ):
            plan["reached"] = True
            self.manager.save()
            return True
        return False

    async def _async_forecast(self, eid: str) -> list[dict[str, Any]]:
        try:
            async with asyncio.timeout(FETCH_TIMEOUT):
                response = await self.manager.hass.services.async_call(
                    "weather",
                    "get_forecasts",
                    {ATTR_ENTITY_ID: eid, "type": "hourly"},
                    blocking=True,
                    return_response=True,
                )
        except (HomeAssistantError, vol.Invalid, TimeoutError) as err:
            LOGGER.warning("Keine Stundenvorhersage von %s: %s", eid, err)
            return []
        forecast = (response or {}).get(eid) or {}
        return forecast.get("forecast") or []  # type: ignore[union-attr,return-value]
