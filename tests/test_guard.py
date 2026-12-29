"""Taupunktwächter und Räume."""

import pytest

from custom_components.daikin_waermepumpe_addon.rooms import dew_point


def test_dew_point():
    assert dew_point(22, 50) == pytest.approx(11.1, abs=0.1)
    assert dew_point(25, 60) == pytest.approx(16.7, abs=0.1)
    assert dew_point(20, 100) == pytest.approx(20, abs=0.01)
    assert dew_point(20, 0) is None


async def cooling(plant):
    plant.set(heute=35)
    await plant.start()
    assert plant.mode() == "cooling"


async def test_reserve_and_room(summer, hass):
    await summer.start()
    state = hass.states.get("sensor.kuhlbetrieb_taupunktreserve")
    assert state.state == "10.0" and state.attributes["ohne_daten"] == []
    assert hass.states.get("sensor.kuhlbetrieb_kritischster_raum").state == "Bad"
    summer.set(flur_f=80)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kuhlbetrieb_kritischster_raum").state == "Flur"
    summer.set(flur_f="unavailable")
    await hass.async_block_till_done()
    state = hass.states.get("sensor.kuhlbetrieb_taupunktreserve")
    assert state.attributes["ohne_daten"] == ["Flur"] and state.state == "10.0"


async def test_stop_after_three_minutes_and_message(summer):
    await cooling(summer)
    summer.set(vorlauf=17.4, bad_tp=16.5)
    await summer.wait(minutes=2, seconds=50)
    assert summer.mode() == "cooling"
    await summer.wait(seconds=20)
    assert summer.mode() == "standby" and summer.m.cooling.code == "dew"
    _, title, text = summer.messages[0]
    assert title == "Kühlen gestoppt: Kondensationsgefahr"
    assert text == ("Vorlauf 17,4 °C, Taupunkt 16,5 °C (Bad)."
                    " Es geht weiter, wenn der Taupunkt auf 15,4 °C sinkt.")


async def test_short_dip_is_ignored(summer):
    await cooling(summer)
    for _ in range(4):
        summer.set(vorlauf=17, bad_tp=16.5)
        await summer.wait(minutes=2)
        summer.set(vorlauf=18.5)
        await summer.wait(minutes=1)
    assert summer.mode() == "cooling"


async def test_below_dew_point_stops_at_once(summer):
    await cooling(summer)
    summer.set(bad_tp=17, vorlauf=16.9)
    await summer.wait(seconds=10)
    assert summer.mode() == "standby"


async def test_resumes_only_when_dew_point_fell(summer):
    await cooling(summer)
    summer.set(vorlauf=17.4, bad_tp=16.5)
    await summer.wait(minutes=4)
    # Der stehende Vorlauf erwärmt sich, der Taupunkt bleibt
    summer.set(vorlauf=24)
    await summer.wait(hours=1)
    assert summer.mode() == "standby" and summer.m.cooling.code == "dew"
    await summer.reload()
    await summer.wait(minutes=5)
    assert summer.mode() == "standby"
    summer.set(bad_tp=15.4)
    await summer.wait(seconds=10)
    assert summer.mode() == "cooling"
    await summer.at("2026-07-15 20:00:00")
    assert summer.mode() == "standby"


async def test_pause_of_30_minutes(summer):
    await cooling(summer)
    summer.set(bad_tp=17, vorlauf=16.9)
    await summer.wait(minutes=1)
    summer.set(bad_tp=10)
    await summer.wait(minutes=28)
    assert summer.mode() == "standby"
    await summer.wait(minutes=2)
    assert summer.mode() == "cooling"


async def test_no_data(summer):
    await cooling(summer)
    summer.set(vorlauf="unavailable")
    await summer.wait(minutes=9)
    assert summer.mode() == "cooling"
    await summer.wait(minutes=2)
    assert summer.mode() == "standby" and summer.m.cooling.code == "unknown"
    assert "unbekannt" in summer.messages[0][1]
    summer.set(vorlauf=22)
    await summer.wait(minutes=31)
    assert summer.mode() == "cooling"


async def test_does_not_start_when_too_humid(summer):
    summer.set(heute=35, vorlauf=20, bad_tp=18.5)
    await summer.start()
    assert summer.mode() == "heating" and summer.m.cooling.code == "dew"
    summer.set(bad_tp=18)
    await summer.hass.async_block_till_done()
    assert summer.mode() == "cooling"


async def test_manual_cooling_is_guarded_even_if_automatic_is_off(summer):
    await summer.start()
    await summer.change("cooling", enabled=False)
    await summer.at("2026-07-15 22:00:00")
    await summer.set_mode("cooling")
    summer.set(bad_tp=17, vorlauf=16)
    await summer.wait(seconds=10)
    assert summer.mode() == "standby" and "weiter" not in summer.messages[0][2]
    await summer.at("2026-07-16 09:00:00")
    assert summer.mode() == "standby"


async def test_guard_off(summer):
    await cooling(summer)
    await summer.change("cooling", guard=False)
    summer.set(bad_tp=20, vorlauf=16)
    await summer.wait(minutes=15)
    assert summer.mode() == "cooling"


async def test_without_message(summer):
    await cooling(summer)
    await summer.change("cooling", notify=False)
    summer.set(bad_tp=20, vorlauf=16)
    await summer.wait(seconds=10)
    assert summer.mode() == "standby" and not summer.messages


async def test_slow_feedback_does_not_forget_the_stop(summer, hass):
    await cooling(summer)
    state = hass.states.get("input_select.modus")
    summer.set(bad_tp=20, vorlauf=16)
    await hass.async_block_till_done()
    assert summer.m.cooling.halt
    hass.states.async_set("input_select.modus", "cooling", {**state.attributes, "x": 1})
    await summer.wait(seconds=30)
    assert summer.m.cooling.halt
    hass.states.async_set("input_select.modus", "standby", state.attributes)
    await summer.wait(seconds=30)
    assert summer.m.cooling.code == "dew"


async def test_german_mode_names(summer, hass):
    from homeassistant.setup import async_setup_component
    calls = []
    hass.states.async_set("select.wp", "Heizen", {"options": ["Bereitschaft", "Heizen", "Kühlen"]})

    async def select(call):
        calls.append(call.data["option"])
        hass.states.async_set("select.wp", call.data["option"], {"options": ["Bereitschaft", "Heizen", "Kühlen"]})

    await summer.start(mode="select.wp")
    hass.services.async_register("select", "select_option", select)
    summer.set(heute=35)
    await hass.async_block_till_done()
    assert calls == ["Kühlen"]
    await summer.at("2026-07-15 20:00:00")
    assert calls == ["Kühlen", "Bereitschaft"]


async def test_card_data(summer, hass, hass_ws_client):
    await summer.start()
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "daikin_waermepumpe_addon/rooms"})
    assert (await client.receive_json())["success"]
    data = (await client.receive_json())["event"]
    assert [r["name"] for r in data["rooms"]] == ["Bad", "Flur"]
    assert data["rooms"][1]["values"] == {"temperatur": 22, "feuchte": 50, "taupunkt": 11.1}
    assert (data["reserve"], data["room"], data["highest_entity"], data["guard"]) == (10, "Bad", "sensor.raume_bad_taupunkt", True)
    summer.set(bad_tp=15)
    assert (await client.receive_json())["event"]["reserve"] == 7
