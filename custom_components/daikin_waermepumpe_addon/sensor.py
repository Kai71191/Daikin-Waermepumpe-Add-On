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
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import (
    COMPRESSOR,
    CONF_DAY_TEMP,
    CONF_WATER_TEMP,
    COOLING,
    EFFICIENCY,
    HEATER,
    LOCK,
    ROOMS,
    WATER,
)
from .efficiency import KINDS, PERIODS, EfficiencyMeter
from .entity import AddonEntity
from .manager import AddonConfigEntry, AddonManager
from .rooms import DEW_POINT, NAME, unique_id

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

EFFICIENCY_KINDS = ["heat", "water", "cool", "other", "idle"]
COOLING_STATES = [
    "cooling",
    "cool",
    "dew",
    "unknown",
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
    # Nur mit zugeordneten Räumen
    rooms: bool = False
    reset: Callable[[], datetime] | None = None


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


def _dew_extra(manager: AddonManager) -> dict[str, Any] | None:
    state = manager.rooms.state()
    return {
        "vorlauf": state.flow,
        "taupunkt": state.highest,
        "ohne_daten": list(state.missing),
    }


def _factor(kind: str, period: str) -> AddonSensorDescription:
    """Arbeitszahl mit den Mengen, aus denen sie entsteht."""

    def extra(manager: AddonManager) -> dict[str, Any]:
        thermal, electric = manager.efficiency.sums(kind, period)
        return {
            "waerme_kwh": round(thermal, 1),
            "strom_kwh": round(electric, 1),
            "vorheriger_zeitraum": manager.efficiency.factor(kind, period, True),
        }

    return AddonSensorDescription(
        area=EFFICIENCY,
        key=f"{kind}_{period}",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value=lambda m, _: m.efficiency.factor(kind, period),
        extra=extra,
    )


def _energy(key: str, period: str) -> AddonSensorDescription:
    index = 0 if key == "thermal" else 1
    return AddonSensorDescription(
        area=EFFICIENCY,
        key=f"{key}_{period}",
        device_class=SensorDeviceClass.ENERGY,
        # Abtauen zieht Wärme ab, die Summe kann also kurz sinken
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=1,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda m, _: round(m.efficiency.energy(index, period), 2),
        reset=lambda: EfficiencyMeter.start_of(period),
    )


SENSORS = (
    AddonSensorDescription(
        area=WATER,
        key="current",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        value=lambda m, _: m.number(CONF_WATER_TEMP),
    ),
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
        area=COOLING,
        key="reserve",
        rooms=True,
        native_unit_of_measurement=UnitOfTemperature.KELVIN,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda m, _: m.rooms.state().reserve,
        extra=_dew_extra,
    ),
    AddonSensorDescription(
        area=COOLING,
        key="room",
        rooms=True,
        value=lambda m, _: m.rooms.state().room,
    ),
    AddonSensorDescription(
        area=EFFICIENCY,
        key="now",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda m, _: m.efficiency.current,
    ),
    AddonSensorDescription(
        area=EFFICIENCY,
        key="kind",
        device_class=SensorDeviceClass.ENUM,
        options=EFFICIENCY_KINDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda m, _: m.efficiency.kind,
    ),
    *(_factor(kind, period) for kind in KINDS for period in PERIODS),
    *(_energy(key, period) for key in ("thermal", "electric") for period in PERIODS),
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
    async_add_entities(RoomDewPoint(manager, room) for room in manager.rooms.rooms)
    async_add_entities(
        AddonSensor(manager, description)
        for description in SENSORS
        if manager.ready(description.area)
        and (manager.rooms.ready or not description.rooms)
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

    @property
    def last_reset(self) -> datetime | None:
        """Beginn des Zählzeitraums."""
        reset = self.entity_description.reset
        return reset() if reset else None


class RoomDewPoint(AddonEntity, SensorEntity):
    """Taupunkt eines Raums, berechnet aus Temperatur und Feuchte."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1

    def __init__(self, manager: AddonManager, room: dict[str, Any]) -> None:
        """Initialisieren."""
        super().__init__(manager, ROOMS, "dew_point")
        self._attr_unique_id = unique_id(room)
        self._attr_translation_placeholders = {"room": room[NAME]}
        self._room = room

    @property
    def native_value(self) -> float | None:
        """Taupunkt."""
        return self.manager.rooms.values(self._room)[DEW_POINT]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Abstand zum Vorlauf."""
        return {"reserve": self.manager.rooms.reserve(self._room)}
