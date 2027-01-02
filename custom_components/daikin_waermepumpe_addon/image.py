"""Das jüngste Abtaubild."""

from __future__ import annotations

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import PICTURE
from .entity import AddonEntity
from .manager import AddonConfigEntry, AddonManager
from .picture import TYPES, taken_at


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AddonConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Entitäten anlegen."""
    manager = entry.runtime_data
    if manager.ready(PICTURE):
        async_add_entities([LastPicture(hass, manager)])


class LastPicture(AddonEntity, ImageEntity):
    """Zeigt das zuletzt aufgenommene Bild."""

    def __init__(self, hass: HomeAssistant, manager: AddonManager) -> None:
        """Initialisieren."""
        AddonEntity.__init__(self, manager, PICTURE, "last")
        ImageEntity.__init__(self, hass)
        self._name: str | None = None
        self._read()

    @callback
    def _read(self) -> None:
        files = self.manager.picture.files
        self._name = files[-1] if files else None
        if self._name:
            ending = self._name.rsplit(".", 1)[-1]
            self._attr_content_type = next(k for k, v in TYPES.items() if v == ending)
        self._attr_image_last_updated = taken_at(self._name) if self._name else None

    @callback
    def async_write_ha_state(self) -> None:
        """Vorher das jüngste Bild übernehmen."""
        self._read()
        super().async_write_ha_state()

    async def async_image(self) -> bytes | None:
        """Inhalt des Bildes."""
        if not self._name:
            return None
        path = self.manager.picture.folder / self._name
        try:
            return await self.hass.async_add_executor_job(path.read_bytes)
        except OSError:
            return None
