"""Einrichtung, Einstellungen und Beschriftungen."""

import json
from pathlib import Path

import pytest

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .conftest import DOMAIN, OPTIONS

ROOT = Path(__file__).parent.parent / "custom_components" / DOMAIN


async def test_flow_guesses_known_entities(hass, plant):
    for eid in ("sensor.daikin_can_warmwassertemperatur", "number.daikin_can_t_ww_soll_1",
                "button.daikin_can_warmwasser_bereiten", "binary_sensor.daikin_can_verdichter",
                "switch.daikin_can_raumthermostat", "switch.heizstab_warmepumpe",
                "sensor.shellypro3em_00aabbccddee_total_active_power",
                "sensor.shelly_wp_total_active_power",
                "sensor.ms_a2_speicher_soc_system", "weather.ort",
                "sensor.netatmo_outdoor_temperatur"):
        hass.states.async_set(eid, "1")
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    guess = {str(k): k.description["suggested_value"] for k in flow["data_schema"].schema
             if k.description and "suggested_value" in k.description}
    assert len(guess) == 10
    assert guess["grid"] == "sensor.shellypro3em_00aabbccddee_total_active_power"
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert result["errors"] == {"base": "incomplete"}
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], OPTIONS)
    assert result["type"] == "create_entry" and result["title"] == "Daikin Wärmepumpe Add-On"
    await hass.async_block_till_done()
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert again["reason"] == "single_instance_allowed"


async def test_options_remove_function(hass, plant):
    await plant.start()
    devices = dr.async_get(hass)
    names = lambda: {d.name for d in dr.async_entries_for_config_entry(devices, plant.entry.entry_id)}
    assert names() == {"WP Warmwasser", "WP Heizstab", "WP Verdichter", "WP Sperre"}
    flow = await hass.config_entries.options.async_init(plant.entry.entry_id)
    left = {k: v for k, v in OPTIONS.items() if k != "contact"}
    await hass.config_entries.options.async_configure(flow["flow_id"], left)
    await hass.async_block_till_done()
    assert names() == {"WP Warmwasser", "WP Heizstab", "WP Verdichter"}
    assert hass.states.get("switch.wp_sperre_zeitsteuerung") is None


async def test_all_entities_have_texts(hass, plant):
    await plant.start()
    entries = er.async_entries_for_config_entry(er.async_get(hass), plant.entry.entry_id)
    assert len(entries) == 43
    icons = json.loads((ROOT / "icons.json").read_text())["entity"]
    for language in ("de", "en"):
        texts = json.loads((ROOT / "translations" / f"{language}.json").read_text())
        used = set()
        for entry in entries:
            text = texts["entity"][entry.domain][entry.translation_key]
            assert text["name"] and entry.translation_key in icons[entry.domain]
            used.add((entry.domain, entry.translation_key))
            for option in (entry.capabilities or {}).get("options", []):
                assert text["state"][option]
        assert used == {(d, k) for d, v in texts["entity"].items() for k in v}
        assert set(texts["config"]["step"]["user"]["data"]) == set(OPTIONS)
    for entry in entries:
        assert hass.states.get(entry.entity_id).state != "unavailable", entry.entity_id


async def call(hass, domain, service, eid, **data):
    await hass.services.async_call(domain, service, {"entity_id": eid, **data}, blocking=True)
    await hass.async_block_till_done()


