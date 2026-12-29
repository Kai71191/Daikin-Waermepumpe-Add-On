"""Nachladen zur wärmsten Stunde."""


async def test_starts_at_warmest_hour(plant):
    plant.set(ww_ist=45)
    await plant.start()
    assert plant.warmest() == "14:00"
    assert plant.hass.states.get("sensor.warmwasser_nachladen_erwartete_aussentemperatur").state == "7.9"
    await plant.at("2026-12-30 13:59:50")
    assert not plant.presses
    await plant.at("2026-12-30 14:00:00")
    assert len(plant.presses) == 1
    await plant.wait(hours=4)
    assert len(plant.presses) == 1 and plant.m.water.result["code"] == "started"
    await plant.at("2026-12-31 14:00:00")
    await plant.wait(minutes=1)
    assert len(plant.presses) == 2


async def test_warm_enough(plant):
    plant.set(ww_ist=45.1)
    await plant.start()
    await plant.at("2026-12-30 10:00:00")
    await plant.at("2026-12-30 14:00:00")
    plant.set(ww_ist=30)
    await plant.wait(hours=2)
    assert not plant.presses and plant.m.water.result["code"] == "warm"


async def test_difference_adjustable(plant):
    plant.set(ww_ist=45.1)
    await plant.start()
    await plant.change("water", diff=2.5)
    await plant.at("2026-12-30 10:00:00")
    await plant.at("2026-12-30 14:00:00")
    assert len(plant.presses) == 1


async def test_disabled(plant):
    plant.set(ww_ist=20)
    await plant.start()
    await plant.change("water", enabled=False)
    fetches = plant.fetches
    for hour in range(10, 18):
        await plant.at(f"2026-12-30 {hour}:00:00")
    assert not plant.presses and plant.fetches == fetches
    assert plant.warmest() == "unknown"


async def test_window_change_replans(plant):
    plant.set(ww_ist=40)
    await plant.start()
    await plant.at("2026-12-30 10:00:00")
    await plant.change("water", **{"from": "11:00", "to": "13:00"})
    await plant.at("2026-12-30 12:00:00")
    assert len(plant.presses) == 1


async def test_forecast_retry_then_fallback(plant):
    plant.set(ww_ist=40)
    plant.forecast_ok = False
    await plant.start()
    await plant.wait(minutes=5)
    assert plant.fetches == 1 and plant.warmest() == "unknown"
    await plant.at("2026-12-30 11:00:00")
    assert plant.warmest() == "14:00 (ohne Vorhersage)"
    plant.forecast_ok = True
    plant.hourly[15] = 9
    await plant.wait(minutes=15)
    assert plant.warmest() == "15:00"
    await plant.at("2026-12-30 15:00:00")
    assert len(plant.presses) == 1


async def test_fallback_check(plant):
    plant.set(ww_ist=40)
    plant.forecast_ok = False
    await plant.start()
    await plant.at("2026-12-30 11:00:00")
    await plant.at("2026-12-30 14:00:00")
    assert len(plant.presses) == 1


async def test_forecast_is_refreshed(plant):
    plant.set(ww_ist=40)
    await plant.start()
    assert plant.warmest() == "14:00"
    plant.hourly[13] = 8.5
    await plant.wait(minutes=61)
    assert plant.warmest() == "13:00"
    await plant.at("2026-12-30 13:00:00")
    assert len(plant.presses) == 1
    fetches = plant.fetches
    await plant.wait(hours=3)
    assert plant.fetches == fetches and plant.warmest() == "13:00"


async def test_colder_outside_waits_until_in_range(plant):
    plant.set(ww_ist=40, aussen=5.8)
    await plant.start()
    await plant.at("2026-12-30 14:00:00")
    await plant.wait(minutes=20)
    assert not plant.presses and plant.m.water.result["code"] == "outdoor"
    plant.set(aussen=5.9)
    await plant.wait(seconds=10)
    assert len(plant.presses) == 1


async def test_colder_outside_but_falling_again(plant):
    plant.set(ww_ist=40, aussen=4)
    await plant.start()
    await plant.at("2026-12-30 14:00:00")
    for value, count in ((4.6, 0), (4.8, 0), (4.4, 0), (4.3, 1)):
        plant.set(aussen=value)
        await plant.wait(minutes=1)
        assert len(plant.presses) == count, value


async def test_colder_all_day_checks_before_end(plant):
    plant.set(ww_ist=40, aussen=2)
    await plant.start()
    await plant.at("2026-12-30 14:00:00")
    await plant.at("2026-12-30 16:49:50")
    assert not plant.presses
    await plant.at("2026-12-30 16:50:00")
    assert len(plant.presses) == 1


