"""Takterkennung."""


async def cycle(plant, on=5, off=10):
    await plant.switch("verdichter", True)
    await plant.wait(minutes=on)
    await plant.switch("verdichter", False)
    await plant.wait(minutes=off)


async def test_alert_and_pause(plant):
    await plant.start()
    for _ in range(3):
        await cycle(plant)
    assert not plant.messages and plant.m.compressor.count
    await plant.switch("verdichter", True)
    assert len(plant.messages) == 1
    _, title, text = plant.messages[0]
    assert title == "Wärmepumpe taktet"
    assert text == ("Der Verdichter ist in den letzten 2 Stunden 4-mal gestartet."
                    " Laufzeiten: 5, 5, 5 Minuten.")
    await plant.switch("verdichter", False)
    for _ in range(20):
        await cycle(plant)
    assert len(plant.messages) == 1
    for _ in range(6):
        await cycle(plant)
    assert len(plant.messages) == 2


async def test_normal_operation(plant):
    await plant.start()
    for _ in range(6):
        await cycle(plant, on=40, off=10)
    assert not plant.messages


async def test_connection_loss_is_no_start(plant, hass):
    await plant.start()
    await plant.switch("verdichter", True)
    for _ in range(10):
        hass.states.async_set("input_boolean.verdichter", "unavailable")
        await plant.wait(seconds=30)
        hass.states.async_set("input_boolean.verdichter", "on")
        await plant.wait(seconds=30)
    assert hass.states.get("sensor.wp_verdichter_starts_im_zeitraum").state == "1"
    assert not plant.messages


async def test_settings_and_restart(plant, hass):
    await plant.start()
    await plant.change("compressor", starts=2, minutes=30)
    await cycle(plant)
    await plant.reload()
    assert not plant.messages
    await plant.switch("verdichter", True)
    assert len(plant.messages) == 1 and "30 Minuten 2-mal" in plant.messages[0][2]
    assert hass.states.get("binary_sensor.wp_verdichter_taktet").state == "on"
    await plant.wait(minutes=31)
    assert hass.states.get("binary_sensor.wp_verdichter_taktet").state == "off"
    assert hass.states.get("sensor.wp_verdichter_starts_heute").state == "2"
    await plant.at("2026-12-31 00:00:10")
    assert hass.states.get("sensor.wp_verdichter_starts_heute").state == "0"


async def test_disabled(plant):
    await plant.start()
    await plant.change("compressor", enabled=False)
    for _ in range(6):
        await cycle(plant)
    assert not plant.messages


async def test_without_target_shows_in_home_assistant(plant, hass):
    from homeassistant.components.persistent_notification import _async_get_or_create_notifications as notes
    await plant.start(_without=["notify"])
    for _ in range(4):
        await cycle(plant)
    assert [n["title"] for n in notes(hass).values()] == ["Wärmepumpe taktet"]


async def test_test_button(plant, hass):
    await plant.start()
    await hass.services.async_call("button", "press",
        {"entity_id": "button.wp_verdichter_testmeldung_senden"}, blocking=True)
    assert plant.messages[0][1] == "Testmeldung"


async def test_only_show(plant, hass):
    await plant.start()
    await plant.change("compressor", notify=False)
    for _ in range(4):
        await cycle(plant)
    assert not plant.messages
    assert hass.states.get("binary_sensor.wp_verdichter_taktet").state == "on"
    await plant.change("compressor", notify=True)
    assert len(plant.messages) == 1
