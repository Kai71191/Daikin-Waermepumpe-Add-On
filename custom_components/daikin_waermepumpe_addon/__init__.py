"""Zusatzfunktionen für die Daikin-Wärmepumpe."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMAIN, REQUIRED, ROOMS
from .manager import AddonConfigEntry, AddonManager
from .picture import PictureView, folder_of, remove_all
from .rooms import unique_id
from .websocket import ws_defrost, ws_rooms, ws_water

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
SCRIPT_URL = f"/{DOMAIN}_static/karten.js"

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.IMAGE,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TEXT,
    Platform.TIME,
]
OLD_ENTITIES = {
    "efficiency_electric_day",
    "efficiency_electric_month",
    "efficiency_electric_year",
    "efficiency_thermal_day",
    "efficiency_thermal_month",
    "efficiency_thermal_year",
    "heater_start",
    "heater_end",
    "lock_lock_type",
    "lock_lock_offset",
    "lock_release_type",
    "lock_release_offset",
    "water_next_check",
}


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Karten bereitstellen."""
    script = Path(__file__).parent / "frontend" / "karten.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(SCRIPT_URL, str(script), False)]
    )
    version = (await async_get_integration(hass, DOMAIN)).version
    add_extra_js_url(hass, f"{SCRIPT_URL}?v={version}")
    websocket_api.async_register_command(hass, ws_rooms)
    websocket_api.async_register_command(hass, ws_water)
    websocket_api.async_register_command(hass, ws_defrost)
    hass.http.register_view(PictureView())
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AddonConfigEntry) -> bool:
    """Integration starten."""
    manager = AddonManager(hass, entry)
    await manager.async_setup()
    entry.runtime_data = manager
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    _remove_unused_devices(hass, entry, manager)
    _remove_old_entities(hass, entry, manager)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _remove_unused_devices(
    hass: HomeAssistant, entry: AddonConfigEntry, manager: AddonManager
) -> None:
    """Geräte von Bereichen entfernen, die nicht mehr eingerichtet sind."""
    registry = dr.async_get(hass)
    for area in (*REQUIRED, ROOMS):
        used = bool(manager.rooms.rooms) if area == ROOMS else manager.ready(area)
        device = registry.async_get_device_by_identifier((DOMAIN, area), entry.entry_id)
        if device and not used:
            registry.async_update_device(
                device.id, remove_config_entry_id=entry.entry_id
            )


def _remove_old_entities(
    hass: HomeAssistant, entry: AddonConfigEntry, manager: AddonManager
) -> None:
    """Entitäten früherer Versionen und gelöschter Räume entfernen."""
    registry = er.async_get(hass)
    rooms = {unique_id(room) for room in manager.rooms.rooms}
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        gone = item.unique_id.startswith("room_") and item.unique_id not in rooms
        if gone or item.unique_id in OLD_ENTITIES:
            registry.async_remove(item.entity_id)


async def _async_reload(hass: HomeAssistant, entry: AddonConfigEntry) -> None:
    """Nach geänderter Zuordnung neu laden."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: AddonConfigEntry) -> bool:
    """Integration beenden."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.async_unload()
    return True


async def async_remove_entry(hass: HomeAssistant, entry: AddonConfigEntry) -> None:
    """Beim Löschen nichts gesperrt oder abgesenkt zurücklassen."""
    manager = AddonManager(hass, entry)
    await manager.async_restore_stored()
    await Store(hass, 1, DOMAIN).async_remove()
    await hass.async_add_executor_job(remove_all, folder_of(hass))
