"""Einrichtung, Einstellungen und Beschriftungen."""

import json
from pathlib import Path

import pytest

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .conftest import DOMAIN, OPTIONS

FORM = {k: v for k, v in OPTIONS.items() if k != "rooms"}
ROOT = Path(__file__).parent.parent / "custom_components" / DOMAIN


async def test_flow_guesses_known_entities(hass, plant):
    for eid in ("sensor.daikin_can_warmwassertemperatur", "number.daikin_can_t_ww_soll_1",
                "button.daikin_can_warmwasser_bereiten", "binary_sensor.daikin_can_verdichter",
                "switch.daikin_can_raumthermostat", "switch.heizstab_warmepumpe",
                "sensor.shellypro3em_00aabbccddee_total_active_power",
                "sensor.shelly_wp_total_active_power",
                "sensor.ms_a2_speicher_soc_system", "weather.ort",
                "sensor.netatmo_outdoor_temperatur", "select.daikin_can_betriebsmodus",
                "input_number.temperatur_heute", "sensor.daikin_can_tvbh",
                "sensor.daikin_can_thermische_leistung", "sensor.daikin_can_betriebsart",
                "sensor.daikin_uart_aussenlufttemperatur", "sensor.daikin_uart_temperatur_lamellenwarmetauscher",
                "sensor.daikin_uart_verdampfungstemperatur",
                "binary_sensor.daikin_uart_abtauvorgang", "sensor.power_highest_peak_time_today"):
        hass.states.async_set(eid, "1")
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    guess = {str(k): k.description["suggested_value"] for k in flow["data_schema"].schema
             if k.description and "suggested_value" in k.description}
    assert len(guess) == 21
    assert guess["grid"] == "sensor.shellypro3em_00aabbccddee_total_active_power"
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert result["errors"] == {"base": "incomplete"}
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], FORM)
    assert result["type"] == "create_entry" and result["title"] == "Daikin Wärmepumpe Add-On"
    await hass.async_block_till_done()
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert again["reason"] == "single_instance_allowed"


async def options_step(hass, plant, step):
    menu = await hass.config_entries.options.async_init(plant.entry.entry_id)
    assert menu["type"] == "menu"
    return await hass.config_entries.options.async_configure(menu["flow_id"], {"next_step_id": step})


async def test_options_remove_function(hass, plant):
    await plant.start()
    devices = dr.async_get(hass)
    names = lambda: {d.name for d in dr.async_entries_for_config_entry(devices, plant.entry.entry_id)}
    assert names() == {"Warmwasser nachladen", "Heizstab Automatik", "Takterkennung", "WP Sperre", "Kühlbetrieb", "Arbeitszahl", "Abtaudiagnose", "Räume"}
    flow = await options_step(hass, plant, "entities")
    left = {k: v for k, v in FORM.items() if k != "contact"}
    await hass.config_entries.options.async_configure(flow["flow_id"], left)
    await hass.async_block_till_done()
    assert names() == {"Warmwasser nachladen", "Heizstab Automatik", "Takterkennung", "Kühlbetrieb", "Arbeitszahl", "Abtaudiagnose", "Räume"}
    assert hass.states.get("switch.wp_sperre_zeitsteuerung") is None


async def test_all_entities_have_texts(hass, plant):
    await plant.start(camera="camera.garten", camera_preset="input_select.modus")
    entries = er.async_entries_for_config_entry(er.async_get(hass), plant.entry.entry_id)
    assert len(entries) == 100
    icons = json.loads((ROOT / "icons.json").read_text())["entity"]
    for language in ("de", "en"):
        texts = json.loads((ROOT / "translations" / f"{language}.json").read_text())
        used = set()
        for entry in entries:
            text = texts["entity"][entry.domain][entry.translation_key]
            assert text["name"] and entry.translation_key in icons[entry.domain]
            used.add((entry.domain, entry.translation_key))
            for option in (entry.capabilities or {}).get("options", []):
                # Die Positionen heißen so, wie die Kamera sie nennt
                if "preset" not in entry.translation_key or option == "stay":
                    assert text["state"][option]
        assert used == {(d, k) for d, v in texts["entity"].items() for k in v}
        assert set(texts["config"]["step"]["user"]["data"]) == set(FORM) | {"camera", "camera_preset", "picture_notify"}
    for entry in entries:
        assert hass.states.get(entry.entity_id).state != "unavailable", entry.entity_id


async def call(hass, domain, service, eid, **data):
    await hass.services.async_call(domain, service, {"entity_id": eid, **data}, blocking=True)
    await hass.async_block_till_done()


