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
SIGNAL_UPDATE = f"{DOMAIN}_update"

# Zugeordnete Entitäten
CONF_WATER_TEMP = "water_temp"
CONF_WATER_TARGET = "water_target"
CONF_WATER_BUTTON = "water_button"
CONF_WEATHER = "weather"
CONF_OUTDOOR = "outdoor"
CONF_PV_PEAK = "pv_peak"
CONF_HEATER = "heater"
CONF_GRID = "grid"
CONF_SOC = "soc"
CONF_COMPRESSOR = "compressor"
CONF_CONTACT = "contact"
CONF_MODE = "mode"
CONF_DAY_TEMP = "day_temp"
CONF_FLOW = "flow"
CONF_THERMAL = "thermal"
CONF_ELECTRIC = "electric"
CONF_OPERATION = "operation"
CONF_DEFROST_TA = "defrost_ta"
CONF_DEFROST_TB = "defrost_tb"
CONF_DEFROST_TE = "defrost_te"
CONF_DEFROSTING = "defrosting"
CONF_CAMERA = "camera"
CONF_CAMERA_PRESET = "camera_preset"
CONF_NOTIFY = "notify"
# Eigene Ziele für das Abtaubild, leer: dieselben wie sonst
CONF_PICTURE_NOTIFY = "picture_notify"
CONF_ROOMS = "rooms"
ENTITY_KEYS = (
    CONF_WATER_TEMP,
    CONF_WATER_TARGET,
    CONF_WATER_BUTTON,
    CONF_WEATHER,
    CONF_OUTDOOR,
    CONF_PV_PEAK,
    CONF_HEATER,
    CONF_GRID,
    CONF_SOC,
    CONF_COMPRESSOR,
    CONF_CONTACT,
    CONF_MODE,
    CONF_DAY_TEMP,
    CONF_FLOW,
    CONF_THERMAL,
    CONF_ELECTRIC,
    CONF_OPERATION,
    CONF_DEFROST_TA,
    CONF_DEFROST_TB,
    CONF_DEFROST_TE,
    CONF_DEFROSTING,
    CONF_CAMERA,
    CONF_CAMERA_PRESET,
)

# Bereiche (je ein Gerät) und was sie mindestens brauchen
WATER = "water"
HEATER = "heater"
COMPRESSOR = "compressor"
LOCK = "lock"
COOLING = "cooling"
EFFICIENCY = "efficiency"
DEFROST = "defrost"
PICTURE = "picture"
# Gerät ohne Einstellungen, je Raum ein Taupunkt
ROOMS = "rooms"
REQUIRED = {
    WATER: (CONF_WATER_TEMP, CONF_WATER_TARGET, CONF_WATER_BUTTON),
    HEATER: (CONF_HEATER, CONF_WATER_TEMP, CONF_GRID),
    COMPRESSOR: (CONF_COMPRESSOR,),
    LOCK: (CONF_CONTACT,),
    COOLING: (CONF_MODE, CONF_DAY_TEMP),
    EFFICIENCY: (CONF_THERMAL, CONF_ELECTRIC, CONF_COMPRESSOR),
    DEFROST: (CONF_DEFROST_TA, CONF_DEFROST_TB),
    PICTURE: (CONF_DEFROSTING, CONF_CAMERA),
}
DEVICE_NAMES = {
    WATER: "Warmwasser nachladen",
    HEATER: "Heizstab Automatik",
    COMPRESSOR: "Takterkennung",
    LOCK: "WP Sperre",
    COOLING: "Kühlbetrieb",
    EFFICIENCY: "Arbeitszahl",
    DEFROST: "Abtaudiagnose",
    PICTURE: "Abtaubild",
    ROOMS: "Räume",
}

