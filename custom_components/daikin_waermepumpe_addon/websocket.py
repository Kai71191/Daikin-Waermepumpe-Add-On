"""Liefert den Karten ihre Daten."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .const import DEFROST, DOMAIN, SIGNAL_UPDATE, WATER
from .manager import AddonManager


@callback
def _feed(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    read: Callable[[AddonManager], dict[str, Any]],
) -> None:
    """Stand liefern und bei jeder Änderung erneut senden."""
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
        if (data := read(manager)) != last:
            last = data
            connection.send_message(websocket_api.event_message(msg["id"], data))

    # Über den Dispatcher, damit die Anzeige auch ein Neuladen übersteht
    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, SIGNAL_UPDATE, push
    )
    connection.send_result(msg["id"])
    push(entries[0].runtime_data)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/rooms"})
@callback
def ws_rooms(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Räume und Taupunkt."""
    _feed(hass, connection, msg, lambda manager: manager.room_data())


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/water"})
@callback
def ws_water(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Warmwasser und Tagesverlauf."""
    _feed(
        hass,
        connection,
        msg,
        lambda manager: {
            "ready": manager.ready(WATER),
            **(
                manager.water.card_data(dt_util.utcnow())
                if manager.ready(WATER)
                else {}
            ),
        },
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/defrost"})
@callback
def ws_defrost(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Abtaudiagramm mit aktueller Lage und Vorgängen."""
    _feed(
        hass,
        connection,
        msg,
        lambda manager: {
            "ready": manager.ready(DEFROST),
            **(
                manager.defrost.card_data(dt_util.utcnow())
                if manager.ready(DEFROST)
                else {}
            ),
        },
    )
