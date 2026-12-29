"""Heizstab mit PV-Überschuss."""

from homeassistant.const import EVENT_HOMEASSISTANT_STOP


async def test_starts_after_delay(summer):
    summer.set(ww_ist=46.9, netz=-2500, akku=50)
    await summer.start()
    await summer.wait(seconds=20)
    assert not summer.on("heizstab") and summer.m.heater.code == "waiting"
    await summer.wait(seconds=20)
    assert summer.on("heizstab") and summer.m.heater.code == "heating"


async def test_reasons_to_wait(summer):
    await summer.start()
    for values, code in (
        ({"ww_ist": 47, "netz": -5000, "akku": 90}, "warm"),
        ({"ww_ist": 40, "netz": -2499, "akku": 90}, "surplus"),
        ({"ww_ist": 40, "netz": -5000, "akku": 49}, "soc"),
        ({"ww_ist": 40, "netz": -5000, "akku": "unavailable"}, "soc"),
        ({"ww_ist": "unknown", "netz": -5000, "akku": 90}, "sensor"),
    ):
        summer.set(netz=0)
        summer.set(**values)
        await summer.wait(minutes=2)
        assert summer.m.heater.code == code and not summer.on("heizstab"), values


async def test_short_surplus_ignored(summer):
    summer.set(ww_ist=40)
    await summer.start()
    for _ in range(5):
        summer.set(netz=-4000)
        await summer.wait(seconds=20)
        summer.set(netz=0)
        await summer.wait(seconds=10)
    assert not summer.on("heizstab")


async def test_off_at_temperature_and_no_restart_until_cold(summer):
    summer.set(ww_ist=40, netz=-5000)
    await summer.start()
    await summer.wait(minutes=1)
    summer.set(ww_ist=54.9)
    await summer.wait(minutes=1)
    assert summer.on("heizstab")
    summer.set(ww_ist=55)
    await summer.hass.async_block_till_done()
    assert not summer.on("heizstab") and summer.m.heater.paused_until is None
    summer.set(ww_ist=48)
    await summer.wait(minutes=2)
    assert not summer.on("heizstab")
    summer.set(ww_ist=46)
    await summer.wait(minutes=2)
    assert summer.on("heizstab")


async def test_grid_draw_only_matters_with_low_battery(summer):
    summer.set(ww_ist=40, netz=-5000)
    await summer.start()
    await summer.wait(minutes=1)
    summer.set(netz=800, akku=30)
    await summer.wait(minutes=2)
    assert summer.on("heizstab")
    summer.set(akku=29)
    await summer.wait(seconds=10)
    assert not summer.on("heizstab")


async def test_without_battery(summer):
    summer.set(ww_ist=40, netz=-5000)
    await summer.start(_without=["soc"])
    await summer.wait(minutes=1)
    assert summer.on("heizstab")
    summer.set(netz=500)
    await summer.wait(minutes=1)
    assert not summer.on("heizstab")


async def test_kilowatt_sensor(summer, hass):
    summer.set(ww_ist=40)
    hass.states.async_set("sensor.netz", "-3.1", {"unit_of_measurement": "kW"})
    await summer.start()
    await summer.wait(minutes=1)
    assert summer.on("heizstab")


async def test_season(plant):
    plant.set(ww_ist=30, netz=-9000)
    await plant.start()
    await plant.wait(minutes=2)
    assert not plant.on("heizstab") and plant.m.heater.code == "season"
    await plant.change("heater", start="12-01", end="02-28")
    await plant.wait(minutes=1)
    assert plant.on("heizstab")
    await plant.change("heater", start="05-01")
    await plant.wait(minutes=1)
    assert plant.on("heizstab")  # 1. Mai bis 28. Februar
    await plant.change("heater", end="09-30")
    assert not plant.on("heizstab")


async def test_season_ends_at_midnight(summer):
    summer.set(ww_ist=30, netz=-9000)
    await summer.start()
    await summer.at("2026-09-30 23:58:00")
    await summer.wait(minutes=1)
    assert summer.on("heizstab")
    await summer.wait(minutes=2)
    assert not summer.on("heizstab")