# Schlüssel für die Übersetzung, in der Reihenfolge des Jahres
MONTHS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)
# Der 29. Februar ist erlaubt und zählt nur in Schaltjahren.
MONTH_DAYS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)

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
        # Schon vorher starten, wenn es so warm ist wie vorhergesagt
        "early": True,
        # Bleibt es kälter, trotzdem nachladen, sobald es nicht mehr wärmer wird
        "fallback": True,
        # Lieber zur PV-Spitze, wenn es dann höchstens so viel kälter ist
        "pv": True,
        "pv_colder": 2.0,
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
        # Bei Takten in Bereitschaft schalten, und für wie viele Minuten
        "standby": False,
        "standby_minutes": 60,
    },
    LOCK: {
        "enabled": True,
        "lock": "20:00",
        "release": "07:00",
    },
    COOLING: {
        "enabled": True,
        # Nur wenn es heute wärmer als dieser Wert wird
        "above": 30.0,
        "from": "07:00",
        "to": "20:00",
        # Modus nach dem Kühlen
        "after": "standby",
        # Taupunktwächter: Abstand des Vorlaufs zum höchsten Taupunkt
        "guard": True,
        "reserve_stop": 1.0,
        "reserve_start": 2.0,
        "notify": True,
    },
    EFFICIENCY: {"enabled": True},
    # So viele Tage bleiben die Abtaupunkte im Diagramm
    DEFROST: {"enabled": True, "days": 7},
    PICTURE: {
        "enabled": True,
        # Aus: nur aufnehmen, keine Meldung
        "notify": True,
        # Kameraposition für das Bild und danach, None: nicht bewegen
        "preset_at": None,
        "preset_after": None,
        # Sekunden zwischen Schwenken und Bild
        "wait": 3,
        # So viele Bilder bleiben, dann fällt das älteste heraus
        "keep": 15,
        "title": "WP Abtauen",
        "message": "Es wird abgetaut! Auslöser: {ausloeser}",
    },
}


def _clock(value: Any) -> str:
    return time.fromisoformat(str(value)).strftime("%H:%M")


def _month_day(value: Any) -> str:
    # 2024 ist ein Schaltjahr, der 29. Februar ist also erlaubt.
    try:
        return date.fromisoformat(f"2024-{value}").strftime("%m-%d")
    except ValueError as err:
        raise vol.Invalid("Diesen Tag gibt es im gewählten Monat nicht.") from err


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
            "early": bool,
            "fallback": bool,
            "pv": bool,
            "pv_colder": _decimal(0, 10),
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
            "standby": bool,
            "standby_minutes": _whole(5, 720),
        }
    ),
    LOCK: vol.Schema({"enabled": bool, "lock": _clock, "release": _clock}),
    COOLING: vol.Schema(
        {
            "enabled": bool,
            "above": _decimal(15, 45),
            "from": _clock,
            "to": _clock,
            "after": vol.All(str, vol.Length(min=1)),
            "guard": bool,
            "reserve_stop": _decimal(0, 10),
            "reserve_start": _decimal(0.5, 15),
            "notify": bool,
        }
    ),
    EFFICIENCY: vol.Schema({"enabled": bool}),
    DEFROST: vol.Schema({"enabled": bool, "days": _whole(1, 31)}),
    PICTURE: vol.Schema(
        {
            "enabled": bool,
            "notify": bool,
            "preset_at": vol.Any(None, str),
            "preset_after": vol.Any(None, str),
            "wait": _whole(0, 60),
            "keep": _whole(1, 100),
            "title": vol.All(str, vol.Length(min=1, max=100)),
            "message": vol.All(str, vol.Length(min=1, max=255)),
        }
    ),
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
    if area in (WATER, COOLING) and values["to"] <= values["from"]:
        raise vol.Invalid("Das Ende muss nach dem Anfang liegen.")
    if area == COOLING and values["reserve_start"] < values["reserve_stop"] + 0.5:
        raise vol.Invalid(
            "„Weiter ab Reserve“ muss mindestens 0,5 K über „Stopp unter Reserve“ liegen."
        )
    if area == HEATER:
        if values["off_above"] < values["on_below"] + 2:
            raise vol.Invalid(
                "„Ausschalten ab“ muss mindestens 2 °C über „Einschalten unter“ liegen."
            )
        if values["soc_off"] > values["soc_min"]:
            raise vol.Invalid(
                "Der Akku-Wert zum Ausschalten darf nicht über dem zum Einschalten liegen."
            )
