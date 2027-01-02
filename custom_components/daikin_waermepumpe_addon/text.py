"""Titel und Text der Meldung beim Abtauen."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import PICTURE
from .entity import AddonEntity
from .manager import AddonConfigEntry, AddonManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AddonConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Entitäten anlegen."""
    manager = entry.runtime_data
    if manager.ready(PICTURE):
        async_add_entities(AddonText(manager, key) for key in ("title", "message"))


class AddonText(AddonEntity, TextEntity):
    """Ein Text mit Platzhaltern."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min = 1

    def __init__(self, manager: AddonManager, key: str) -> None:
        """Initialisieren."""
        super().__init__(manager, PICTURE, key)
        self._key = key
        self._attr_native_max = 100 if key == "title" else 255

    @property
    def native_value(self) -> str:
        """Eingestellter Text."""
        return self.settings[self._key]

    async def async_set_value(self, value: str) -> None:
        """Text ändern."""
        await self.async_change({self._key: value})
