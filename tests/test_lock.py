"""Sperre über den Kontakt des Raumthermostats."""

from homeassistant.config_entries import ConfigEntryDisabler


async def test_defaults(plant, hass):
    await plant.at("2026-12-30 06:30:00")
    await plant.start()
    assert plant.on("kontakt")
    assert hass.states.get("sensor.wp_sperre_nachste_freigabe").state == "2026-12-30T06:00:00+00:00"
    assert hass.states.get("sensor.wp_sperre_nachste_sperre").state == "2026-12-30T19:00:00+00:00"
    await plant.at("2026-12-30 07:00:00")
    assert not plant.on("kontakt")
    await plant.at("2026-12-30 20:00:00")
    assert plant.on("kontakt")


async def test_fixed_times(plant):
    await plant.at("2026-12-30 12:00:00")
    await plant.start()
    await plant.change("lock", lock="22:00", release="05:30")
    for text, locked in (("30 21:59", False), ("30 22:00", True), ("31 00:00", True),
                         ("31 05:29", True), ("31 05:30", False), ("31 21:00", False)):
        await plant.at(f"2026-12-{text}:00")
        assert plant.on("kontakt") is locked, text


async def test_same_day_window_and_equal_times(plant):
    await plant.at("2026-12-30 12:00:00")
    await plant.start()
    await plant.change("lock", lock="11:00", release="15:00")
    assert plant.on("kontakt")
    await plant.change("lock", release="11:00")
    assert not plant.on("kontakt")
    await plant.at("2026-12-31 11:00:00")
    assert not plant.on("kontakt")


async def test_manual_holds_until_next_point(plant):
    await plant.at("2026-12-30 12:00:00")
    await plant.start()
    await plant.change("lock", lock="22:00", release="06:00")
    await plant.at("2026-12-30 22:00:00")
    await plant.switch("kontakt", False)
    await plant.wait(minutes=30)
    assert not plant.on("kontakt")
    await plant.reload()
    assert not plant.on("kontakt")
    await plant.at("2026-12-31 06:00:00")
    await plant.at("2026-12-31 22:00:00")
    assert plant.on("kontakt")


async def test_unreachable_is_caught_up(plant, hass):
    await plant.at("2026-12-30 12:00:00")
    await plant.start()
    await plant.change("lock", lock="22:00", release="06:00")
    await plant.at("2026-12-30 22:00:00")
    state = hass.states.get("input_boolean.kontakt")
    hass.states.async_set("input_boolean.kontakt", "unavailable", state.attributes)
    await plant.at("2026-12-31 06:00:00")
    await plant.wait(minutes=5)
    await plant.switch("kontakt", True)
    await plant.wait(seconds=20)
    assert not plant.on("kontakt")


async def test_switching_off_releases(plant):
    await plant.at("2026-12-30 23:00:00")
    await plant.start()
    assert plant.on("kontakt")
    await plant.change("lock", enabled=False)
    assert not plant.on("kontakt")
    await plant.switch("kontakt", True)
    await plant.wait(minutes=5)
    assert plant.on("kontakt")
    await plant.change("lock", enabled=True)
    assert plant.on("kontakt")


async def test_disable_and_remove_release(plant, hass):
    await plant.at("2026-12-30 23:00:00")
    await plant.start()
    assert plant.on("kontakt")
    await hass.config_entries.async_set_disabled_by(plant.entry.entry_id, ConfigEntryDisabler.USER)
    assert not plant.on("kontakt")
    await hass.config_entries.async_set_disabled_by(plant.entry.entry_id, None)
    await hass.async_block_till_done()
    assert plant.on("kontakt")
    await hass.config_entries.async_remove(plant.entry.entry_id)
    await hass.async_block_till_done()
    assert not plant.on("kontakt")


async def test_remove_restores_target(summer, hass):
    await summer.start()
    await summer.change("heater", lower=True)
    assert summer.target() == 40
    await hass.config_entries.async_remove(summer.entry.entry_id)
    assert summer.target() == 48
