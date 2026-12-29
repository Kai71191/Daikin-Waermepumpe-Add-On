"""Kühlbetrieb an heißen Tagen."""

from homeassistant.config_entries import ConfigEntryDisabler


async def test_hot_day(summer):
    await summer.at("2026-07-15 06:00:00")
    summer.set(heute=30.1)
    await summer.start()
    assert summer.mode() == "heating" and summer.m.cooling.code == "outside"
    await summer.at("2026-07-15 07:00:00")
    assert summer.mode() == "cooling"
    # Die Vorhersage sinkt im Laufe des Tages, gekühlt wird trotzdem weiter
    summer.set(heute=24)
    await summer.at("2026-07-15 19:59:50")
    assert summer.mode() == "cooling"
    await summer.at("2026-07-15 20:00:00")
    assert summer.mode() == "standby"
    summer.set(heute=33)
    await summer.at("2026-07-15 23:00:00")
    assert summer.mode() == "standby"
    await summer.at("2026-07-16 07:00:00")
    assert summer.mode() == "cooling"


async def test_not_hot_leaves_mode_alone(summer):
    summer.set(heute=30)
    await summer.start()
    for hour in (7, 12, 20, 22):
        await summer.at(f"2026-07-16 {hour:02}:00:00")
        assert summer.mode() == "heating"


async def test_forecast_rises_later(summer):
    await summer.start()
    assert summer.m.cooling.code == "cool"
    summer.set(heute=32)
    await summer.hass.async_block_till_done()
    assert summer.mode() == "cooling"


async def test_manual_change_wins_until_tomorrow(summer):
    summer.set(heute=35)
    await summer.start()
    assert summer.mode() == "cooling"
    await summer.set_mode("summer")
    await summer.reload()
    await summer.at("2026-07-15 18:00:00")
    assert summer.mode() == "summer" and summer.m.cooling.code == "manual"
    await summer.at("2026-07-15 20:00:00")
    assert summer.mode() == "summer"
    await summer.at("2026-07-16 07:00:00")
    assert summer.mode() == "cooling"


async def test_manual_cooling_ends_too_but_not_at_night(summer):
    await summer.start()
    await summer.set_mode("cooling")
    await summer.at("2026-07-15 20:00:00")
    assert summer.mode() == "standby"
    await summer.set_mode("cooling")
    await summer.at("2026-07-15 23:00:00")
    assert summer.mode() == "cooling"


async def test_end_is_caught_up_after_restart(summer, hass):
    summer.set(heute=35)
    await summer.start()
    await hass.config_entries.async_unload(summer.entry.entry_id)
    assert summer.mode() == "cooling"
    await summer.at("2026-07-15 21:00:00")
    await hass.config_entries.async_setup(summer.entry.entry_id)
    await hass.async_block_till_done()
    assert summer.mode() == "standby"


async def test_unreachable_at_the_end(summer, hass):
    summer.set(heute=35)
    await summer.start()
    state = hass.states.get("input_select.modus")
    hass.states.async_set("input_select.modus", "unavailable")
    await summer.at("2026-07-15 20:00:00")
    hass.states.async_set("input_select.modus", "cooling", state.attributes)
    await summer.wait(seconds=20)
    assert summer.mode() == "standby"


async def test_settings(summer, hass):
    summer.set(heute=27)
    await summer.start()
    await summer.change("cooling", above=26, after="heating", **{"from": "10:00", "to": "18:30"})
    assert summer.mode() == "heating"
    await summer.at("2026-07-15 10:00:00")
    assert summer.mode() == "cooling"
    await summer.at("2026-07-15 18:30:00")
    assert summer.mode() == "heating"
    assert hass.states.get("select.kuhlbetrieb_modus_danach").attributes["options"] == [
        "standby", "heating", "cooling", "summer"]


async def test_switching_off_and_disabling(summer, hass):
    summer.set(heute=35)
    await summer.start()
    await summer.change("cooling", enabled=False)
    assert summer.mode() == "standby"
    await summer.set_mode("cooling")
    await summer.at("2026-07-15 20:00:00")
    assert summer.mode() == "cooling"
    await summer.at("2026-07-16 08:00:00")
    await summer.set_mode("heating")
    await summer.change("cooling", enabled=True)
    assert summer.mode() == "cooling"
    await hass.config_entries.async_set_disabled_by(summer.entry.entry_id, ConfigEntryDisabler.USER)
    assert summer.mode() == "standby"


async def test_remove_uses_chosen_mode(summer, hass):
    summer.set(heute=35)
    await summer.start()
    await summer.change("cooling", after="summer")
    await hass.config_entries.async_remove(summer.entry.entry_id)
    assert summer.mode() == "summer"