async def test_every_setting_is_editable(hass, plant):
    await plant.start()
    await call(hass, "number", "set_value", "number.warmwasser_nachladen_nachladen_unter_soll", value=4.5)
    await call(hass, "time", "set_value", "time.warmwasser_nachladen_nachladen_fruhestens", time="12:00")
    await call(hass, "switch", "turn_off", "switch.warmwasser_nachladen_nachladen_auch_im_heizstab_zeitraum")
    await call(hass, "select", "select_option", "select.heizstab_automatik_zeitraum_anfang_monat", option="april")
    await call(hass, "number", "set_value", "number.heizstab_automatik_zeitraum_anfang_tag", value=15)
    await call(hass, "number", "set_value", "number.heizstab_automatik_zeitraum_ende_tag", value=20)
    await call(hass, "select", "select_option", "select.heizstab_automatik_zeitraum_ende_monat", option="october")
    await call(hass, "number", "set_value", "number.heizstab_automatik_ein_einspeisung_ab", value=3000)
    await call(hass, "number", "set_value", "number.heizstab_automatik_aus_wasser_ab", value=58.5)
    await call(hass, "number", "set_value", "number.takterkennung_takten_ab_anzahl_starts", value=6)
    await call(hass, "number", "set_value", "number.takterkennung_takten_im_zeitraum_von", value=90)
    await call(hass, "time", "set_value", "time.wp_sperre_sperren_um", time="21:15")
    await call(hass, "number", "set_value", "number.warmwasser_nachladen_abgleich", value=1.5)
    await call(hass, "switch", "turn_off", "switch.warmwasser_nachladen_aussentemperatur_abgleichen")
    await plant.reload()
    s = plant.m.settings
    assert (s["water"]["diff"], s["water"]["from"], s["water"]["in_season"]) == (4.5, "12:00", False)
    assert (s["heater"]["start"], s["heater"]["end"]) == ("04-15", "10-20")
    assert (s["heater"]["surplus"], s["heater"]["off_above"]) == (3000, 58.5)
    assert (s["compressor"]["starts"], s["compressor"]["minutes"]) == (6, 90)
    assert (s["lock"]["lock"], s["lock"]["release"]) == ("21:15", "07:00")
    assert (s["water"]["tolerance"], s["water"]["compare"]) == (1.5, False)
    assert hass.states.get("select.heizstab_automatik_zeitraum_anfang_monat").state == "april"
    assert hass.states.get("number.heizstab_automatik_zeitraum_anfang_tag").state == "15"
    assert hass.states.get("sensor.wp_sperre_nachste_sperre").state == "2026-12-30T20:15:00+00:00"


async def test_impossible_values_are_refused(hass, plant):
    await plant.start()
    with pytest.raises(ServiceValidationError, match="mindestens 2 °C"):
        await call(hass, "number", "set_value", "number.heizstab_automatik_aus_wasser_ab", value=48)
    with pytest.raises(ServiceValidationError, match="Ende muss nach dem Anfang"):
        await call(hass, "time", "set_value", "time.warmwasser_nachladen_nachladen_spatestens", time="10:00")
    assert plant.m.settings["heater"]["off_above"] == 55


async def test_rename_is_followed(hass, plant):
    registry = er.async_get(hass)
    await plant.start()
    eid = registry.async_get("input_boolean.kontakt")
    if eid is None:
        pytest.skip("Helfer ohne Registereintrag")
    registry.async_update_entity("input_boolean.kontakt", new_entity_id="input_boolean.neu")
    await hass.async_block_till_done()
    assert plant.entry.options["contact"] == "input_boolean.neu"


async def test_month_lengths(hass, plant):
    await plant.start()
    start = lambda: plant.m.settings["heater"]["start"]
    day, month = "number.heizstab_automatik_zeitraum_anfang_tag", "select.heizstab_automatik_zeitraum_anfang_monat"
    await call(hass, "number", "set_value", day, value=31)
    assert start() == "05-31"
    await call(hass, "select", "select_option", month, option="february")
    assert start() == "02-29"
    with pytest.raises(ServiceValidationError, match="gibt es im gewählten Monat nicht"):
        await call(hass, "number", "set_value", day, value=30)
    assert start() == "02-29"


async def test_season_repeats_every_year():
    from datetime import date
    from custom_components.daikin_waermepumpe_addon.schedule import in_season
    for year in range(2026, 2036):
        assert not in_season("05-01", "09-30", date(year, 4, 30))
        assert in_season("05-01", "09-30", date(year, 5, 1))
        assert in_season("05-01", "09-30", date(year, 9, 30))
        assert not in_season("05-01", "09-30", date(year, 10, 1))
        assert in_season("11-01", "02-29", date(year, 2, 28))
        assert not in_season("11-01", "02-29", date(year, 3, 1))


async def test_diagnostics(hass, plant):
    from custom_components.daikin_waermepumpe_addon.diagnostics import async_get_config_entry_diagnostics
    await plant.start()
    data = await async_get_config_entry_diagnostics(hass, plant.entry)
    assert data["zustaende"]["water_temp"] == "50" and data["stand"]["lock"]["locked"] is False


