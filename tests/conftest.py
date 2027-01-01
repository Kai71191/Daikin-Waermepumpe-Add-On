"""Nachgebildete Anlage: Wärmepumpe, Heizstab, Stromzähler, Wetter."""

from datetime import timedelta

import custom_components.daikin_waermepumpe_addon  # noqa: F401

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

DOMAIN = "daikin_waermepumpe_addon"
OPTIONS = {
    "water_temp": "sensor.ww_ist",
    "water_target": "input_number.ww_soll",
    "water_button": "input_button.ww_start",
    "weather": "weather.ort",
    "outdoor": "sensor.aussen",
    "pv_peak": "sensor.pv_spitze",
    "heater": "input_boolean.heizstab",
    "grid": "sensor.netz",
    "soc": "sensor.akku",
    "compressor": "input_boolean.verdichter",
    "contact": "input_boolean.kontakt",
    "mode": "input_select.modus",
    "day_temp": "sensor.heute",
    "flow": "sensor.vorlauf",
    "thermal": "sensor.waerme",
    "electric": "sensor.strom",
    "operation": "sensor.betriebsart",
    "defrost_ta": "sensor.ta",
    "defrost_tb": "sensor.tb",
    "defrost_te": "sensor.te",
    "defrosting": "input_boolean.abtauen",
    "rooms": [
        {"name": "Bad", "etage": "Obergeschoss", "taupunkt": "sensor.bad_tp"},
        {"name": "Flur", "etage": "Erdgeschoss", "temperatur": "sensor.flur_t", "feuchte": "sensor.flur_f"},
    ],
    "notify": ["service:mobile_app_kai"],
}


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    """Eigene Integration laden."""


@pytest.fixture
def expected_lingering_timers():
    return True


class Plant:
    """Steuert Zeit und Zustände der Anlage."""

    def __init__(self, hass, freezer):
        self.hass, self.freezer = hass, freezer
        self.entry = None
        self.presses, self.messages = [], []
        self.hourly = {11: 3, 12: 5, 13: 7.5, 14: 7.9, 15: 7, 16: 6, 20: 12}
        self.forecast_ok, self.press_ok = True, True
        self.fetches = 0

    @property
    def m(self):
        return self.entry.runtime_data

    async def setup(self):
        hass = self.hass
        await hass.config.async_set_time_zone("Europe/Berlin")
        hass.config.language = "de"
        assert await async_setup_component(hass, "homeassistant", {})
        assert await async_setup_component(hass, "http", {})
        assert await async_setup_component(hass, "input_boolean", {
            "input_boolean": {k: {} for k in ("heizstab", "verdichter", "kontakt", "abtauen")}})
        assert await async_setup_component(hass, "input_number", {
            "input_number": {"ww_soll": {"min": 30, "max": 60, "step": 0.5, "initial": 48}}})
        assert await async_setup_component(hass, "input_select", {
            "input_select": {"modus": {"options": ["standby", "heating", "cooling", "summer"], "initial": "heating"}}})
        hass.states.async_set("input_button.ww_start", "unknown")
        self.set(ww_ist=50, netz=300, akku=80, aussen=7, heute=20,
                 vorlauf=22, waerme=0, strom=0, betriebsart="Bereitschaft",
                 bad_tp=12, flur_t=22, flur_f=50, ta=2, tb=1, pv_spitze="unknown")

        async def press(call):
            if not self.press_ok:
                raise HomeAssistantError("CAN-Bus antwortet nicht")
            self.presses.append(dt_util.now())

        async def forecast(call):
            self.fetches += 1
            if not self.forecast_ok:
                raise HomeAssistantError("nicht verfügbar")
            day = dt_util.start_of_local_day()
            items = [
                {"datetime": (day + timedelta(days=d, hours=h)).astimezone(dt_util.UTC).isoformat(),
                 "temperature": t + d * 20}
                for d in (0, 1) for h, t in self.hourly.items()]
            return {"weather.ort": {"forecast": items}}

        async def message(call):
            self.messages.append((dt_util.now(), call.data["title"], call.data["message"]))

        hass.services.async_register("input_button", "press", press)
        hass.services.async_register("weather", "get_forecasts", forecast,
                                     supports_response=SupportsResponse.ONLY)
        hass.services.async_register("notify", "mobile_app_kai", message)

    def warmest(self):
        return self.hass.states.get("sensor.warmwasser_nachladen_warmster_zeitpunkt_laut_vorhersage").state

    async def start(self, _without=(), **options):
        chosen = {k: v for k, v in (OPTIONS | options).items() if k not in _without}
        self.entry = MockConfigEntry(domain=DOMAIN, title="x", options=chosen)
        self.entry.add_to_hass(self.hass)
        assert await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self.hass.async_block_till_done()
        return self.m

    def set(self, **values):
        for name, value in values.items():
            self.hass.states.async_set(f"sensor.{name}", str(value))

    async def switch(self, name, on):
        await self.hass.services.async_call(
            "input_boolean", "turn_on" if on else "turn_off",
            {"entity_id": f"input_boolean.{name}"}, blocking=True)
        await self.hass.async_block_till_done()

    def on(self, name):
        return self.hass.states.get(f"input_boolean.{name}").state == "on"

    def mode(self):
        return self.hass.states.get("input_select.modus").state

    async def set_mode(self, option):
        await self.hass.services.async_call("input_select", "select_option",
            {"entity_id": "input_select.modus", "option": option}, blocking=True)
        await self.hass.async_block_till_done()

    def target(self):
        return float(self.hass.states.get("input_number.ww_soll").state)

    async def at(self, text):
        """Zu einer Ortszeit springen."""
        moment = dt_util.parse_datetime(text).replace(
            tzinfo=dt_util.get_default_time_zone())
        self.freezer.move_to(moment)
        async_fire_time_changed(self.hass, moment)
        await self.hass.async_block_till_done()

    async def wait(self, **delta):
        """Zeit in Schritten von zehn Sekunden vergehen lassen."""
        end = dt_util.utcnow() + timedelta(**delta)
        while (now := dt_util.utcnow()) < end:
            now = min(end, now + timedelta(seconds=10))
            self.freezer.move_to(now)
            async_fire_time_changed(self.hass, now)
            await self.hass.async_block_till_done()

    async def change(self, area, **changes):
        await self.m.async_update_settings(area, changes)
        await self.hass.async_block_till_done()

    async def reload(self):
        assert await self.hass.config_entries.async_reload(self.entry.entry_id)
        await self.hass.async_block_till_done()


@pytest.fixture
async def plant(hass, freezer):
    """Mittwoch, 30.12.2026, 9 Uhr: außerhalb der Heizstab-Zeit."""
    freezer.move_to("2026-12-30 08:00:00+00:00")
    plant = Plant(hass, freezer)
    await plant.setup()
    return plant


@pytest.fixture
async def summer(hass, freezer):
    """Mittwoch, 15.07.2026, 9 Uhr: in der Heizstab-Zeit."""
    freezer.move_to("2026-07-15 07:00:00+00:00")
    plant = Plant(hass, freezer)
    await plant.setup()
    return plant
