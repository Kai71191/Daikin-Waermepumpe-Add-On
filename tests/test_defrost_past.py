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
    for tb, ta in ((-8, 1.5), (-11, -3)):
        plant.set(ta=ta, tb=-4)
        freezer.tick(timedelta(minutes=30))
        plant.set(tb=tb)
        freezer.tick(timedelta(minutes=1))
        plant.set(tb=6)
        await plant.switch("abtauen", True)
        freezer.tick(timedelta(minutes=4))
        await plant.switch("abtauen", False)
        freezer.tick(timedelta(hours=1))
    await async_wait_recording_done(hass)
    await plant.start()
    events = plant.m.defrost.events
    assert [(e["ta"], e["tb"]) for e in events] == [(1.5, -8), (-3, -11)]
    assert [dt_util.parse_datetime(e["end"]) - dt_util.parse_datetime(e["at"]) for e in events] == [timedelta(minutes=4)] * 2
    await plant.switch("abtauen", True)
    await plant.reload()
    assert len(plant.m.defrost.events) == 3