async def test_every_function_can_be_switched_off(hass, summer):
    """Alles aus: Die Integration schaltet und meldet nichts mehr."""
    summer.set(ww_ist=20, netz=-9000, heute=40)
    await summer.start()
    for eid in ("switch.warmwasser_nachladen_nachladen_warmster_tageszeitpunkt", "switch.heizstab_automatik_aktiv",
                "switch.takterkennung_aktiv", "switch.wp_sperre_zeitsteuerung",
                "switch.kuhlbetrieb_aktiv", "switch.arbeitszahl_aktiv"):
        await call(hass, "switch", "turn_off", eid)
        assert hass.states.get(eid).state == "off"
    await summer.set_mode("heating")
    await summer.reload()
    for hour in range(10, 24):
        await summer.at(f"2026-07-15 {hour}:00:00")
        await summer.wait(minutes=1)
        for on in (True, False, True, False):
            await summer.switch("verdichter", on)
    assert not summer.presses and not summer.messages
    assert not summer.on("heizstab") and not summer.on("kontakt") and summer.mode() == "heating"


async def test_update_from_1_0_0(hass, hass_storage, plant):
    """Alte Einstellungen bleiben, Sonnenstand und Versatz entfallen."""
    hass_storage[DOMAIN] = {"version": 1, "minor_version": 1, "key": DOMAIN, "data": {
        "settings": {
            "heater": {"start": "04-20", "end": "10-05"},
            "water": {"enabled": True, "diff": 4.0, "from": "12:00", "to": "16:00", "in_season": True},
            "lock": {"enabled": True, "lock": {"type": "sunset", "time": "21:30", "offset": -90},
                     "release": {"type": "sunrise", "time": "06:15", "offset": 90}}},
        "water": {"plan": {"day": "2026-12-30", "at": "2026-12-30T13:00:00+00:00", "temp": 7.9, "done": False},
                  "result": None, "last_start": None},
        "lock": {"applied": False}}}
    registry = er.async_get(hass)
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    entry = MockConfigEntry(domain=DOMAIN, title="x", options=OPTIONS)
    entry.add_to_hass(hass)
    for domain, key in (("select", "lock_lock_type"), ("date", "heater_start"), ("sensor", "efficiency_electric_day"), ("sensor", "efficiency_thermal_year"), ("date", "heater_end"), ("number", "lock_release_offset"), ("sensor", "water_next_check")):
        registry.async_get_or_create(domain, DOMAIN, key, config_entry=entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    settings = entry.runtime_data.settings
    assert settings["lock"] == {"enabled": True, "lock": "21:30", "release": "06:15"}
    assert settings["water"]["diff"] == 4 and settings["water"]["tolerance"] == 2
    left = {e.unique_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)}
    assert (settings["heater"]["start"], settings["heater"]["end"]) == ("04-20", "10-05")
    assert not left & {"efficiency_electric_day", "efficiency_thermal_year", "heater_start", "heater_end", "lock_lock_type", "lock_release_offset", "water_next_check"}
    assert plant.warmest() == "14:00"


async def test_new_fields_are_filled_once(hass, plant):
    """Nach einem Update sind neue Felder vorausgefüllt, geleerte bleiben leer."""
    hass.states.async_set("select.daikin_can_betriebsmodus", "standby")
    hass.states.async_set("input_number.temperatur_heute", "20")
    await plant.start(_without=["mode", "day_temp"])

    async def suggested():
        flow = await options_step(hass, plant, "entities")
        return flow["flow_id"], {str(k): k.description["suggested_value"] for k in flow["data_schema"].schema
                                 if k.description and "suggested_value" in k.description}

    flow_id, found = await suggested()
    assert found["mode"] == "select.daikin_can_betriebsmodus" and found["heater"] == OPTIONS["heater"]
    left = {k: v for k, v in found.items() if k != "mode"}
    await hass.config_entries.options.async_configure(flow_id, left)
    await hass.async_block_till_done()
    _, found = await suggested()
    assert "mode" not in found and found["day_temp"] == "input_number.temperatur_heute"