async def test_tolerance_and_warmer_outside(plant):
    plant.set(ww_ist=40, aussen=5)
    await plant.start()
    await plant.change("water", tolerance=3)
    await plant.at("2026-12-30 14:00:00")
    assert len(plant.presses) == 1
    plant.set(aussen=15)
    await plant.at("2026-12-31 00:00:10")
    await plant.at("2026-12-31 14:00:00")
    assert len(plant.presses) == 2


async def test_comparison_off_or_impossible(plant):
    plant.set(ww_ist=40, aussen=-20)
    await plant.start()
    await plant.change("water", compare=False)
    await plant.at("2026-12-30 14:00:00")
    assert len(plant.presses) == 1
    await plant.change("water", compare=True)
    plant.set(aussen="unavailable")
    await plant.at("2026-12-31 00:00:10")
    await plant.at("2026-12-31 14:00:00")
    assert len(plant.presses) == 2


async def test_without_weather(plant):
    plant.set(ww_ist=40)
    await plant.start(_without=["weather"])
    await plant.at("2026-12-30 10:00:00")
    await plant.at("2026-12-30 14:00:00")
    assert len(plant.presses) == 1 and not plant.fetches


async def test_sensor_missing_is_caught_up(plant):
    plant.set(ww_ist="unavailable")
    await plant.start()
    await plant.at("2026-12-30 10:00:00")
    await plant.at("2026-12-30 14:00:00")
    assert plant.m.water.result["code"] == "sensor" and not plant.presses
    plant.set(ww_ist=40)
    await plant.hass.async_block_till_done()
    assert len(plant.presses) == 1


async def test_failed_press_repeats_each_minute(plant):
    plant.set(ww_ist=40)
    plant.press_ok = False
    await plant.start()
    await plant.at("2026-12-30 10:00:00")
    await plant.at("2026-12-30 14:00:00")
    assert plant.m.water.result["code"] == "failed"
    plant.press_ok = True
    await plant.wait(seconds=30)
    assert not plant.presses
    await plant.wait(seconds=40)
    assert len(plant.presses) == 1


async def test_restart_keeps_plan_and_does_not_repeat(plant):
    plant.set(ww_ist=40)
    await plant.start()
    await plant.at("2026-12-30 10:00:00")
    await plant.reload()
    assert plant.warmest() == "14:00"
    await plant.at("2026-12-30 14:00:00")
    await plant.reload()
    await plant.wait(minutes=5)
    assert len(plant.presses) == 1


async def test_down_until_evening(plant):
    plant.set(ww_ist=40)
    await plant.start()
    await plant.at("2026-12-30 10:00:00")
    await plant.at("2026-12-30 18:00:00")
    assert not plant.presses and plant.m.water.result["code"] == "missed"


async def test_heater_running_then_clouds(summer):
    summer.set(ww_ist=40, netz=-4000)
    await summer.start()
    await summer.wait(minutes=1)
    assert summer.on("heizstab")
    await summer.at("2026-07-15 10:00:00")
    await summer.at("2026-07-15 14:00:00")
    assert not summer.presses and summer.m.water.result["code"] == "heater"
    summer.set(netz=2500, akku=20)
    await summer.wait(minutes=1)
    assert not summer.on("heizstab") and len(summer.presses) == 1


async def test_not_in_heater_season(summer):
    summer.set(ww_ist=40)
    await summer.start()
    await summer.change("water", in_season=False)
    await summer.at("2026-07-15 10:00:00")
    await summer.at("2026-07-15 14:00:00")
    assert not summer.presses and summer.m.water.result["code"] == "season"


async def test_target_number(plant, hass):
    await plant.start()
    eid = "number.warmwasser_nachladen_soll_der_warmepumpe"
    assert hass.states.get(eid).state == "48.0"
    await hass.services.async_call("number", "set_value", {"entity_id": eid, "value": 50}, blocking=True)
    await hass.async_block_till_done()
    assert plant.target() == 50 and hass.states.get(eid).state == "50.0"
    assert hass.states.get(eid).attributes["max"] == 60


async def test_current_temperature(plant, hass):
    await plant.start()
    eid = "sensor.warmwasser_nachladen_warmwasser_ist"
    assert hass.states.get(eid).state == "50.0"
    plant.set(ww_ist=43.6)
    await plant.wait(minutes=1)
    assert hass.states.get(eid).state == "43.6"
    plant.set(ww_ist="unavailable")
    await plant.wait(minutes=1)
    assert hass.states.get(eid).state == "unknown"


