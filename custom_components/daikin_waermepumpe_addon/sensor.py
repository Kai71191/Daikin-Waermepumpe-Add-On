"""Zustände und geplante Zeiten."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import COMPRESSOR, CONF_DAY_TEMP, COOLING, HEATER, LOCK, WATER
from .entity import AddonEntity
from .manager import AddonConfigEntry, AddonManager

WATER_RESULTS = [
    "started",
    "warm",
    "outdoor",
    "heater",
    "season",
    "sensor",
    "failed",
    "missed",
]
HEATER_STATES = [
    "heating",
    "warm",
    "surplus",
    "soc",
    "waiting",
    "draw",
    "season",
    "paused",
    "disabled",
    "sensor",
    "unavailable",
]

COOLING_STATES = [
    "cooling",
    "cool",
    "outside",
    "manual",
    "disabled",
    "sensor",
    "failed",
    "unavailable",
]


@dataclass(frozen=True, kw_only=True)
class AddonSensorDescription(SensorEntityDescription):
    """Beschreibung eines Sensors."""

    area: str
    value: Callable[[AddonManager, datetime], Any]
    extra: Callable[[AddonManager], dict[str, Any] | None] = lambda _: None


def _parsed(text: str | None) -> datetime | None:
    return dt_util.parse_datetime(text) if text else None


def _water_extra(manager: AddonManager) -> dict[str, Any] | None:
    if not (result := manager.water.result):
        return None
    return {"geprueft": result["at"], "ist": result["is"], "soll": result["target"]}


def _heater_extra(manager: AddonManager) -> dict[str, Any] | None:
    if not manager.heater.paused_until:
        return None
    return {"pause_bis": manager.heater.paused_until.isoformat()}


SENSORS = (
    AddonSensorDescription(
        area=WATER,
        key="warmest",
        value=lambda m, now: m.water.warmest_text(now),
    ),
    AddonSensorDescription(
        area=WATER,
        key="expected",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        value=lambda m, now: (m.water.today(now) or {}).get("temp"),
    ),
    AddonSensorDescription(
        area=WATER,
        key="result",
        device_class=SensorDeviceClass.ENUM,
        options=WATER_RESULTS,
        value=lambda m, _: m.water.result and m.water.result["code"],
        extra=_water_extra,
    ),
    AddonSensorDescription(
        area=WATER,
        key="last_start",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda m, _: _parsed(m.water.last_start),
    ),
    AddonSensorDescription(
        area=HEATER,
        key="status",
        device_class=SensorDeviceClass.ENUM,
        options=HEATER_STATES,
        value=lambda m, _: m.heater.code,
        extra=_heater_extra,
    ),
    AddonSensorDescription(
        area=COMPRESSOR,
        key="count",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda m, now: m.compressor.count(now),
    ),
    AddonSensorDescription(
        area=COMPRESSOR,
        key="today",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda m, now: m.compressor.today(now),
    ),
    AddonSensorDescription(
        area=COMPRESSOR,
        key="last_alert",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda m, _: m.compressor.last_alert,
    ),
    AddonSensorDescription(
        area=COOLING,
        key="status",
        device_class=SensorDeviceClass.ENUM,
        options=COOLING_STATES,
        value=lambda m, _: m.cooling.code,
    ),
    AddonSensorDescription(
        area=COOLING,
        key="day_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        value=lambda m, _: m.number(CONF_DAY_TEMP),
    ),
    AddonSensorDescription(
        area=LOCK,
        key="next_lock",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda m, now: m.lock.next_times(now)[0],
    ),
    AddonSensorDescription(
        area=LOCK,
        key="next_release",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda m, now: m.lock.next_times(now)[1],
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AddonConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Entitäten anlegen."""
    manager = entry.runtime_data
    async_add_entities(
        AddonSensor(manager, description)
        for description in SENSORS
        if manager.ready(description.area)
    )


class AddonSensor(AddonEntity, SensorEntity):
    """Ein Zustand der Integration."""

    entity_description: AddonSensorDescription

    def __init__(
        self, manager: AddonManager, description: AddonSensorDescription
    ) -> None:
        """Initialisieren."""
        super().__init__(manager, description.area, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Aktueller Wert."""
        return self.entity_description.value(self.manager, dt_util.utcnow())

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Zusätzliche Angaben."""
        return self.entity_description.extra(self.manager)
