"""Zeitraum, in dem der Heizstab laufen darf."""

from __future__ import annotations

from datetime import date

from homeassistant.components.date import DateEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import HEATER
from .entity import AddonEntity
from .manager import AddonConfigEntry, AddonManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AddonConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Entitäten anlegen."""
    manager = entry.runtime_data
    if manager.ready(HEATER):
        async_add_entities(SeasonDate(manager, key) for key in ("start", "end"))


class SeasonDate(AddonEntity, DateEntity):
    """Erster oder letzter Tag.

    Gespeichert werden nur Tag und Monat. Angezeigt wird das Jahr des laufenden
    oder nächsten Zeitraums.
    """

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager: AddonManager, key: str) -> None:
        """Initialisieren."""
        super().__init__(manager, HEATER, key)
        self._key = key

    @property
    def native_value(self) -> date:
        """Tag im laufenden oder nächsten Zeitraum."""
        start, end = self.manager.heater.season_dates(dt_util.utcnow())
        return start if self._key == "start" else end

    async def async_set_value(self, value: date) -> None:
        """Tag und Monat übernehmen."""
        await self.async_change({self._key: value.strftime("%m-%d")})
