"""Abtaubild: Kamera schwenken, aufnehmen, Ringspeicher, Meldung."""

import asyncio
import io
from pathlib import Path
from unittest.mock import patch

from PIL import Image as Picture
import pytest

from homeassistant.components.camera import Image
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

MODULE = "custom_components.daikin_waermepumpe_addon.picture"
URL = "/api/daikin_waermepumpe_addon/abtaubild"
CAMERA = {"camera": "camera.garten", "camera_preset": "input_select.position"}


def jpeg(width=1280, height=720):
    out = io.BytesIO()
    Picture.new("RGB", (width, height), (40, 90, 60)).save(out, "JPEG")
    return out.getvalue()


@pytest.fixture
async def cam(plant, tmp_path):
    """Anlage mit schwenkbarer Kamera; der Ablauf steht in log."""
    hass = plant.hass
    hass.config.config_dir = str(tmp_path)
    plant.log, plant.sent, plant.image_ok, plant.content = [], [], True, jpeg()
    hass.states.async_set("camera.garten", "idle")
    hass.states.async_set("input_select.position", "Garten", {"options": ["Garten", "WP"]})

    async def move(call):
        if call.data["entity_id"] == ["input_select.position"] or call.data["entity_id"] == "input_select.position":
            plant.log.append(call.data["option"])

    async def message(call):
        plant.log.append("Meldung")
        plant.sent.append(dict(call.data))

    async def image(_hass, eid, timeout):
        assert eid == "camera.garten"
        if not plant.image_ok:
            plant.log.append("kein Bild")
            raise HomeAssistantError("Unable to get image")
        plant.log.append("Bild")
        return Image("image/jpeg", plant.content)

    async def sleep(_self, seconds):
        plant.log.append(seconds)

    hass.services.async_register("input_select", "select_option", move)
    hass.services.async_register("notify", "mobile_app_kai", message)
    hass.services.async_register("notify", "mobile_app_anna", message)
    with patch(f"{MODULE}.async_get_image", image), patch(f"{MODULE}.PictureTaker._async_wait", sleep):
        yield plant


async def defrost(plant):
    await plant.switch("abtauen", True)
    await plant.hass.async_block_till_done(wait_background_tasks=True)
    await plant.wait(minutes=3)
    await plant.switch("abtauen", False)
    await plant.wait(minutes=1)


def stored(plant):
    return sorted(p.name for p in Path(plant.hass.config.path("daikin_waermepumpe_addon", "abtaubilder")).iterdir())


async def test_moves_takes_sends_and_moves_back(cam):
    await cam.start(**CAMERA)
    await cam.change("picture", preset_at="WP", preset_after="Garten")
    await defrost(cam)
    assert cam.log == ["WP", 3, "Bild", "Garten", "Meldung"]
    (name,) = stored(cam)
    assert name == "20261230T080000Z.jpg"
    assert cam.sent == [{"title": "WP Abtauen", "message": "Es wird abgetaut! Auslöser: unbekannt",
                         "data": {"image": f"{URL}/{name}"}}]
    # Nicht im öffentlichen Ordner
    assert not Path(cam.hass.config.path("www")).exists()
    data = cam.m.defrost.card_data(dt_util.utcnow())
    assert data["events"][0]["picture"] == name
    assert data["pictures"] == [{"name": name, "at": "2026-12-30T08:00:00+00:00", "test": False}]


async def test_without_preset_the_camera_stays(cam):
    await cam.start(camera="camera.garten")
    await cam.change("picture", wait=0)
    await defrost(cam)
    assert cam.log == [0, "Bild", "Meldung"]
    assert cam.hass.states.get("select.abtaubild_kameraposition_danach") is None


async def test_everything_can_be_switched_off(cam):
    await cam.start(**CAMERA)
    await cam.change("picture", notify=False)
    await defrost(cam)
    assert cam.log == [3, "Bild"] and not cam.sent and len(stored(cam)) == 1
    await cam.change("picture", enabled=False)
    cam.log.clear()
    await defrost(cam)
    assert not cam.log and len(stored(cam)) == 1
    # Mitten im Abtauen eingeschaltet: Der Beginn ist vorbei
    await cam.switch("abtauen", True)
    await cam.change("picture", enabled=True)
    await cam.wait(minutes=1)
    assert not cam.log


async def test_own_targets(cam):
    await cam.start(**CAMERA, picture_notify=["service:mobile_app_anna", "entity:notify.tafel"])
    calls = []

    async def send(call):
        calls.append(dict(call.data))

    cam.hass.services.async_register("notify", "send_message", send)
    await defrost(cam)
    assert len(cam.sent) == 1 and "data" in cam.sent[0]
    # Entitäten nehmen kein Bild an
    assert len(calls) == 1 and "data" not in calls[0]


async def test_ring_keeps_the_newest(cam):
    await cam.start(**CAMERA)
    await cam.change("picture", keep=3, notify=False)
    for _ in range(5):
        await defrost(cam)
    names = stored(cam)
    assert names == cam.m.picture.files == [f"20261230T08{m:02}00Z.jpg" for m in (8, 12, 16)]
    # Fremde Dateien bleiben
    other = cam.m.picture.folder / "urlaub.jpg"
    other.write_bytes(b"x")
    await cam.change("picture", keep=1)
    await cam.hass.async_block_till_done(wait_background_tasks=True)
    assert stored(cam) == ["20261230T081600Z.jpg", "urlaub.jpg"]
    await cam.reload()
    assert cam.m.picture.files == ["20261230T081600Z.jpg"]


