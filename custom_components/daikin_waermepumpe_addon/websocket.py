"""Liefert der Raumkarte ihre Daten."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, SIGNAL_UPDATE
from .manager import AddonManager


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/rooms"})
@callback
def ws_rooms(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Räume liefern und bei jeder Änderung erneut senden."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_FOUND, "Integration ist nicht geladen"
        )
        return
    last: dict[str, Any] | None = None

    @callback
    def push(manager: AddonManager) -> None:
        nonlocal last
        if (data := manager.room_data()) != last:
            last = data
            connection.send_message(websocket_api.event_message(msg["id"], data))

    # Über den Dispatcher, damit die Anzeige auch ein Neuladen übersteht
    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, SIGNAL_UPDATE, push
    )
    connection.send_result(msg["id"])
    push(entries[0].runtime_data)
