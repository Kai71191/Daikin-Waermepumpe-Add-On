"""Einstellbare Uhrzeiten."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import COOLING, LOCK, WATER
from .entity import AddonEntity
from .manager import AddonConfigEntry, AddonManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AddonConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Entitäten anlegen."""
    manager = entry.runtime_data
    entities: list[TimeEntity] = []
    if manager.ready(WATER):
        entities += [SettingTime(manager, WATER, key, key) for key in ("from", "to")]
    if manager.ready(COOLING):
        entities += [SettingTime(manager, COOLING, key, key) for key in ("from", "to")]
    if manager.ready(LOCK):
        entities += [
            SettingTime(manager, LOCK, key, f"{key}_time")
            for key in ("lock", "release")
        ]
    async_add_entities(entities)


class SettingTime(AddonEntity, TimeEntity):
    """Eine eingestellte Uhrzeit."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self, manager: AddonManager, area: str, setting: str, key: str
    ) -> None:
        """Initialisieren."""
        super().__init__(manager, area, key)
        self._setting = setting

    @property
    def native_value(self) -> time:
        """Eingestellte Uhrzeit."""
        return time.fromisoformat(self.settings[self._setting])

    async def async_set_value(self, value: time) -> None:
        """Uhrzeit ändern."""
        await self.async_change({self._setting: value.isoformat()})
