"""Abtaudiagnose: Bereiche, Abtauvorgänge und Karte."""

from datetime import timedelta

import pytest

from homeassistant.util import dt as dt_util

from custom_components.daikin_waermepumpe_addon.defrost import LOWER, UPPER, _by_te, cause_of, limit, zone_of

ZONE = "sensor.abtaudiagnose_bereich"


def state(plant, eid=ZONE):
    return plant.hass.states.get(eid).state


@pytest.mark.parametrize(("ta", "upper", "lower"), [
    (-20, -11, -28), (-15, -9, -24), (-10, -7, -20), (-5, -5, -16), (0, -3, -12), (2.5, -2, -10), (5, -1, -10), (10, -1, -10),
    # Außerhalb des Diagramms gilt der Rand
    (-25, -14, -32), (-30, -14, -32), (18, -1, -10)])
def test_lines_match_the_diagram(ta, upper, lower):
    assert limit(UPPER, ta) == pytest.approx(upper)
    assert limit(LOWER, ta) == pytest.approx(lower)


def test_zones():
    assert [zone_of(0, tb) for tb in (4, -2.9, -3, -11.9, -12, -25)] == ["free", "free", "timed", "timed", "now", "now"]
    assert zone_of(None, 1) is None and zone_of(1, None) is None


@pytest.mark.parametrize(("ta", "tb", "run", "cause"), [
    (0, -13, 30, "cold"), (0, -11.2, 25, "cold"), (0, -13, 15, "early"),
    (0, -6, 118, "time"), (0, -6, 48, "early"), (0, -1, 200, "warm"),
    # Warm genug, aber nach rund 9,5 Stunden Laufzeit
    (1.5, -0.5, 567, "runtime"), (1, -1, 571, "runtime"), (1, -2, 571, "runtime"), (1, -4, 571, "time"),
    (2.5, 0, None, None), (1.5, -0.5, 479, "warm"), (1.5, -0.5, 200, "warm"),
    (-8, -10, 130, "time"), (-8, -10, 90, "early"),
    (0, -6, None, None), (None, None, 50, None)])
def test_cause_follows_the_manual(ta, tb, run, cause):
    assert cause_of({"ta": ta, "tb": tb, "run": run}) == cause


@pytest.mark.parametrize(("te", "run", "cause", "by_te"), [
    # Wärmetauscher zu warm, die Verdampfungstemperatur liegt aber im Bereich
    (-4, 200, "time", True), (-13, 40, "cold", True), (-4, 60, "early", False), (-1, 200, "warm", False)])
def test_evaporating_temperature_can_explain_it(te, run, cause, by_te):
    event = {"ta": 1.5, "tb": -0.5, "te": te, "run": run}
    assert (cause_of(event), _by_te(event, cause_of(event))) == (cause, by_te)


async def test_evaporating_temperature_is_recorded(plant):
    await plant.start()
    await plant.switch("verdichter", True)
    plant.set(ta=1.5, tb=-0.5, te=-4.2)
    await plant.wait(minutes=12)
    # Beim Umschalten sackt der Druck kurz ab
    plant.set(te=-21)
    await plant.wait(seconds=30)
    await plant.switch("abtauen", True)
    data = plant.m.defrost.card_data(dt_util.utcnow())
    assert data["events"][0]["te"] == -4.2
    assert (data["te"], data["zone"], data["te_zone"]) == (-21, "free", "now")


async def test_unknown_evaporating_temperature_changes_nothing(plant):
    """Manche Außengeräte kennen Te nur beim Abtauen, nicht beim Heizen."""
    await plant.start()
    await plant.switch("verdichter", True)
    plant.set(ta=1.5, tb=-0.5, te="unknown")
    for _ in range(2):
        await plant.wait(minutes=15)
        await plant.switch("abtauen", True)
        plant.set(te=-20)
        await plant.wait(minutes=3)
        plant.set(te="unknown")
        await plant.switch("abtauen", False)
    data = plant.m.defrost.card_data(dt_util.utcnow())
    assert [e["te"] for e in data["events"]] == [None, None]
    assert (data["te"], data["te_zone"], data["events"][1]["cause"]) == (None, None, "warm")


async def test_interval_needs_two_events(plant):
    await plant.start()
    watch = plant.m.defrost
    now = dt_util.utcnow()
    event = {"at": now.isoformat(), "end": None, "ta": 1.5, "tb": -0.5, "te": None, "heat": None}
    for runs, interval in (([567], None), ([None, 567, 571], 569), ([567, 571, 90, 200], 569)):
        watch.events = [{**event, "run": run} for run in runs]
        assert watch.card_data(now)["interval"] == interval


async def test_zone_is_shown(plant):
    await plant.start()
    for ta, tb, zone in ((2, 1, "free"), (2, -5, "timed"), (2, -11, "now"), (-15, -11, "timed"), (-15, -5, "free")):
        plant.set(ta=ta, tb=tb)
        await plant.hass.async_block_till_done()
        assert state(plant) == zone, (ta, tb)
    await plant.switch("abtauen", True)
    assert state(plant) == "active"
    await plant.switch("abtauen", False)
    plant.set(tb="unavailable")
    await plant.hass.async_block_till_done()
    assert state(plant) == "unknown"


