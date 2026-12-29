"""Arbeitszahl."""

import pytest

from custom_components.daikin_waermepumpe_addon.efficiency import classify


def test_classify():
    for text, kind in (("Heizen", "heat"), ("heating", "heat"), ("Abtauen", "heat"), ("defrosting", "heat"),
                       ("Warmwasserbereitung", "water"), ("Hot Water Production", "water"),
                       ("hot_water_production", "water"), ("Kühlen", "cool"), ("cooling", "cool"),
                       ("Bereitschaft", "other"), ("standby", "other"), (None, "other")):
        assert classify(text) == kind, text


def value(hass, name):
    return hass.states.get(f"sensor.arbeitszahl_{name}").state


async def run(plant, kind, thermal, electric, **delta):
    plant.set(betriebsart=kind, waerme=thermal, strom=electric)
    await plant.switch("verdichter", True)
    await plant.wait(**delta)
    await plant.switch("verdichter", False)


async def test_split_by_operation(plant, hass):
    await plant.start()
    await run(plant, "Heizen", 6000, 1500, hours=1)
    await run(plant, "Warmwasserbereitung", 5000, 2000, minutes=30)
    await run(plant, "Kühlen", -4000, 1000, minutes=30)
    assert float(value(hass, "heizen_heute")) == 4
    assert float(value(hass, "warmwasser_heute")) == 2.5
    assert float(value(hass, "kuhlen_heute")) == 4
    # (6 + 2,5) / (1,5 + 1)
    assert float(value(hass, "gesamt_heute")) == pytest.approx(3.4, abs=0.01)
    assert float(value(hass, "gesamt_jahr")) == pytest.approx(3.4, abs=0.01)
    assert float(value(hass, "warmemenge_heute")) == 8.5
    assert hass.states.get("sensor.arbeitszahl_strommenge_heute") is None


async def test_only_with_running_compressor(plant, hass):
    await plant.start()
    await run(plant, "Heizen", 4000, 1000, hours=1)
    plant.set(waerme=900, strom=30)
    await plant.wait(hours=2)
    assert float(value(hass, "gesamt_heute")) == 4
    assert value(hass, "aktuell") == "unknown" and value(hass, "zahlt_gerade_als") == "idle"
    assert float(value(hass, "warmemenge_heute")) == 4


async def test_defrost_reduces_heating(plant, hass):
    await plant.start()
    await run(plant, "Heizen", 5000, 1000, hours=1)
    await run(plant, "Abtauen", -6000, 1000, minutes=10)
    assert float(value(hass, "heizen_heute")) == pytest.approx(4 / (7 / 6), abs=0.01)


async def test_kilowatt_and_current(plant, hass):
    await plant.start()
    hass.states.async_set("sensor.waerme", "5.4", {"unit_of_measurement": "kW"})
    plant.set(betriebsart="Heizen", strom=1200)
    await plant.switch("verdichter", True)
    await plant.wait(minutes=30)
    assert value(hass, "aktuell") == "4.5" and float(value(hass, "heizen_heute")) == 4.5


async def test_changes_between_ticks_count(plant, hass):
    await plant.start()
    plant.set(betriebsart="Heizen", waerme=4000, strom=1000)
    await plant.switch("verdichter", True)
    for _ in range(360):
        plant.freezer.tick(5)
        plant.set(waerme=2000, strom=1000)
        await hass.async_block_till_done()
        plant.freezer.tick(5)
        plant.set(waerme=4000, strom=1000)
        await hass.async_block_till_done()
    await plant.wait(seconds=10)
    assert float(value(hass, "heizen_heute")) == pytest.approx(3, abs=0.02)


async def test_new_day_month_year(plant, hass):
    await plant.start()
    await run(plant, "Heizen", 4000, 1000, hours=1)
    await plant.at("2026-12-31 00:00:10")
    assert value(hass, "gesamt_heute") == "unknown" and float(value(hass, "gesamt_monat")) == 4
    assert hass.states.get("sensor.arbeitszahl_gesamt_heute").attributes["vorheriger_zeitraum"] == 4
    await plant.at("2027-01-01 00:00:10")
    assert value(hass, "gesamt_monat") == "unknown" and value(hass, "gesamt_jahr") == "unknown"
    state = hass.states.get("sensor.arbeitszahl_gesamt_jahr")
    assert state.attributes["vorheriger_zeitraum"] == 4
    assert hass.states.get("sensor.arbeitszahl_warmemenge_jahr").attributes["last_reset"] == "2027-01-01T00:00:00+01:00"


async def test_restart_keeps_sums_and_skips_the_gap(plant, hass):
    await plant.start()
    plant.set(betriebsart="Heizen", waerme=4000, strom=1000)
    await plant.switch("verdichter", True)
    await plant.wait(minutes=30)
    await hass.config_entries.async_unload(plant.entry.entry_id)
    await plant.at("2026-12-30 15:00:00")
    await hass.config_entries.async_setup(plant.entry.entry_id)
    await plant.wait(minutes=30)
    await plant.wait(minutes=5)
    assert plant.m.efficiency.sums("heat", "day")[1] == pytest.approx(1.08, abs=0.02)
    assert float(value(hass, "warmemenge_heute")) == pytest.approx(4.3, abs=0.1)


async def test_missing_values_and_switch(plant, hass):
    await plant.start()
    await run(plant, "Heizen", "unavailable", 1000, minutes=30)
    assert plant.m.efficiency.sums("heat", "day") == (0, 0)
    await plant.change("efficiency", enabled=False)
    await run(plant, "Heizen", 4000, 1000, minutes=30)
    assert value(hass, "gesamt_heute") == "unknown"


async def test_current_is_the_mean_of_a_minute(plant, hass):
    await plant.start()
    plant.set(betriebsart="Heizen", strom=1000, waerme=4000)
    await plant.switch("verdichter", True)
    await plant.wait(minutes=2)
    for _ in range(6):
        plant.set(waerme=3000)
        await plant.wait(seconds=10)
        plant.set(waerme=5000)
        await plant.wait(seconds=10)
    assert 3.6 <= float(value(hass, "aktuell")) <= 4.4
    await plant.switch("verdichter", False)
    await plant.wait(minutes=1)
    assert value(hass, "aktuell") == "unknown"


async def test_few_writes(plant, hass):
    """Schwankende Messwerte dürfen die Datenbank nicht füllen."""
    from homeassistant.helpers import entity_registry as er
    from .conftest import DOMAIN
    await plant.start()
    plant.set(betriebsart="Heizen")
    await plant.switch("verdichter", True)
    await plant.wait(minutes=5)
    ours = {e.entity_id for e in er.async_get(hass).entities.values() if e.platform == DOMAIN}
    rows = []
    hass.bus.async_listen("state_changed", lambda e: rows.append(e.data["entity_id"]) if e.data["entity_id"] in ours else None)
    for step in range(360):
        plant.set(waerme=6000 + step % 7 * 50, strom=1400 + step % 5 * 20, vorlauf=32 + step % 9 / 10, netz=step % 11 * 90)
        await plant.wait(seconds=10)
    assert len(rows) < 330