async def test_message_without_picture(cam):
    await cam.start(**CAMERA)
    await cam.change("picture", preset_at="WP", preset_after="Garten")
    cam.image_ok = False
    await defrost(cam)
    assert cam.log == ["WP", 3, "kein Bild", 2, "kein Bild", "Garten", "Meldung"]
    assert cam.sent[0]["message"].endswith("Die Kamera hat kein Bild geliefert.") and "data" not in cam.sent[0]


async def test_placeholders(cam):
    cam.set(ta=1.5, tb=-0.5)
    await cam.start(**CAMERA)
    await cam.change("picture", title="Abtauen {uhrzeit}", message="{ausloeser}|{aussen}|{waermetauscher}|{laufzeit}|{anderes}")
    await defrost(cam)
    cam.m.defrost.run = 571 * 60
    await defrost(cam)
    assert cam.sent[0]["title"] == "Abtauen 09:00"
    assert cam.sent[0]["message"] == "unbekannt|1,5|-0,5|–|{anderes}"
    assert cam.sent[1]["message"] == "Ölrückführung (vermutet)|1,5|-0,5|9:31 h|{anderes}"


async def test_button_sends_even_without_notify(cam):
    await cam.start(**CAMERA)
    await cam.change("picture", enabled=False, notify=False)
    await cam.hass.services.async_call("button", "press", {"entity_id": "button.abtaubild_testbild"}, blocking=True)
    await cam.hass.async_block_till_done(wait_background_tasks=True)
    assert cam.sent[0]["title"] == "Test: WP Abtauen"
    assert cam.m.picture.card_data()[0]["test"] is True


async def test_entities(cam):
    await cam.start(**CAMERA)
    hass = cam.hass
    select = hass.states.get("select.abtaubild_kameraposition_fur_das_bild")
    assert select.state == "stay" and select.attributes["options"] == ["stay", "Garten", "WP"]
    await hass.services.async_call("select", "select_option", {"entity_id": select.entity_id, "option": "WP"}, blocking=True)
    assert cam.m.settings["picture"]["preset_at"] == "WP"
    # Kamera weg: Die Wahl bleibt stehen
    hass.states.async_remove("input_select.position")
    await cam.wait(seconds=10)
    await cam.change("picture", wait=5)
    select = hass.states.get(select.entity_id)
    assert select.state == "WP" and select.attributes["options"] == ["stay", "WP"]
    await hass.services.async_call("select", "select_option", {"entity_id": select.entity_id, "option": "stay"}, blocking=True)
    assert cam.m.settings["picture"]["preset_at"] is None
    await hass.services.async_call("text", "set_value", {"entity_id": "text.abtaubild_titel", "value": "Hallo"}, blocking=True)
    assert cam.m.settings["picture"]["title"] == "Hallo"
    assert hass.states.get("image.abtaubild_letztes_bild").state == "unknown"
    await defrost(cam)
    assert hass.states.get("image.abtaubild_letztes_bild").state == "2026-12-30T08:00:10+00:00"


async def test_restart_in_the_middle_moves_back(cam):
    await cam.start(**CAMERA)
    await cam.change("picture", preset_at="WP", preset_after="Garten")

    async def forever(_self, _seconds):
        await asyncio.Event().wait()

    with patch(f"{MODULE}.PictureTaker._async_wait", forever):
        await cam.switch("abtauen", True)
        assert cam.log == ["WP"]
        await cam.reload()
    assert cam.log == ["WP", "Garten"] and not cam.sent
    # Nach dem Neustart läuft das Abtauen schon, es gibt kein zweites Bild
    await cam.wait(minutes=1)
    assert cam.log == ["WP", "Garten"]


async def test_dropout_takes_no_second_picture(cam):
    await cam.start(**CAMERA)
    await cam.switch("abtauen", True)
    await cam.hass.async_block_till_done(wait_background_tasks=True)
    cam.hass.states.async_set("input_boolean.abtauen", "unavailable")
    await cam.wait(seconds=30)
    cam.hass.states.async_set("input_boolean.abtauen", "on")
    await cam.wait(seconds=30)
    assert cam.log.count("Bild") == 1


async def test_view_needs_login(cam, hass_client, hass_client_no_auth):
    await cam.start(**CAMERA)
    await defrost(cam)
    (name,) = cam.m.picture.files
    guest, user = await hass_client_no_auth(), await hass_client()
    assert (await guest.get(f"{URL}/{name}")).status == 401
    full = await user.get(f"{URL}/{name}")
    assert full.status == 200 and full.content_type == "image/jpeg" and await full.read() == cam.content
    small = Picture.open(io.BytesIO(await (await user.get(f"{URL}/{name}?klein")).read()))
    assert small.size == (320, 180)
    (cam.m.picture.folder / "urlaub.jpg").write_bytes(b"x")
    for wrong in ("20200101T000000Z.jpg", "urlaub.jpg"):
        assert (await user.get(f"{URL}/{wrong}")).status == 404


async def test_removing_deletes_the_pictures(cam):
    await cam.start(**CAMERA)
    await defrost(cam)
    folder = cam.m.picture.folder
    assert folder.is_dir()
    await cam.hass.config_entries.async_remove(cam.entry.entry_id)
    await cam.hass.async_block_till_done()
    assert not folder.parent.exists()


async def test_not_set_up_without_camera(plant):
    await plant.start()
    registry = er.async_get(plant.hass)
    assert not [e for e in er.async_entries_for_config_entry(registry, plant.entry.entry_id) if e.unique_id.startswith("picture_")]
    assert plant.m.defrost.card_data(dt_util.utcnow())["pictures"] == []
