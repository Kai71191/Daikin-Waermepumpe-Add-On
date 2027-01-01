"""Nachladen zur PV-Spitze. Vorhersage: 12 Uhr 5, 13 Uhr 7,5, 14 Uhr 7,9, 15 Uhr 7, 16 Uhr 6 °C."""

from datetime import UTC, datetime

import pytest

from homeassistant.util import dt as dt_util

from custom_components.daikin_waermepumpe_addon.schedule import temperature_at

PLANNED = "sensor.warmwasser_nachladen_geplantes_nachladen"


def planned(plant):
    return plant.hass.states.get(PLANNED).state


async def begin(plant, peak, **settings):
    plant.set(ww_ist=44, pv_spitze=peak)
    await plant.start()
    if settings:
        await plant.change("water", **settings)
    return plant.m.water.plan


@pytest.mark.parametrize(("peak", "pv", "at", "temp"), [
    # 13:15 Uhr Ortszeit: 7,6 °C, also 0,3 K kälter
    ("2026-12-30T12:15:00+00:00", True, "2026-12-30T12:15:00+00:00", 7.6),
    # 12:30 Uhr: 6,2 °C und damit 1,7 K kälter
    ("2026-12-30T11:30:00+00:00", True, "2026-12-30T11:30:00+00:00", 6.2),
    # 12:00 Uhr: 2,9 K kälter, zu viel
    ("2026-12-30T11:00:00+00:00", False, "2026-12-30T13:00:00+00:00", 7.9),
    # Außerhalb der Ladezeit
    ("2026-12-30T09:30:00+00:00", False, "2026-12-30T13:00:00+00:00", 7.9),
    # Prognose von gestern oder gar keine
    ("2026-12-29T12:15:00+00:00", False, "2026-12-30T13:00:00+00:00", 7.9),
    ("unavailable", False, "2026-12-30T13:00:00+00:00", 7.9),
    # Uhrzeit und Zeit ohne Zone gelten als Ortszeit
    ("13:15:00", True, "2026-12-30T12:15:00+00:00", 7.6),
    ("2026-12-30 13:15:00", True, "2026-12-30T12:15:00+00:00", 7.6)])
async def test_choice(plant, peak, pv, at, temp):
    plan = await begin(plant, peak)
    assert (plan["pv"], plan["at"], plan["temp"]) == (pv, at, temp)
    assert planned(plant) == at and plant.warmest() == "14:00"


async def test_starts_at_the_peak_and_not_before(plant):
    plant.set(aussen=9)
    await begin(plant, "2026-12-30T12:15:00+00:00")
    # Ohne PV wäre schon ab 11 Uhr vorzeitig gestartet worden
    await plant.at("2026-12-30 13:14:50")
    assert not plant.presses
    await plant.at("2026-12-30 13:15:00")
    assert len(plant.presses) == 1 and plant.m.water.result["code"] == "started"
    await plant.at("2026-12-30 14:00:00")
    await plant.wait(minutes=10)
    assert len(plant.presses) == 1


async def test_settings(plant):
    plan = await begin(plant, "2026-12-30T11:00:00+00:00")
    assert not plan["pv"]
    await plant.change("water", pv_colder=3)
    assert plant.m.water.plan["pv"] and planned(plant) == "2026-12-30T11:00:00+00:00"
    await plant.change("water", pv=False)
    assert not plant.m.water.plan["pv"] and planned(plant) == "2026-12-30T13:00:00+00:00"


async def test_peak_moves_and_drops_out(plant):
    await begin(plant, "2026-12-30T12:15:00+00:00")
    plant.set(pv_spitze="2026-12-30T12:45:00+00:00")
    await plant.hass.async_block_till_done()
    assert planned(plant) == "2026-12-30T12:45:00+00:00"
    plant.set(pv_spitze="unavailable")
    await plant.at("2026-12-30 12:30:00")
    assert planned(plant) == "2026-12-30T12:45:00+00:00"
    await plant.reload()
    assert planned(plant) == "2026-12-30T12:45:00+00:00"
    # Ab dem geplanten Start steht die Zeit fest
    plant.set(aussen=3)
    await plant.at("2026-12-30 13:45:10")
    plant.set(pv_spitze="2026-12-30T14:30:00+00:00")
    await plant.wait(minutes=1)
    assert planned(plant) == "2026-12-30T12:45:00+00:00" and plant.m.water.result["code"] == "outdoor"


async def test_new_day_needs_a_new_peak(plant):
    await begin(plant, "2026-12-30T12:15:00+00:00")
    await plant.at("2026-12-31 00:00:10")
    assert not plant.m.water.plan["pv"] and plant.m.water.plan["peak"] is None
    plant.set(pv_spitze="2026-12-31T12:20:00+00:00")
    await plant.hass.async_block_till_done()
    assert planned(plant) == "2026-12-31T12:20:00+00:00"


async def test_without_weather_the_peak_replaces_the_middle(plant):
    plant.set(ww_ist=44, pv_spitze="2026-12-30T11:30:00+00:00")
    await plant.start(_without=["weather"])
    await plant.at("2026-12-30 12:29:50")
    assert not plant.presses
    await plant.at("2026-12-30 12:30:00")
    assert len(plant.presses) == 1


async def test_plan_of_an_older_version(plant):
    await begin(plant, "unknown")
    water = plant.m.water
    water.load({"plan": {"day": "2026-12-30", "at": "2026-12-30T13:00:00+00:00", "temp": 7.9, "done": False}})
    assert water.plan["warm_at"] == water.plan["at"] and water.plan["pv"] is False


async def test_card(plant, hass, hass_ws_client):
    await begin(plant, "2026-12-30T12:15:00+00:00")
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "daikin_waermepumpe_addon/water"})
    await client.receive_json()
    data = (await client.receive_json())["event"]
    assert (data["pv"], data["pv_enabled"], data["early"]) == (True, True, False)
    assert (data["pv_expected"], data["warm_expected"], data["expected"]) == (7.6, 7.9, 7.6)


@pytest.mark.parametrize("time", ["13:50", "18:30"])
async def test_peak_is_shown_when_today_is_already_decided(plant, hass, time):
    """Entität erst am Nachmittag zugeordnet: Die Linie fehlt trotzdem nicht."""
    plant.set(ww_ist=44, aussen=12, pv_spitze="2026-12-30T11:30:00+00:00")
    await plant.start(_without=["pv_peak"])
    await plant.at("2026-12-30 11:00:00")
    assert plant.m.water.result["code"] == "early"
    await plant.at(f"2026-12-30 {time}:00")
    hass.config_entries.async_update_entry(plant.entry, options={**plant.entry.options, "pv_peak": "sensor.pv_spitze"})
    await hass.async_block_till_done()
    data = plant.m.water.card_data(dt_util.utcnow())
    assert (data["pv"], data["pv_at"], data["at"]) == (False, "2026-12-30T11:30:00+00:00", "2026-12-30T13:00:00+00:00")
    await plant.wait(minutes=5)
    assert len(plant.presses) == 1


def test_between_two_hours():
    hours = {"2026-12-30T11:00:00+00:00": 5, "2026-12-30T12:00:00+00:00": 7.5}
    at = lambda h, m: temperature_at(hours, datetime(2026, 12, 30, h, m, tzinfo=UTC))
    assert (at(11, 0), at(11, 30), at(12, 0), at(12, 30), at(10, 30)) == (5, 6.2, 7.5, 7.5, 5)
    assert at(14, 0) is None and temperature_at({}, datetime.now(UTC)) is None
