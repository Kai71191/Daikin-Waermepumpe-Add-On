"""Monate des Heizstabs, Modus nach dem Kühlen und Kamerapositionen."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_CAMERA_PRESET, COOLING, HEATER, MONTH_DAYS, MONTHS, PICTURE
from .entity import AddonEntity
from .manager import AddonConfigEntry, AddonManager

# Steht für: Kamera nicht bewegen
STAY = "stay"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AddonConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Entitäten anlegen."""
    manager = entry.runtime_data
    if manager.ready(HEATER):
        async_add_entities(SeasonMonth(manager, key) for key in ("start", "end"))
    if manager.ready(COOLING):
        async_add_entities([ModeAfter(manager)])
    if manager.ready(PICTURE) and manager.entities[CONF_CAMERA_PRESET]:
        async_add_entities(
            CameraPreset(manager, key) for key in ("preset_at", "preset_after")
        )


class SeasonMonth(AddonEntity, SelectEntity):
    """Monat, in dem der Zeitraum beginnt oder endet."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = list(MONTHS)

    def __init__(self, manager: AddonManager, key: str) -> None:
        """Initialisieren."""
        super().__init__(manager, HEATER, f"{key}_month")
        self._key = key

    @property
    def current_option(self) -> str:
        """Eingestellter Monat."""
        return MONTHS[int(self.settings[self._key][:2]) - 1]

    async def async_select_option(self, option: str) -> None:
        """Monat ändern; ein zu später Tag wird zum letzten des Monats."""
        index = MONTHS.index(option)
        day = min(int(self.settings[self._key][3:]), MONTH_DAYS[index])
        await self.async_change({self._key: f"{index + 1:02}-{day:02}"})


class ModeAfter(AddonEntity, SelectEntity):
    """Modus, den die Wärmepumpe nach dem Kühlen bekommt."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        super().__init__(manager, COOLING, "after")

    @property
    def options(self) -> list[str]:
        """Modi der Wärmepumpe."""
        return self.manager.cooling.options or [self.current_option]

    @property
    def current_option(self) -> str:
        """Gewählter Modus."""
        return self.manager.cooling.after

    async def async_select_option(self, option: str) -> None:
        """Modus ändern."""
        await self.async_change({"after": option})


class CameraPreset(AddonEntity, SelectEntity):
    """Position der Kamera für das Abtaubild oder danach."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager: AddonManager, key: str) -> None:
        """Initialisieren."""
        super().__init__(manager, PICTURE, key)
        self._key = key

    @property
    def options(self) -> list[str]:
        """Positionen der Kamera; die gewählte bleibt auch ohne Kamera stehen."""
        return list(
            dict.fromkeys((STAY, *self.manager.picture.presets, self.current_option))
        )

    @property
    def current_option(self) -> str:
        """Gewählte Position."""
        return self.settings[self._key] or STAY

    async def async_select_option(self, option: str) -> None:
        """Position ändern."""
        await self.async_change({self._key: None if option == STAY else option})
