"""Testmeldung."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import COMPRESSOR
from .entity import AddonEntity
from .manager import AddonConfigEntry, AddonManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AddonConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Entitäten anlegen."""
    manager = entry.runtime_data
    if manager.ready(COMPRESSOR):
        async_add_entities([TestMessage(manager)])


class TestMessage(AddonEntity, ButtonEntity):
    """Verschickt eine Meldung an die gewählten Ziele."""

    __test__ = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        super().__init__(manager, COMPRESSOR, "test")

    async def async_press(self) -> None:
        """Testmeldung senden."""
        await self.manager.async_notify(
            "Testmeldung", "So kommt die Meldung an, wenn die Wärmepumpe taktet."
        )
