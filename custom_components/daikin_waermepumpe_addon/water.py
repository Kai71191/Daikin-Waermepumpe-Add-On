"""Warmwasser zur wärmsten Stunde oder zur PV-Spitze des Tages nachladen."""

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
    CONF_PV_PEAK,
    CONF_WATER_BUTTON,
    CONF_WATER_TARGET,
    CONF_WATER_TEMP,
    CONF_WEATHER,
    LOGGER,
    WATER,
)
from .schedule import hours_of, local_time, temperature_at, warmest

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
    """Plant einmal am Tag den besten Zeitpunkt und prüft dann die Temperatur."""

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        self.manager = manager
        # {"day", "warm_at", "warm_temp", "peak", "at", "temp", "pv", "done"}
        # warm_*: wärmste Stunde, peak: PV-Spitze, at und temp: geplanter Start
        # Ohne Vorhersage sind die Temperaturen None
        self.plan: dict[str, Any] | None = None
        # Ergebnis der letzten Prüfung: {"at", "code", "is", "target"}
        self.result: dict[str, Any] | None = None
        self.last_start: str | None = None
        # Vorhersage für heute, Stunde -> Temperatur; nur für die Karte
        self.curve: dict[str, float] = {}
        self._retry_at: datetime | None = None
        self._fetch_at: datetime | None = None
        # Höchste Außentemperatur seit Beginn der Prüfung
        self._highest: float | None = None

    def load(self, data: dict[str, Any]) -> None:
        """Gespeicherten Stand übernehmen."""
        self.plan = data.get("plan")
        if self.plan and "warm_at" not in self.plan:
            # Gespeichert von einer Version ohne PV-Spitze
            self.plan |= {
                "warm_at": self.plan["at"],
                "warm_temp": self.plan["temp"],
                "peak": None,
                "pv": False,
            }
        self.curve = data.get("curve") or {}
        self.result = data.get("result")
        self.last_start = data.get("last_start")

    @callback
    def data(self) -> dict[str, Any]:
        """Stand zum Speichern."""
        return {
            "plan": self.plan,
            "result": self.result,
            "last_start": self.last_start,
            "curve": self.curve,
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
            "outside": self.manager.number(CONF_OUTDOOR),
            "curve": dict(self.curve),
            "peak": self._shown_peak(now),
        }

    def _shown_peak(self, now: datetime) -> str | None:
        """PV-Spitze für die Karte, auch wenn für heute schon entschieden ist."""
        if known := (self.today(now) or {}).get("peak"):
            return known
        peak = self._peak(dt_util.as_local(now).date())
        return dt_util.as_utc(peak).isoformat() if peak else None

    def today(self, now: datetime) -> dict[str, Any] | None:
        """Plan für heute, solange die Funktion eingeschaltet ist."""
        day = dt_util.as_local(now).date().isoformat()
        if not self.settings["enabled"] or not self.plan or self.plan["day"] != day:
            return None
        return dict(self.plan)

    def warmest_text(self, now: datetime) -> str | None:
        """Uhrzeit, zu der es heute voraussichtlich am wärmsten ist."""
        plan = self.today(now)
        if not plan:
            return None
        at = datetime.fromisoformat(plan["warm_at"])
        text = dt_util.as_local(at).strftime("%H:%M")
        return text if plan["warm_temp"] is not None else f"{text} (ohne Vorhersage)"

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
        """Besten Zeitpunkt bestimmen und dann prüfen."""
        if not self.settings["enabled"]:
            return
        day = dt_util.as_local(now).date()
        zone = dt_util.get_default_time_zone()
        start = local_time(day, self.settings["from"], zone)
        end = local_time(day, self.settings["to"], zone)
        if self.plan and self.plan["day"] != day.isoformat():
            self.plan = None
            self.curve = {}
        if now < end and self._forecast_due(now):
            await self._async_plan(day, start, end, now)
        elif not self.curve:
            await self._async_curve(day, now)
        self._choose(day, start, end, now)
        plan = self.plan
        if plan is None or plan["done"] or now < start:
            return
        if self._retry_at and now < self._retry_at:
            return
        if now >= self._planned(plan):
            code, final = await self._async_check(plan, now, end)
        elif self._warm_already(plan, now):
            code, final = await self._async_start(now, "early")
        else:
            return
        if now >= end:
            final = True
        if final or not self.result or self.result["code"] != code:
            self.result = {
                "at": now.isoformat(),
                "code": code,
                "is": self.manager.number(CONF_WATER_TEMP),
                "target": self.manager.number(CONF_WATER_TARGET),
                "outside": self.manager.number(CONF_OUTDOOR),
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
            forecast = await self._async_forecast(eid)
            found = warmest(forecast, start, end, now)
            # Vergangene Stunden fehlen in neuen Vorhersagen, sie bleiben stehen
            self.curve = {**self.curve, **hours_of(forecast, day)}
        self._fetch_at = now + (REFRESH if found or not eid else RETRY)
        if found is None:
            if self.plan or (eid and now < start):
                return
            found = start + (end - start) / 2, None
        warm = {"warm_at": found[0].isoformat(), "warm_temp": found[1]}
        if self.plan:
            # Den geplanten Start passt danach _choose an
            self.plan |= warm
            return
        self.plan = {
            "day": day.isoformat(),
            **warm,
            "peak": None,
            "at": warm["warm_at"],
            "temp": found[1],
            "pv": False,
            "done": False,
        }
        self._highest = None
        self.manager.save()

    def _peak(self, day: date) -> datetime | None:
        """Heutige PV-Spitze, als Zeitstempel oder Uhrzeit."""
        if not (state := self.manager.state(CONF_PV_PEAK)):
            return None
        zone = dt_util.get_default_time_zone()
        if at := dt_util.parse_datetime(state):
            at = at if at.tzinfo else at.replace(tzinfo=zone)
            return at if at.astimezone(zone).date() == day else None
        clock = dt_util.parse_time(state)
        return datetime.combine(day, clock, tzinfo=zone) if clock else None

    def _choose(self, day: date, start: datetime, end: datetime, now: datetime) -> None:
        """PV-Spitze statt der wärmsten Stunde nehmen, wenn sie warm genug ist."""
        plan = self.plan
        if plan is None or plan["done"] or now >= self._planned(plan):
            return
        if peak := self._peak(day):
            # Gemerkt, falls die Prognose später kurz ausfällt
            plan["peak"] = dt_util.as_utc(peak).isoformat()
        chosen = {"at": plan["warm_at"], "temp": plan["warm_temp"], "pv": False}
        if self.settings["pv"] and self.manager.entities[CONF_PV_PEAK] and plan["peak"]:
            at = datetime.fromisoformat(plan["peak"])
            temp = temperature_at(self.curve, at)
            if (start <= at < end and at + timedelta(hours=1) > now) and (
                plan["warm_temp"] is None
                or (
                    temp is not None
                    and round(plan["warm_temp"] - temp, 1) <= self.settings["pv_colder"]
                )
            ):
                chosen = {"at": plan["peak"], "temp": temp, "pv": True}
        if any(plan[key] != value for key, value in chosen.items()):
            plan |= chosen
            self._highest = None
            self.manager.save()

    async def _async_curve(self, day: date, now: datetime) -> None:
        """Kurve für die Karte nachholen, etwa nach einer Installation am Abend."""
        eid = self.manager.entities[CONF_WEATHER]
        if not eid or (self._fetch_at and now < self._fetch_at):
            return
        self._fetch_at = now + RETRY
        self.curve = hours_of(await self._async_forecast(eid), day)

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
        if manager.compressor.break_:
            # In Bereitschaft macht die Wärmepumpe kein Warmwasser
            return "standby", False
        if not self._warm_outside(plan, now, end):
            return ("cold", True) if now >= end else ("outdoor", False)
        if round(target - current, 2) < self.settings["diff"]:
            return "warm", True
        if manager.switch_state(CONF_HEATER):
            # Hört der Heizstab vorher auf, übernimmt die Wärmepumpe doch noch.
            return "heater", False
        if now >= end:
            return "missed", True
        return await self._async_start(now, "started")

    async def _async_start(self, now: datetime, code: str) -> tuple[str, bool]:
        if not await self.manager.async_press_water():
            self._retry_at = now + timedelta(minutes=1)
            return "failed", False
        self.last_start = now.isoformat()
        return code, True

    def _warm_already(self, plan: dict[str, Any], now: datetime) -> bool:
        """Ob vor der geplanten Stunde gestartet werden darf.

        Auf die PV-Spitze wird immer gewartet, sonst fehlt der Strom vom Dach.
        Ansonsten muss es draußen mindestens so warm sein wie vorhergesagt und das
        Warmwasser weit genug unter dem Soll liegen.
        """
        manager = self.manager
        outside = manager.number(CONF_OUTDOOR)
        current = manager.number(CONF_WATER_TEMP)
        target = manager.number(CONF_WATER_TARGET)
        if (
            not self.settings["early"]
            or plan["pv"]
            or None in (plan["temp"], outside, current, target)
            or manager.state(CONF_WATER_BUTTON) in (None, STATE_UNAVAILABLE)
            or manager.switch_state(CONF_HEATER)
            or manager.compressor.break_
            or (manager.heater.active(now) and not self.settings["in_season"])
        ):
            return False
        return (
            outside >= plan["temp"]
            and round(target - current, 2) >= self.settings["diff"]
        )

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
        if outside >= plan["temp"] - self.settings["tolerance"] or (
            self.settings["fallback"]
            and (self._highest - outside >= FALLING or now >= end - LAST_CALL)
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

    def card_data(self, now: datetime) -> dict[str, Any]:
        """Alles für die Warmwasser-Karte."""
        manager, settings = self.manager, self.settings
        day = dt_util.as_local(now).date()
        zone = dt_util.get_default_time_zone()
        target = manager.number(CONF_WATER_TARGET)
        plan = self.today(now) or {}
        peak = self._shown_peak(now)
        result = self.result
        if result and result["at"] < local_time(day, "00:00", zone).isoformat():
            result = None
        return {
            "enabled": settings["enabled"],
            "current": manager.number(CONF_WATER_TEMP),
            "current_entity": manager.entities[CONF_WATER_TEMP],
            "target": target,
            "limit": None if target is None else target - settings["diff"],
            "outside": manager.number(CONF_OUTDOOR),
            "outside_entity": manager.entities[CONF_OUTDOOR],
            "expected": plan.get("temp"),
            "at": plan.get("at"),
            "done": plan.get("done", False),
            "compare": settings["compare"],
            "tolerance": settings["tolerance"],
            "early": settings["early"] and not plan.get("pv"),
            "pv": plan.get("pv", False),
            "pv_enabled": settings["pv"] and bool(manager.entities[CONF_PV_PEAK]),
            "pv_at": peak,
            "pv_expected": temperature_at(self.curve, datetime.fromisoformat(peak))
            if peak
            else None,
            "pv_colder": settings["pv_colder"],
            "warm_at": plan.get("warm_at"),
            "warm_expected": plan.get("warm_temp"),
            "result": result,
            "from": local_time(day, settings["from"], zone).isoformat(),
            "to": local_time(day, settings["to"], zone).isoformat(),
            "day_start": local_time(day, "00:00", zone).isoformat(),
            "day_end": local_time(day + timedelta(days=1), "00:00", zone).isoformat(),
            "curve": sorted(self.curve.items()),
        }
