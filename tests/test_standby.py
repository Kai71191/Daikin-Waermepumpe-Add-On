"""Bereitschaft bei Takten."""

import pytest

from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.const import EVENT_HOMEASSISTANT_STOP


async def cycle(plant, on=5, off=10):
    await plant.switch("verdichter", True)
    await plant.wait(minutes=on)
    await plant.switch("verdichter", False)
    await plant.wait(minutes=off)


@pytest.fixture
async def pump(plant):
    """Heizbetrieb, Bereitschaft bei Takten eingeschaltet."""
    await plant.start()
    await plant.change("compressor", standby=True)
    return plant


async def pause(pump):
    for _ in range(3):
        await cycle(pump)
    await cycle(pump, off=1)
    assert pump.mode() == "standby"


async def test_off_by_default_only_message(plant):
    await plant.start()
    for _ in range(5):
        await cycle(plant)
    assert plant.mode() == "heating" and len(plant.messages) == 1
    assert "Bereitschaft" not in plant.messages[0][2]


async def test_standby_and_back(pump, hass):
    for _ in range(3):
        await cycle(pump)
    assert pump.mode() == "heating"
    await pump.switch("verdichter", True)
    await pump.wait(minutes=4)
    # Gemeldet wird sofort, umgeschaltet erst, wenn der Verdichter steht
    assert pump.mode() == "heating" and len(pump.messages) == 1
    assert pump.messages[0][2].endswith("Sobald er steht, geht die Wärmepumpe für 60 Minuten in Bereitschaft.")
    await pump.switch("verdichter", False)
    assert pump.mode() == "standby"
    assert hass.states.get("sensor.takterkennung_bereitschaft_bis").state != "unknown"
    await pump.wait(minutes=59)
    assert pump.mode() == "standby"
    await pump.wait(minutes=1, seconds=10)
    assert pump.mode() == "heating"
    assert hass.states.get("sensor.takterkennung_bereitschaft_bis").state == "unknown"


async def test_old_starts_do_not_trigger_again(pump):
    await pump.change("compressor", standby_minutes=15)
    await pause(pump)
    await pump.wait(minutes=15)
    assert pump.mode() == "heating"
    # Im Zeitraum liegen noch vier alte Starts, es zählen aber nur neue
    for _ in range(3):
        await cycle(pump)
        assert pump.mode() == "heating"
    await cycle(pump, off=1)
    assert pump.mode() == "standby"


async def test_returns_to_the_mode_before(pump):
    await pump.hass.services.async_call("input_select", "set_options", {
        "entity_id": "input_select.modus", "options": ["standby", "heating", "automatic 1", "cooling"]}, blocking=True)
    await pump.set_mode("automatic 1")
    await pause(pump)
    await pump.wait(minutes=60)
    assert pump.mode() == "automatic 1"


async def test_manual_change_ends_it(pump):
    await pause(pump)
    await pump.wait(minutes=5)
    await pump.set_mode("summer")
    await pump.wait(hours=2)
    assert pump.mode() == "summer" and pump.m.compressor.break_ is None


@pytest.mark.parametrize("mode", ["cooling", "summer", "standby"])
async def test_other_modes_only_message(pump, mode):
    await pump.set_mode(mode)
    for _ in range(5):
        await cycle(pump)
    assert pump.mode() == mode and len(pump.messages) == 1
    assert "Bereitschaft" not in pump.messages[0][2]


async def test_hot_water_and_defrost_are_finished_first(pump):
    for _ in range(3):
        await cycle(pump)
    for state in ("Warmwasserbereitung", "Abtauen"):
        pump.set(betriebsart=state)
        await cycle(pump, off=2)
        assert pump.mode() == "heating", state
    pump.set(betriebsart="Heizen")
    await pump.hass.async_block_till_done()
    assert pump.mode() == "standby"


async def test_reload_keeps_it_and_restart_ends_it(pump, hass):
    await pause(pump)
    await pump.reload()
    await pump.wait(minutes=30)
    assert pump.mode() == "standby"
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert pump.mode() == "heating"


async def test_switching_off_ends_it(pump):
    await pause(pump)
    await pump.change("compressor", standby=False)
    assert pump.mode() == "heating"


async def test_switching_detection_off_ends_it(pump):
    await pause(pump)
    await pump.change("compressor", enabled=False)
    assert pump.mode() == "heating"


async def test_disable_and_remove_end_it(pump, hass):
    await pause(pump)
    await hass.config_entries.async_set_disabled_by(pump.entry.entry_id, ConfigEntryDisabler.USER)
    assert pump.mode() == "heating"


async def test_remove_ends_it(pump, hass):
    await pause(pump)
    await hass.config_entries.async_remove(pump.entry.entry_id)
    assert pump.mode() == "heating"


async def test_unreachable_at_the_end(pump, hass):
    await pause(pump)
    state = hass.states.get("input_select.modus")
    hass.states.async_set("input_select.modus", "unavailable")
    await pump.wait(minutes=70)
    hass.states.async_set("input_select.modus", "standby", state.attributes)
    await pump.wait(seconds=20)
    assert pump.mode() == "heating"


async def test_hot_water_waits_for_the_end(pump):
    pump.set(ww_ist=40, aussen=7)
    await pump.at("2026-12-30 13:05:00")
    await pause(pump)
    await pump.at("2026-12-30 14:10:00")
    assert not pump.presses and pump.m.water.result["code"] == "standby"
    await pump.wait(minutes=60)
    assert pump.mode() == "heating" and len(pump.presses) == 1


async def test_cooling_takes_over(pump):
    await pump.at("2026-12-30 21:00:00")
    await pump.change("compressor", standby_minutes=720)
    await pause(pump)
    pump.set(heute=35)
    await pump.at("2026-12-31 07:00:00")
    await pump.wait(minutes=5)
    assert pump.mode() == "cooling" and pump.m.compressor.break_ is None