async def test_event_is_recorded_where_it_started(plant):
    await plant.start()
    await plant.switch("verdichter", True)
    plant.set(ta=1.2, tb=-9.5)
    await plant.wait(minutes=5)
    # Der Wärmetauscher ist schon warm, wenn die Meldung kommt
    plant.set(ta=1.3, tb=3)
    await plant.wait(seconds=30)
    await plant.switch("abtauen", True)
    begin = dt_util.utcnow()
    event = plant.m.defrost.last
    assert (event["ta"], event["tb"], event["end"], event["run"]) == (1.2, -9.5, None, None)
    await plant.wait(minutes=6)
    await plant.switch("abtauen", False)
    event = plant.m.defrost.last
    assert event["at"] == begin.isoformat()
    assert event["end"] == (begin + timedelta(minutes=6)).isoformat()
    assert state(plant, "sensor.abtaudiagnose_abtauvorgange_heute") == "1"
    assert state(plant, "sensor.abtaudiagnose_letztes_abtauen") == begin.isoformat(timespec="seconds")


async def test_running_time_since_last_defrost(plant):
    await plant.start()
    await plant.switch("verdichter", True)
    for _ in range(2):
        await plant.switch("abtauen", True)
        await plant.wait(minutes=5)
        await plant.switch("abtauen", False)
        assert plant.m.defrost.run == 0
        await plant.wait(minutes=30)
        await plant.switch("verdichter", False)
        await plant.wait(minutes=20)
        await plant.switch("verdichter", True)
        await plant.wait(minutes=10)
    assert plant.m.defrost.events[1]["run"] == 40
    await plant.reload()
    await plant.wait(minutes=5)
    assert 44 <= plant.m.defrost.run / 60 <= 45


async def test_heat_before_the_defrost(plant):
    await plant.start()
    await plant.switch("verdichter", True)
    plant.set(waerme=9000)
    await plant.wait(minutes=15)
    plant.set(waerme=5200)
    await plant.wait(minutes=11)
    # Fällt schon ab, bevor die Meldung kommt
    plant.set(waerme=300)
    await plant.wait(seconds=40)
    await plant.switch("abtauen", True)
    assert plant.m.defrost.last["heat"] == 5.2
    await plant.wait(minutes=5)
    await plant.switch("abtauen", False)
    plant.set(waerme="unavailable")
    await plant.wait(minutes=12)
    await plant.switch("abtauen", True)
    assert plant.m.defrost.last["heat"] is None


async def test_restart_and_dropouts_make_no_events(plant):
    await plant.start()
    await plant.switch("abtauen", True)
    await plant.wait(minutes=2)
    plant.hass.states.async_set("input_boolean.abtauen", "unavailable")
    await plant.wait(minutes=1)
    await plant.reload()
    plant.hass.states.async_set("input_boolean.abtauen", "on")
    await plant.wait(minutes=1)
    plant.hass.states.async_set("input_boolean.abtauen", "off")
    await plant.wait(minutes=1)
    assert len(plant.m.defrost.events) == 1 and plant.m.defrost.last["end"]


async def test_start_missed_during_restart_has_no_point(plant):
    await plant.start()
    await plant.wait(minutes=1)
    assert await plant.hass.config_entries.async_unload(plant.entry.entry_id)
    await plant.switch("abtauen", True)
    plant.set(tb=8)
    assert await plant.hass.config_entries.async_setup(plant.entry.entry_id)
    await plant.hass.async_block_till_done()
    assert (plant.m.defrost.last["ta"], plant.m.defrost.last["tb"]) == (None, None)


async def test_switched_off(plant):
    await plant.start()
    await plant.switch("abtauen", True)
    await plant.change("defrost", enabled=False)
    assert plant.m.defrost.last["end"] and state(plant) == "unknown"
    await plant.switch("abtauen", False)
    await plant.switch("abtauen", True)
    await plant.switch("abtauen", False)
    await plant.change("defrost", enabled=True)
    assert len(plant.m.defrost.events) == 1
    await plant.switch("abtauen", True)
    assert len(plant.m.defrost.events) == 2


async def test_old_events_are_dropped(plant):
    await plant.start()
    for days in (0, 20, 15):
        plant.freezer.tick(timedelta(days=days))
        await plant.wait(seconds=20)
        await plant.switch("abtauen", True)
        await plant.switch("abtauen", False)
    assert len(plant.m.defrost.events) == 2


async def test_without_message_only_the_position(plant):
    await plant.start(_without=["defrosting"])
    assert state(plant) == "free"
    assert plant.hass.states.get("sensor.abtaudiagnose_letztes_abtauen") is None
    assert plant.hass.states.get("number.abtaudiagnose_punkte_anzeigen_fur") is None


async def test_card_data(plant, hass_ws_client):
    await plant.start()
    client = await hass_ws_client(plant.hass)
    await client.send_json_auto_id({"type": "daikin_waermepumpe_addon/defrost"})
    assert (await client.receive_json())["success"]
    data = (await client.receive_json())["event"]
    assert (data["ready"], data["zone"], data["events"], data["run"]) == (True, "free", [], None)
    assert (data["upper_limit"], data["lower_limit"]) == (-2.2, -10.4)
    plant.set(tb=-7)
    await plant.hass.async_block_till_done()
    data = (await client.receive_json())["event"]
    assert (data["zone"], data["tb"]) == ("timed", -7)
    await plant.switch("abtauen", True)
    data = (await client.receive_json())["event"]
    assert data["active"] and data["events"][0]["zone"] == "timed" and data["today"] == 1
    # Vor dem ersten bekannten Abtauen ist die Laufzeit offen und damit auch der Auslöser
    assert data["events"][0]["cause"] is None
    assert (data["min_run"], data["max_run"], data["upper"][0], data["lower"][0]) == (25, 120, [-20, -11], [-20, -28])


async def test_events_of_older_versions_are_shown(plant):
    await plant.start()
    plant.m.defrost.events = [{"at": dt_util.utcnow().isoformat(), "end": None, "ta": 1, "tb": -6, "run": 50}]
    event = plant.m.defrost.card_data(dt_util.utcnow())["events"][0]
    assert (event["heat"], event["cause"]) == (None, "early")
