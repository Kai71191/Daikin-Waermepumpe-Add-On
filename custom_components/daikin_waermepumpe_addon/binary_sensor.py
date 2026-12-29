"""Takten und Sperre als Zustand."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import COMPRESSOR, CONF_CONTACT, LOCK
from .entity import AddonEntity
from .manager import AddonConfigEntry, AddonManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AddonConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Entitäten anlegen."""
    manager = entry.runtime_data
    entities: list[BinarySensorEntity] = []
    if manager.ready(COMPRESSOR):
        entities.append(Cycling(manager))
    if manager.ready(LOCK):
        entities.append(Locked(manager))
    async_add_entities(entities)


class Cycling(AddonEntity, BinarySensorEntity):
    """Ein, solange zu viele Starts im Zeitraum liegen."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        super().__init__(manager, COMPRESSOR, "cycling")

    @property
    def is_on(self) -> bool:
        """Ob die Wärmepumpe taktet."""
        return self.manager.compressor.cycling(dt_util.utcnow())


class Locked(AddonEntity, BinarySensorEntity):
    """Tatsächlicher Zustand des Kontakts."""

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        super().__init__(manager, LOCK, "locked")

    @property
    def available(self) -> bool:
        """Nur wenn der Kontakt erreichbar ist."""
        return self.is_on is not None

    @property
    def is_on(self) -> bool | None:
        """Ob die Wärmepumpe gesperrt ist."""
        return self.manager.switch_state(CONF_CONTACT)
