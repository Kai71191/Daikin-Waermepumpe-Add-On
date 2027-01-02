"""Schalter für die einzelnen Funktionen."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    COMPRESSOR,
    CONF_MODE,
    CONF_OUTDOOR,
    CONF_PV_PEAK,
    CONF_SOC,
    CONF_WATER_TARGET,
    COOLING,
    HEATER,
    PICTURE,
    REQUIRED,
    WATER,
)
from .entity import AddonEntity
from .manager import AddonConfigEntry, AddonManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AddonConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Entitäten anlegen."""
    manager = entry.runtime_data
    entities = [
        AddonSwitch(manager, area, "enabled")
        for area in REQUIRED
        if manager.ready(area)
    ]
    if manager.ready(WATER) and manager.entities[CONF_OUTDOOR]:
        entities += [
            AddonSwitch(manager, WATER, key, True)
            for key in ("compare", "early", "fallback")
        ]
    if manager.ready(WATER) and manager.entities[CONF_PV_PEAK]:
        entities.append(AddonSwitch(manager, WATER, "pv", True))
    if manager.ready(COOLING) and manager.rooms.ready:
        entities += [
            AddonSwitch(manager, COOLING, key, True) for key in ("guard", "notify")
        ]
    if manager.ready(COMPRESSOR):
        entities.append(AddonSwitch(manager, COMPRESSOR, "notify", True))
        if manager.entities[CONF_MODE]:
            entities.append(AddonSwitch(manager, COMPRESSOR, "standby", True))
    if manager.ready(PICTURE):
        entities.append(AddonSwitch(manager, PICTURE, "notify", True))
    if manager.ready(HEATER):
        entities.append(AddonSwitch(manager, HEATER, "limit_season", True))
        if manager.entities[CONF_SOC]:
            entities.append(AddonSwitch(manager, HEATER, "use_soc", True))
        if manager.ready(WATER):
            entities.append(AddonSwitch(manager, WATER, "in_season", True))
        if manager.entities[CONF_WATER_TARGET]:
            entities.append(AddonSwitch(manager, HEATER, "lower", True))
    async_add_entities(entities)


class AddonSwitch(AddonEntity, SwitchEntity):
    """Funktion ein- oder ausschalten."""

    def __init__(
        self, manager: AddonManager, area: str, key: str, config: bool = False
    ) -> None:
        """Initialisieren."""
        super().__init__(manager, area, key)
        self._key = key
        if config:
            self._attr_entity_category = EntityCategory.CONFIG

    @property
    def is_on(self) -> bool:
        """Ob die Funktion eingeschaltet ist."""
        return self.settings[self._key]

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Einschalten."""
        await self.async_change({self._key: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Ausschalten."""
        await self.async_change({self._key: False})