async def test_manual_on_outside_season(plant):
    plant.set(ww_ist=40, netz=3000, akku=10)
    await plant.start()
    await plant.switch("heizstab", True)
    await plant.wait(minutes=10)
    assert plant.on("heizstab")
    plant.set(ww_ist=55)
    await plant.hass.async_block_till_done()
    assert not plant.on("heizstab")


async def test_manual_off_pauses_one_hour(summer):
    summer.set(ww_ist=40, netz=-5000)
    await summer.start()
    await summer.wait(minutes=3)
    await summer.switch("heizstab", False)
    await summer.wait(minutes=59)
    assert not summer.on("heizstab") and summer.m.heater.code == "paused"
    await summer.wait(minutes=2)
    assert summer.on("heizstab")


async def test_sensor_loss_switches_off(summer):
    summer.set(ww_ist=40, netz=-5000)
    await summer.start()
    await summer.wait(minutes=1)
    summer.set(ww_ist="unavailable")
    await summer.wait(minutes=4)
    assert summer.on("heizstab")
    await summer.wait(minutes=1, seconds=10)
    assert not summer.on("heizstab")


async def test_disable_switches_off(summer):
    summer.set(ww_ist=40, netz=-5000)
    await summer.start()
    await summer.wait(minutes=1)
    await summer.change("heater", enabled=False)
    assert not summer.on("heizstab") and summer.m.heater.paused_until is None


async def test_off_when_home_assistant_stops(summer, hass):
    summer.set(ww_ist=40, netz=-5000)
    await summer.start()
    await summer.wait(minutes=1)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert not summer.on("heizstab")


async def test_off_on_unload_but_manual_stays(summer, hass):
    summer.set(ww_ist=40, netz=-5000)
    await summer.start()
    await summer.wait(minutes=1)
    await hass.config_entries.async_unload(summer.entry.entry_id)
    assert not summer.on("heizstab")
    summer.set(netz=0)
    await hass.config_entries.async_setup(summer.entry.entry_id)
    await summer.switch("heizstab", True)
    await hass.config_entries.async_unload(summer.entry.entry_id)
    assert summer.on("heizstab")


async def test_lower_target_and_restore(summer):
    await summer.start()
    assert summer.target() == 48
    await summer.change("heater", lower=True)
    assert summer.target() == 40
    await summer.change("heater", lower_to=42)
    assert summer.target() == 42
    await summer.reload()
    assert summer.target() == 42 and summer.m.water.normal_target == 48
    await summer.m.water.async_set_normal_target(50)
    assert summer.target() == 42
    await summer.change("heater", lower_to=55)
    assert summer.target() == 50
    await summer.change("heater", lower_to=40)
    assert summer.target() == 40
    await summer.at("2026-09-30 23:59:00")
    assert summer.target() == 40
    await summer.at("2026-10-01 00:00:10")
    assert summer.target() == 50 and summer.m.heater.saved_target is None


async def test_lower_off_restores(summer):
    await summer.start()
    await summer.change("heater", lower=True)
    await summer.change("heater", lower=False)
    assert summer.target() == 48


async def test_without_season_limit(plant):
    plant.set(ww_ist=40, netz=-5000)
    await plant.start()
    await plant.change("heater", limit_season=False)
    await plant.wait(minutes=1)
    assert plant.on("heizstab")
    await plant.change("heater", limit_season=True)
    assert not plant.on("heizstab")


async def test_battery_ignored(summer):
    summer.set(ww_ist=40, netz=-5000, akku=5)
    await summer.start()
    await summer.wait(minutes=1)
    assert summer.m.heater.code == "soc"
    await summer.change("heater", use_soc=False)
    await summer.wait(minutes=1)
    assert summer.on("heizstab")
    summer.set(netz=500, akku=95)
    await summer.wait(minutes=1)
    assert not summer.on("heizstab")