async def test_rooms_as_text_and_list(hass, plant):
    await plant.start(_without=["rooms"])
    assert hass.states.get("switch.kuhlbetrieb_taupunktwachter") is None
    rooms = [{"name": "Bad", "etage": "OG", "taupunkt": "sensor.bad_tp"}]
    flow = await options_step(hass, plant, "rooms_text")
    result = await hass.config_entries.options.async_configure(flow["flow_id"], {"rooms": [{"name": "Bad"}]})
    assert result["errors"] == {"base": "rooms"} and "Bad" in result["description_placeholders"]["reason"]
    result = await hass.config_entries.options.async_configure(flow["flow_id"], {"rooms": "Unsinn"})
    assert result["errors"] == {"base": "rooms"}
    await hass.config_entries.options.async_configure(flow["flow_id"], {"rooms": rooms})
    await hass.async_block_till_done()
    assert hass.states.get("switch.kuhlbetrieb_taupunktwachter").state == "on"
    flow = await options_step(hass, plant, "rooms")
    more = [*rooms, {"name": "Flur", "etage": "", "temperatur": "sensor.flur_t", "feuchte": "sensor.flur_f"}]
    await hass.config_entries.options.async_configure(flow["flow_id"], {"rooms": more})
    await hass.async_block_till_done()
    assert [r["name"] for r in plant.entry.options["rooms"]] == ["Bad", "Flur"]
    # Entitäten zu ändern lässt die Räume stehen
    flow = await options_step(hass, plant, "entities")
    await hass.config_entries.options.async_configure(flow["flow_id"], FORM)
    await hass.async_block_till_done()
    assert len(plant.entry.options["rooms"]) == 2


async def test_room_sensors_follow_the_list(hass, plant):
    await plant.start()
    assert hass.states.get("sensor.raume_flur_taupunkt").state == "11.1"
    assert hass.states.get("sensor.raume_bad_taupunkt").state == "12.0"
    flow = await options_step(hass, plant, "rooms_text")
    double = [{"name": "Bad", "taupunkt": "sensor.a"}, {"name": "bad", "taupunkt": "sensor.b"}]
    result = await hass.config_entries.options.async_configure(flow["flow_id"], {"rooms": double})
    assert "gibt es schon" in result["description_placeholders"]["reason"]
    flur = [{"name": "Flur", "temperatur": "sensor.flur_t", "feuchte": "sensor.flur_f"}]
    await hass.config_entries.options.async_configure(flow["flow_id"], {"rooms": flur})
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    assert registry.async_get("sensor.raume_bad_taupunkt") is None
    assert registry.async_get("sensor.raume_flur_taupunkt")
    flow = await options_step(hass, plant, "rooms")
    await hass.config_entries.options.async_configure(flow["flow_id"], {"rooms": []})
    await hass.async_block_till_done()
    assert registry.async_get("sensor.raume_flur_taupunkt") is None
    assert "Räume" not in {d.name for d in dr.async_entries_for_config_entry(dr.async_get(hass), plant.entry.entry_id)}


async def test_own_sensor_is_only_a_fallback(hass, plant):
    plant.set(alt=5)
    await plant.start(rooms=[{"name": "Flur", "temperatur": "sensor.flur_t", "feuchte": "sensor.flur_f", "taupunkt": "sensor.alt"}])
    assert hass.states.get("sensor.raume_flur_taupunkt").state == "11.1"
    plant.set(flur_f="unavailable")
    await plant.wait(minutes=1)
    assert hass.states.get("sensor.raume_flur_taupunkt").state == "5.0"


async def test_rooms_are_suggested_from_areas(hass, plant):
    from homeassistant.helpers import area_registry as ar, floor_registry as fr
    floors, areas, devices, registry = fr.async_get(hass), ar.async_get(hass), dr.async_get(hass), er.async_get(hass)
    ground = floors.async_create("Erdgeschoss", level=0)
    upper = floors.async_create("Obergeschoss", level=1)
    await plant.start(_without=["rooms"])
    hass.states.async_set("sensor.bad_t", "24", {"device_class": "temperature"})
    hass.states.async_set("sensor.bad_f", "60", {"device_class": "humidity"})

    def device(area, name, kinds):
        entry = devices.async_get_or_create(config_entry_id=plant.entry.entry_id, identifiers={("test", name)}, name=name)
        devices.async_update_device(entry.id, area_id=area.id)
        for kind in kinds:
            registry.async_get_or_create("sensor", "test", f"{name}_{kind}", suggested_object_id=f"{name}_{kind}",
                                         device_id=entry.id, original_device_class=kind)

    kitchen = areas.async_create("Küche", floor_id=ground.floor_id)
    device(kitchen, "kueche", ["temperature", "humidity"])
    attic = areas.async_create("Dach", floor_id=upper.floor_id)
    device(attic, "dach", ["temperature"])
    bath = areas.async_create("Bad", floor_id=upper.floor_id)
    areas.async_update(bath.id, temperature_entity_id="sensor.bad_t", humidity_entity_id="sensor.bad_f")
    flow = await options_step(hass, plant, "rooms")
    key = next(iter(flow["data_schema"].schema))
    assert key.description["suggested_value"] == [
        {"name": "Küche", "etage": "Erdgeschoss", "temperatur": "sensor.kueche_temperature", "feuchte": "sensor.kueche_humidity"},
        {"name": "Bad", "etage": "Obergeschoss", "temperatur": "sensor.bad_t", "feuchte": "sensor.bad_f"},
    ]
