"""Gemeinsame Basis der Entitäten."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import voluptuous as vol

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DEVICE_NAMES, DOMAIN
from .manager import AddonManager


class AddonEntity(Entity):
    """Entität eines Bereichs."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    # Fester Takt für schwankende Werte, sonst bei jeder Änderung
    pace: timedelta | None = None

    def __init__(self, manager: AddonManager, area: str, key: str) -> None:
        """Initialisieren."""
        self.manager = manager
        self.area = area
        self._attr_translation_key = f"{area}_{key}"
        self._attr_unique_id = f"{area}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, area)},
            name=DEVICE_NAMES[area],
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def settings(self) -> dict[str, Any]:
        """Einstellungen des Bereichs."""
        return self.manager.settings[self.area]

    async def async_change(self, changes: dict[str, Any]) -> None:
        """Einstellung ändern; unpassende Werte mit Begründung ablehnen."""
        try:
            await self.manager.async_update_settings(self.area, changes)
        except vol.Invalid as err:
            raise ServiceValidationError(str(err)) from err

    async def async_added_to_hass(self) -> None:
        """Bei Änderungen aktualisieren."""
        self.async_on_remove(
            self.manager.async_add_listener(self.async_write_ha_state, self.pace)
        )
