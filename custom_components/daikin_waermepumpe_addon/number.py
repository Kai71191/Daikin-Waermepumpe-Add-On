"""Einstellbare Zahlenwerte."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    COMPRESSOR,
    CONF_DEFROSTING,
    CONF_MODE,
    CONF_OUTDOOR,
    CONF_PV_PEAK,
    CONF_ROOMS,
    CONF_SOC,
    CONF_WATER_TARGET,
    COOLING,
    DEFROST,
    HEATER,
    PICTURE,
    WATER,
)
from .entity import AddonEntity
from .manager import AddonConfigEntry, AddonManager


@dataclass(frozen=True, kw_only=True)
class SettingNumber(NumberEntityDescription):
    """Beschreibung einer Einstellung."""

    area: str
    # Nur anlegen, wenn diese Entität zugeordnet ist
    needs: str | None = None
    whole: bool = True


def _temperature(area: str, key: str, low: float, high: float, needs=None):
    return SettingNumber(
        area=area,
        key=key,
        needs=needs,
        whole=False,
        native_min_value=low,
        native_max_value=high,
        native_step=0.5,
        device_class=NumberDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    )


def _difference(area: str, key: str, low: float, high: float, needs=None):
    # Ein Temperaturunterschied, keine Temperatur: Kelvin, ohne Umrechnung
    return SettingNumber(
        area=area,
        key=key,
        needs=needs,
        whole=False,
        native_min_value=low,
        native_max_value=high,
        native_step=0.5,
        native_unit_of_measurement=UnitOfTemperature.KELVIN,
    )


def _whole(area: str, key: str, low: int, high: int, unit=None, step=1, **kwargs):
    return SettingNumber(
        area=area,
        key=key,
        native_min_value=low,
        native_max_value=high,
        native_step=step,
        native_unit_of_measurement=unit,
        **kwargs,
    )


NUMBERS = (
    _difference(WATER, "diff", 1, 20),
    _difference(WATER, "tolerance", 0.5, 10, needs=CONF_OUTDOOR),
    _difference(WATER, "pv_colder", 0, 10, needs=CONF_PV_PEAK),
    _temperature(HEATER, "on_below", 20, 68),
    _temperature(HEATER, "off_above", 22, 70),
    _temperature(HEATER, "lower_to", 20, 60, needs=CONF_WATER_TARGET),
    _whole(HEATER, "surplus", 0, 20000, UnitOfPower.WATT, 50),
    _whole(HEATER, "draw", 0, 20000, UnitOfPower.WATT, 50),
    _whole(HEATER, "delay", 0, 1800, UnitOfTime.SECONDS, 10),
    _whole(HEATER, "soc_min", 0, 100, PERCENTAGE, needs=CONF_SOC),
    _whole(HEATER, "soc_off", 0, 100, PERCENTAGE, needs=CONF_SOC),
    _temperature(COOLING, "above", 15, 45),
    _difference(COOLING, "reserve_stop", 0, 10, needs=CONF_ROOMS),
    _difference(COOLING, "reserve_start", 0.5, 15, needs=CONF_ROOMS),
    _whole(COMPRESSOR, "starts", 2, 50),
    _whole(COMPRESSOR, "minutes", 15, 1440, UnitOfTime.MINUTES, 5),
    _whole(COMPRESSOR, "pause", 1, 72, UnitOfTime.HOURS),
    _whole(
        COMPRESSOR, "standby_minutes", 5, 720, UnitOfTime.MINUTES, 5, needs=CONF_MODE
    ),
    _whole(DEFROST, "days", 1, 31, UnitOfTime.DAYS, needs=CONF_DEFROSTING),
    _whole(PICTURE, "wait", 0, 60, UnitOfTime.SECONDS),
    _whole(PICTURE, "keep", 1, 100),
)


def _assigned(manager: AddonManager, key: str | None) -> bool:
    if key == CONF_ROOMS:
        return manager.rooms.ready
    return key is None or bool(manager.entities[key])


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AddonConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Entitäten anlegen."""
    manager = entry.runtime_data
    entities: list[NumberEntity] = [
        AddonNumber(manager, description)
        for description in NUMBERS
        if manager.ready(description.area) and _assigned(manager, description.needs)
    ]
    if manager.ready(WATER):
        entities.append(TargetNumber(manager))
    if manager.ready(HEATER):
        entities += [SeasonDay(manager, key) for key in ("start", "end")]
    async_add_entities(entities)


class AddonNumber(AddonEntity, NumberEntity):
    """Eine Einstellung."""

    entity_description: SettingNumber
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, manager: AddonManager, description: SettingNumber) -> None:
        """Initialisieren."""
        super().__init__(manager, description.area, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float:
        """Eingestellter Wert."""
        return self.settings[self.entity_description.key]

    async def async_set_native_value(self, value: float) -> None:
        """Wert ändern."""
        new = int(value) if self.entity_description.whole else value
        await self.async_change({self.entity_description.key: new})


class SeasonDay(AddonEntity, NumberEntity):
    """Tag des Monats, an dem der Zeitraum beginnt oder endet."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 1
    _attr_native_max_value = 31
    _attr_native_step = 1

    def __init__(self, manager: AddonManager, key: str) -> None:
        """Initialisieren."""
        super().__init__(manager, HEATER, f"{key}_day")
        self._key = key

    @property
    def native_value(self) -> int:
        """Eingestellter Tag."""
        return int(self.settings[self._key][3:])

    async def async_set_native_value(self, value: float) -> None:
        """Tag ändern."""
        month = self.settings[self._key][:2]
        await self.async_change({self._key: f"{month}-{int(value):02}"})


class TargetNumber(AddonEntity, NumberEntity):
    """Warmwasser-Soll der Wärmepumpe."""

    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_mode = NumberMode.BOX

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        super().__init__(manager, WATER, "target")

    def _source(self, attribute: str, default: float) -> float:
        eid = self.manager.entities[CONF_WATER_TARGET]
        state = self.hass.states.get(eid) if eid and self.hass else None
        value = state.attributes.get(attribute) if state else None
        return value if isinstance(value, (int, float)) else default

    @property
    def native_min_value(self) -> float:
        """Grenze der Wärmepumpe."""
        return self._source("min", 20)

    @property
    def native_max_value(self) -> float:
        """Grenze der Wärmepumpe."""
        return self._source("max", 70)

    @property
    def native_step(self) -> float:
        """Schrittweite der Wärmepumpe."""
        return self._source("step", 0.5)

    @property
    def available(self) -> bool:
        """Nur mit lesbarem Soll."""
        return self.manager.water.normal_target is not None

    @property
    def native_value(self) -> float | None:
        """Soll der Wärmepumpe."""
        return self.manager.water.normal_target

    async def async_set_native_value(self, value: float) -> None:
        """Soll ändern."""
        await self.manager.water.async_set_normal_target(value)