async def test_every_setting_is_editable(hass, plant):
    await plant.start()
    await call(hass, "number", "set_value", "number.wp_warmwasser_nachladen_unter_soll", value=4.5)
    await call(hass, "time", "set_value", "time.wp_warmwasser_nachladen_fruhestens", time="12:00")
    await call(hass, "switch", "turn_off", "switch.wp_warmwasser_nachladen_auch_im_heizstab_zeitraum")
    await call(hass, "date", "set_value", "date.wp_heizstab_zeitraum_anfang", date="2026-04-15")
    await call(hass, "date", "set_value", "date.wp_heizstab_zeitraum_ende", date="2026-10-20")
    await call(hass, "number", "set_value", "number.wp_heizstab_ein_einspeisung_ab", value=3000)
    await call(hass, "number", "set_value", "number.wp_heizstab_aus_wasser_ab", value=58.5)
    await call(hass, "number", "set_value", "number.wp_verdichter_takten_ab_anzahl_starts", value=6)
    await call(hass, "number", "set_value", "number.wp_verdichter_takten_im_zeitraum_von", value=90)
    await call(hass, "time", "set_value", "time.wp_sperre_sperren_um", time="21:15")
    await call(hass, "number", "set_value", "number.wp_warmwasser_abgleich", value=1.5)
    await call(hass, "switch", "turn_off", "switch.wp_warmwasser_aussentemperatur_abgleichen")
    await plant.reload()
    s = plant.m.settings
    assert (s["water"]["diff"], s["water"]["from"], s["water"]["in_season"]) == (4.5, "12:00", False)
    assert (s["heater"]["start"], s["heater"]["end"]) == ("04-15", "10-20")
    assert (s["heater"]["surplus"], s["heater"]["off_above"]) == (3000, 58.5)
    assert (s["compressor"]["starts"], s["compressor"]["minutes"]) == (6, 90)
    assert (s["lock"]["lock"], s["lock"]["release"]) == ("21:15", "07:00")
    assert (s["water"]["tolerance"], s["water"]["compare"]) == (1.5, False)
    # Angezeigt wird der nächste Zeitraum
    assert hass.states.get("date.wp_heizstab_zeitraum_anfang").state == "2027-04-15"
    assert hass.states.get("date.wp_heizstab_zeitraum_ende").state == "2027-10-20"
    assert hass.states.get("sensor.wp_sperre_nachste_sperre").state == "2026-12-30T20:15:00+00:00"


async def test_impossible_values_are_refused(hass, plant):
    await plant.start()
    with pytest.raises(ServiceValidationError, match="mindestens 2 °C"):
        await call(hass, "number", "set_value", "number.wp_heizstab_aus_wasser_ab", value=48)
    with pytest.raises(ServiceValidationError, match="nach „Von“"):
        await call(hass, "time", "set_value", "time.wp_warmwasser_nachladen_spatestens", time="10:00")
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


async def test_leap_day():
    from datetime import date
    from custom_components.daikin_waermepumpe_addon.schedule import in_season, season_dates
    assert season_dates("02-29", "03-31", date(2027, 1, 1)) == (date(2027, 2, 28), date(2027, 3, 31))
    assert season_dates("11-01", "01-31", date(2027, 1, 5)) == (date(2026, 11, 1), date(2027, 1, 31))
    assert season_dates("05-01", "09-30", date(2026, 10, 1)) == (date(2027, 5, 1), date(2027, 9, 30))
    assert in_season("11-01", "01-31", date(2026, 12, 5)) and not in_season("05-01", "09-30", date(2026, 10, 1))


async def test_diagnostics(hass, plant):
    from custom_components.daikin_waermepumpe_addon.diagnostics import async_get_config_entry_diagnostics
    await plant.start()
    data = await async_get_config_entry_diagnostics(hass, plant.entry)
    assert data["zustaende"]["water_temp"] == "50" and data["stand"]["lock"]["locked"] is False


async def test_every_function_can_be_switched_off(hass, summer):
    """Alles aus: Die Integration schaltet und meldet nichts mehr."""
    summer.set(ww_ist=20, netz=-9000)
    await summer.start()
    for eid in ("switch.wp_warmwasser_nachladen_warmster_tageszeitpunkt", "switch.wp_heizstab_automatik",
                "switch.wp_verdichter_takterkennung", "switch.wp_sperre_zeitsteuerung"):
        await call(hass, "switch", "turn_off", eid)
        assert hass.states.get(eid).state == "off"
    await summer.reload()
    for hour in range(10, 24):
        await summer.at(f"2026-07-15 {hour}:00:00")
        await summer.wait(minutes=1)
        for on in (True, False, True, False):
            await summer.switch("verdichter", on)
    assert not summer.presses and not summer.messages
    assert not summer.on("heizstab") and not summer.on("kontakt")


async def test_update_from_1_0_0(hass, hass_storage, plant):
    """Alte Einstellungen bleiben, Sonnenstand und Versatz entfallen."""
    hass_storage[DOMAIN] = {"version": 1, "minor_version": 1, "key": DOMAIN, "data": {
        "settings": {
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
    for domain, key in (("select", "lock_lock_type"), ("number", "lock_release_offset"), ("sensor", "water_next_check")):
        registry.async_get_or_create(domain, DOMAIN, key, config_entry=entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    settings = entry.runtime_data.settings
    assert settings["lock"] == {"enabled": True, "lock": "21:30", "release": "06:15"}
    assert settings["water"]["diff"] == 4 and settings["water"]["tolerance"] == 2
    left = {e.unique_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)}
    assert not left & {"lock_lock_type", "lock_release_offset", "water_next_check"}
    assert plant.warmest() == "14:00"
