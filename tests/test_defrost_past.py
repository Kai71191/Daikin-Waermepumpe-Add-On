"""Frühere Abtauvorgänge aus der Aufzeichnung."""

from datetime import timedelta

import pytest
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from homeassistant.util import dt as dt_util

from .conftest import Plant


@pytest.fixture(autouse=True)
def _custom(recorder_mock, enable_custom_integrations):
    """Die Aufzeichnung muss vor Home Assistant bereitstehen."""


async def test_past_comes_from_the_recorder(recorder_mock, hass, freezer):
    freezer.move_to("2026-12-30 08:00:00+00:00")
    plant = Plant(hass, freezer)
    await plant.setup()
    await plant.switch("verdichter", True)
    # Sonst haben der Anfangszustand und der erste Wert denselben Zeitstempel
    freezer.tick(timedelta(seconds=1))
    for tb, ta in ((-8, 1.5), (-11, -3)):
        plant.set(ta=ta, tb=-4, te=tb - 3, waerme=4000 - 100 * tb)
        freezer.tick(timedelta(minutes=30))
        plant.set(tb=tb)
        freezer.tick(timedelta(minutes=1))
        plant.set(tb=6)
        await plant.switch("abtauen", True)
        freezer.tick(timedelta(minutes=4))
        await plant.switch("abtauen", False)
        freezer.tick(timedelta(minutes=20))
        await plant.switch("verdichter", False)
        freezer.tick(timedelta(minutes=40))
        await plant.switch("verdichter", True)
    await async_wait_recording_done(hass)
    await plant.start()
    events = plant.m.defrost.events
    assert [(e["ta"], e["tb"]) for e in events] == [(1.5, -8), (-3, -11)]
    assert [dt_util.parse_datetime(e["end"]) - dt_util.parse_datetime(e["at"]) for e in events] == [timedelta(minutes=4)] * 2
    # Die Laufzeit davor ist erst ab dem zweiten Vorgang bekannt: 20 + 31 Minuten
    assert [(e["run"], e["heat"], e["te"]) for e in events] == [(None, 4.8, -11), (51, 5.1, -14)]
    assert plant.m.defrost.run // 60 == 20
    await plant.switch("abtauen", True)
    await plant.reload()
    assert len(plant.m.defrost.events) == 3


async def test_update_completes_known_events(recorder_mock, hass, freezer):
    """Nach dem Update werden Laufzeit und Wärmeleistung nachgetragen."""
    freezer.move_to("2026-12-30 08:00:00+00:00")
    plant = Plant(hass, freezer)
    await plant.setup()
    await plant.start()
    await plant.switch("verdichter", True)
    plant.set(ta=1, tb=-6, waerme=6000)
    for _ in range(2):
        await plant.wait(minutes=45)
        await plant.switch("abtauen", True)
        await plant.wait(minutes=5)
        await plant.switch("abtauen", False)
    await async_wait_recording_done(hass)
    watch = plant.m.defrost
    old = {"at": "2026-12-20T08:00:00+00:00", "end": None, "ta": 0, "tb": -5, "run": 120}
    watch.events = [old, *({k: v for k, v in e.items() if k != "heat"} | {"run": None} for e in watch.events)]
    watch._source = watch._source[:3]
    await plant.reload()
    events = plant.m.defrost.events
    assert events[0] == old
    assert [(e["run"], e["heat"]) for e in events[1:]] == [(None, 6.0), (45, 6.0)]
