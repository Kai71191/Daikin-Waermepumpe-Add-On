"""Konstanten, Vorgaben und Prüfregeln."""

from __future__ import annotations

from copy import deepcopy
from datetime import date, time
import logging
from typing import Any

import voluptuous as vol

DOMAIN = "daikin_waermepumpe_addon"
NAME = "Daikin Wärmepumpe Add-On"
LOGGER = logging.getLogger(__package__)

# Zugeordnete Entitäten
CONF_WATER_TEMP = "water_temp"
CONF_WATER_TARGET = "water_target"
CONF_WATER_BUTTON = "water_button"
CONF_WEATHER = "weather"
CONF_OUTDOOR = "outdoor"
CONF_HEATER = "heater"
CONF_GRID = "grid"
CONF_SOC = "soc"
CONF_COMPRESSOR = "compressor"
CONF_CONTACT = "contact"
CONF_NOTIFY = "notify"
ENTITY_KEYS = (
    CONF_WATER_TEMP,
    CONF_WATER_TARGET,
    CONF_WATER_BUTTON,
    CONF_WEATHER,
    CONF_OUTDOOR,
    CONF_HEATER,
    CONF_GRID,
    CONF_SOC,
    CONF_COMPRESSOR,
    CONF_CONTACT,
)

# Bereiche (je ein Gerät) und was sie mindestens brauchen
WATER = "water"
HEATER = "heater"
COMPRESSOR = "compressor"
LOCK = "lock"
REQUIRED = {
    WATER: (CONF_WATER_TEMP, CONF_WATER_TARGET, CONF_WATER_BUTTON),
    HEATER: (CONF_HEATER, CONF_WATER_TEMP, CONF_GRID),
    COMPRESSOR: (CONF_COMPRESSOR,),
    LOCK: (CONF_CONTACT,),
}
DEVICE_NAMES = {
    WATER: "WP Warmwasser",
    HEATER: "WP Heizstab",
    COMPRESSOR: "WP Verdichter",
    LOCK: "WP Sperre",
}

DEFAULTS: dict[str, dict[str, Any]] = {
    WATER: {
        "enabled": True,
        # Grad unter Soll, ab denen nachgeladen wird
        "diff": 3.0,
        "from": "11:00",
        "to": "17:00",
        # Im Heizstab-Zeitraum einspringen, wenn der Heizstab nicht läuft
        "in_season": True,
        # Erst prüfen, wenn es draußen annähernd so warm ist wie vorhergesagt
        "compare": True,
        "tolerance": 2.0,
    },
    HEATER: {
        "enabled": True,
        # Aus: Der Heizstab darf das ganze Jahr laufen
        "limit_season": True,
        "start": "05-01",
        "end": "09-30",
        "on_below": 47.0,
        "off_above": 55.0,
        "surplus": 2500,
        # Aus: Der Akkustand spielt keine Rolle
        "use_soc": True,
        "soc_min": 50,
        "draw": 100,
        "soc_off": 30,
        "delay": 30,
        # Soll der Wärmepumpe im Zeitraum absenken
        "lower": False,
        "lower_to": 40.0,
    },
    COMPRESSOR: {
        "enabled": True,
        # Aus: nur anzeigen, keine Meldung
        "notify": True,
        "starts": 4,
        "minutes": 120,
        # Stunden bis zur nächsten Meldung
        "pause": 6,
    },
    LOCK: {
        "enabled": True,
        "lock": "20:00",
        "release": "07:00",
    },
}


def _clock(value: Any) -> str:
    return time.fromisoformat(str(value)).strftime("%H:%M")


def _month_day(value: Any) -> str:
    # 2024 ist ein Schaltjahr, der 29. Februar ist also erlaubt.
    return date.fromisoformat(f"2024-{value}").strftime("%m-%d")


def _whole(low: int, high: int) -> vol.All:
    return vol.All(vol.Coerce(int), vol.Range(min=low, max=high))


def _decimal(low: float, high: float) -> vol.All:
    return vol.All(vol.Coerce(float), vol.Range(min=low, max=high))


SCHEMAS: dict[str, vol.Schema] = {
    WATER: vol.Schema(
        {
            "enabled": bool,
            "diff": _decimal(1, 20),
            "from": _clock,
            "to": _clock,
            "in_season": bool,
            "compare": bool,
            "tolerance": _decimal(0.5, 10),
        }
    ),
    HEATER: vol.Schema(
        {
            "enabled": bool,
            "limit_season": bool,
            "start": _month_day,
            "end": _month_day,
            "on_below": _decimal(20, 68),
            "off_above": _decimal(22, 70),
            "surplus": _whole(0, 20000),
            "use_soc": bool,
            "soc_min": _whole(0, 100),
            "draw": _whole(0, 20000),
            "soc_off": _whole(0, 100),
            "delay": _whole(0, 1800),
            "lower": bool,
            "lower_to": _decimal(20, 60),
        }
    ),
    COMPRESSOR: vol.Schema(
        {
            "enabled": bool,
            "notify": bool,
            "starts": _whole(2, 50),
            "minutes": _whole(15, 1440),
            "pause": _whole(1, 72),
        }
    ),
    LOCK: vol.Schema({"enabled": bool, "lock": _clock, "release": _clock}),
}


def merged(stored: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Vorgaben, überschrieben mit den gespeicherten Einstellungen."""
    result = deepcopy(DEFAULTS)
    for area, values in (stored or {}).items():
        if area in result:
            result[area].update({k: v for k, v in values.items() if k in result[area]})
    for key in ("lock", "release"):
        # Bis 1.0.0 gab es hier auch Sonnenstand und Versatz
        if isinstance(point := result[LOCK][key], dict):
            result[LOCK][key] = point["time"]
    return result


def validate(area: str, values: dict[str, Any]) -> None:
    """Regeln prüfen, die mehrere Werte betreffen."""
    if area == WATER and values["to"] <= values["from"]:
        raise vol.Invalid("„Bis“ muss nach „Von“ liegen.")
    if area == HEATER:
        if values["off_above"] < values["on_below"] + 2:
            raise vol.Invalid(
                "„Ausschalten ab“ muss mindestens 2 °C über „Einschalten unter“ liegen."
            )
        if values["soc_off"] > values["soc_min"]:
            raise vol.Invalid(
                "Der Akku-Wert zum Ausschalten darf nicht über dem zum Einschalten liegen."
            )