async def test_planned_after_midnight_and_fixed_from_the_check(plant):
    """Der Plan steht kurz nach Mitternacht und ändert sich nur bis zur Prüfung."""
    await plant.start()
    await plant.at("2026-12-31 00:00:10")
    assert plant.warmest() == "14:00" and plant.m.water.plan["day"] == "2026-12-31"
    plant.hourly[15] = 9
    await plant.at("2026-12-31 13:00:20")
    assert plant.warmest() == "15:00"
    await plant.at("2026-12-31 15:00:00")
    plant.hourly[16] = 12
    await plant.at("2026-12-31 16:30:00")
    assert plant.warmest() == "15:00"


async def test_early_when_already_as_warm_as_expected(plant):
    plant.set(ww_ist=44, aussen=7.8)
    await plant.start()
    await plant.at("2026-12-30 12:00:00")
    assert not plant.presses
    plant.set(aussen=7.9)
    await plant.hass.async_block_till_done()
    assert len(plant.presses) == 1 and plant.m.water.result["code"] == "early"
    assert plant.m.water.result["outside"] == 7.9
    await plant.at("2026-12-30 14:00:00")
    await plant.wait(minutes=30)
    assert len(plant.presses) == 1 and plant.warmest() == "14:00"


async def test_early_only_inside_the_window(plant):
    plant.set(ww_ist=40, aussen=12)
    await plant.start()
    await plant.at("2026-12-30 10:59:50")
    assert not plant.presses
    await plant.at("2026-12-30 11:00:00")
    assert len(plant.presses) == 1


async def test_early_needs_cold_water(plant):
    plant.set(ww_ist=46, aussen=12)
    await plant.start()
    await plant.at("2026-12-30 12:00:00")
    assert not plant.presses and plant.m.water.result is None
    plant.set(ww_ist=45)
    await plant.hass.async_block_till_done()
    assert len(plant.presses) == 1


async def test_early_switched_off(plant):
    plant.set(ww_ist=40, aussen=12)
    await plant.start()
    await plant.change("water", early=False)
    await plant.at("2026-12-30 13:59:50")
    assert not plant.presses
    await plant.at("2026-12-30 14:00:00")
    assert len(plant.presses) == 1


async def test_early_not_while_heater_runs(summer):
    summer.set(ww_ist=40, netz=-5000, aussen=30)
    await summer.start()
    await summer.wait(minutes=1)
    await summer.at("2026-07-15 11:00:00")
    await summer.wait(minutes=1)
    assert summer.on("heizstab") and not summer.presses


async def test_no_fallback_means_no_reheating_on_colder_days(plant):
    plant.set(ww_ist=40, aussen=4)
    await plant.start()
    await plant.change("water", fallback=False)
    await plant.at("2026-12-30 14:00:00")
    plant.set(aussen=3)
    await plant.at("2026-12-30 16:55:00")
    assert not plant.presses and plant.m.water.result["code"] == "outdoor"
    await plant.at("2026-12-30 17:00:00")
    assert not plant.presses and plant.m.water.result["code"] == "cold"


async def test_card_data(plant, hass, hass_ws_client):
    plant.set(ww_ist=44)
    await plant.start()
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "daikin_waermepumpe_addon/water"})
    assert (await client.receive_json())["success"]
    data = (await client.receive_json())["event"]
    assert (data["current"], data["target"], data["limit"], data["outside"]) == (44, 48, 45, 7)
    assert (data["expected"], data["at"], data["done"]) == (7.9, "2026-12-30T13:00:00+00:00", False)
    assert len(data["curve"]) == 7 and data["curve"][0] == ["2026-12-30T10:00:00+00:00", 3]
    # Vergangene Stunden bleiben in der Kurve, auch wenn die Vorhersage sie nicht mehr liefert
    del plant.hourly[11]
    await plant.at("2026-12-30 12:30:00")
    assert min(plant.m.water.curve.items()) == ("2026-12-30T10:00:00+00:00", 3)
    await plant.at("2026-12-31 00:00:10")
    assert plant.m.water.curve and min(plant.m.water.curve) >= "2026-12-30T23"


async def test_curve_is_filled_when_installed_in_the_evening(plant):
    await plant.at("2026-12-30 18:30:00")
    plant.hourly = {19: 5, 20: 4, 21: 3}
    await plant.start()
    assert plant.fetches == 1 and list(plant.m.water.curve.values()) == [5, 4, 3]
    await plant.wait(minutes=30)
    assert plant.fetches == 1 and plant.m.water.plan is None and not plant.presses
