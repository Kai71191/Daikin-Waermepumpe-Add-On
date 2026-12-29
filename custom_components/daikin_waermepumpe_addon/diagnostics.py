"""Diagnosedaten zum Herunterladen."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .manager import AddonConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: AddonConfigEntry
) -> dict[str, Any]:
    """Zuordnung, Einstellungen und Stand."""
    manager = entry.runtime_data
    return {
        "zuordnung": dict(entry.options),
        "zustaende": {key: manager.state(key) for key in manager.entities},
        "stand": manager.snapshot(),
        "gespeichert": manager._data(),  # noqa: SLF001
    }
