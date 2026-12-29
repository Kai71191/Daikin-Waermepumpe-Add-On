"""Erzeugt translations/*.json und icons.json. Aufruf: python tools/build_texts.py"""

import json
import pathlib

T = (
    pathlib.Path(__file__).parent.parent
    / "custom_components"
    / "daikin_waermepumpe_addon"
)
# platform, key, icon, de, en, states(de), states(en)
RES_DE = dict(
    started="Wärmepumpe gestartet",
    warm="Nicht nötig, warm genug",
    outdoor="Wartet, draußen noch zu kalt",
    heater="Heizstab läuft",
    season="Heizstab-Zeitraum",
    sensor="Wert fehlt",
    failed="Start fehlgeschlagen",
    missed="Verpasst",
)
RES_EN = dict(
    started="Heat pump started",
    warm="Not needed, warm enough",
    outdoor="Waiting, still too cold outside",
    heater="Heating element running",
    season="Heating element period",
    sensor="Value missing",
    failed="Start failed",
    missed="Missed",
)
ST_DE = dict(
    heating="Heizt",
    warm="Warm genug",
    surplus="Wartet auf Überschuss",
    soc="Akku zu leer",
    waiting="Überschuss erkannt, wartet kurz",
    draw="Aus wegen Netzbezug",
    season="Außerhalb des Zeitraums",
    paused="Pause, von Hand ausgeschaltet",
    disabled="Automatik aus",
    sensor="Wert fehlt",
    unavailable="Heizstab nicht erreichbar",
)
ST_EN = dict(
    heating="Heating",
    warm="Warm enough",
    surplus="Waiting for surplus",
    soc="Battery too low",
    waiting="Surplus detected, waiting briefly",
    draw="Off due to grid draw",
    season="Outside the period",
    paused="Paused, switched off by hand",
    disabled="Automatic off",
    sensor="Value missing",
    unavailable="Heating element unavailable",
)
R = [
    (
        "switch",
        "water_enabled",
        "mdi:water-boiler",
        "Nachladen wärmster Tageszeitpunkt",
        "Reheat at the warmest time of day",
    ),
    (
        "switch",
        "water_in_season",
        "mdi:weather-partly-cloudy",
        "Nachladen auch im Heizstab-Zeitraum",
        "Also reheat during the heating element period",
    ),
    (
        "number",
        "water_target",
        "mdi:thermometer-water",
        "Soll der Wärmepumpe",
        "Heat pump target",
    ),
    (
        "number",
        "water_diff",
        "mdi:thermometer-minus",
        "Nachladen unter Soll",
        "Reheat below target",
    ),
    (
        "time",
        "water_from",
        "mdi:clock-start",
        "Nachladen frühestens",
        "Reheat not before",
    ),
    ("time", "water_to", "mdi:clock-end", "Nachladen spätestens", "Reheat not after"),
    (
        "sensor",
        "water_warmest",
        "mdi:weather-sunny",
        "Wärmster Zeitpunkt heute",
        "Warmest time today",
    ),
    (
        "sensor",
        "water_expected",
        "mdi:sun-thermometer-outline",
        "Erwartete Temperatur",
        "Expected temperature",
    ),
    (
        "switch",
        "water_compare",
        "mdi:thermometer-check",
        "Außentemperatur abgleichen",
        "Compare outdoor temperature",
    ),
    (
        "number",
        "water_tolerance",
        "mdi:plus-minus-variant",
        "Abgleich ±",
        "Comparison ±",
    ),
    (
        "sensor",
        "water_result",
        "mdi:information-outline",
        "Letztes Ergebnis",
        "Last result",
        RES_DE,
        RES_EN,
    ),
    ("sensor", "water_last_start", "mdi:history", "Letzter Start", "Last start"),
    ("switch", "heater_enabled", "mdi:heating-coil", "Automatik", "Automatic"),
    (
        "switch",
        "heater_lower",
        "mdi:arrow-collapse-down",
        "WP-Soll im Zeitraum absenken",
        "Lower heat pump target during the period",
    ),
    (
        "number",
        "heater_lower_to",
        "mdi:thermometer-low",
        "WP-Soll im Zeitraum",
        "Heat pump target during the period",
    ),
    (
        "switch",
        "heater_limit_season",
        "mdi:calendar-range",
        "Nur im Zeitraum heizen",
        "Heat only during the period",
    ),
    (
        "switch",
        "heater_use_soc",
        "mdi:home-battery-outline",
        "Akkustand beachten",
        "Consider battery level",
    ),
    ("date", "heater_start", "mdi:calendar-start", "Zeitraum Anfang", "Period begin"),
    ("date", "heater_end", "mdi:calendar-end", "Zeitraum Ende", "Period end"),
    (
        "number",
        "heater_on_below",
        "mdi:thermometer-plus",
        "Ein: Wasser unter",
        "On: water below",
    ),
    (
        "number",
        "heater_off_above",
        "mdi:thermometer-check",
        "Aus: Wasser ab",
        "Off: water from",
    ),
    (
        "number",
        "heater_surplus",
        "mdi:solar-power",
        "Ein: Einspeisung ab",
        "On: feed-in from",
    ),
    ("number", "heater_soc_min", "mdi:battery-60", "Ein: Akku ab", "On: battery from"),
    (
        "number",
        "heater_draw",
        "mdi:transmission-tower-export",
        "Aus: Netzbezug über",
        "Off: grid draw above",
    ),
    (
        "number",
        "heater_soc_off",
        "mdi:battery-30",
        "Aus: und Akku unter",
        "Off: with battery below",
    ),
    ("number", "heater_delay", "mdi:timer-sand", "Wartezeit", "Delay"),
    (
        "sensor",
        "heater_status",
        "mdi:information-outline",
        "Status",
        "Status",
        ST_DE,
        ST_EN,
    ),
    (
        "switch",
        "compressor_enabled",
        "mdi:heat-pump-outline",
        "Takterkennung",
        "Short-cycling detection",
    ),
    (
        "switch",
        "compressor_notify",
        "mdi:bell-outline",
        "Meldung senden",
        "Send notification",
    ),
    (
        "number",
        "compressor_starts",
        "mdi:counter",
        "Takten ab Anzahl Starts",
        "Cycling from number of starts",
    ),
    (
        "number",
        "compressor_minutes",
        "mdi:timer-outline",
        "Takten im Zeitraum von",
        "Cycling within",
    ),
    (
        "number",
        "compressor_pause",
        "mdi:bell-sleep-outline",
        "Erneut melden nach",
        "Notify again after",
    ),
    (
        "binary_sensor",
        "compressor_cycling",
        None,
        "Taktet",
        "Short-cycling",
        dict(on="Taktet", off="Normal"),
        dict(on="Cycling", off="Normal"),
    ),
    (
        "sensor",
        "compressor_count",
        "mdi:counter",
        "Starts im Zeitraum",
        "Starts within the period",
    ),
    (
        "sensor",
        "compressor_today",
        "mdi:calendar-today",
        "Starts heute",
        "Starts today",
    ),
    (
        "sensor",
        "compressor_last_alert",
        "mdi:bell-outline",
        "Letzte Meldung",
        "Last notification",
    ),
    (
        "button",
        "compressor_test",
        "mdi:bell-ring-outline",
        "Testmeldung senden",
        "Send test notification",
    ),
    ("switch", "lock_enabled", "mdi:clock-outline", "Zeitsteuerung", "Schedule"),
    ("time", "lock_lock_time", "mdi:clock-outline", "Sperren um", "Lock at"),
    (
        "time",
        "lock_release_time",
        "mdi:clock-outline",
        "Freigeben um",
        "Release at",
    ),
    (
        "binary_sensor",
        "lock_locked",
        None,
        "Wärmepumpe",
        "Heat pump",
        dict(on="Gesperrt", off="Freigegeben"),
        dict(on="Locked", off="Released"),
    ),
    ("sensor", "lock_next_lock", "mdi:lock-clock", "Nächste Sperre", "Next lock"),
    (
        "sensor",
        "lock_next_release",
        "mdi:lock-open-outline",
        "Nächste Freigabe",
        "Next release",
    ),
]
F_DE = {
    "water_temp": ("Warmwasser Ist", "Aktuelle Temperatur im Speicher."),
    "water_target": ("Warmwasser Soll", "Soll-Temperatur der Wärmepumpe."),
    "water_button": (
        "Warmwasser bereiten",
        "Startet die Warmwasserbereitung der Wärmepumpe.",
    ),
    "weather": (
        "Wetter",
        "Muss eine Stundenvorhersage liefern. Ohne Wetter wird zur Mitte des Zeitfensters geprüft.",
    ),
    "outdoor": ("Außentemperatur", "Optional. Für den Abgleich mit der Vorhersage."),
    "heater": ("Heizstab", "Schalter des Heizstabs."),
    "grid": ("Netzleistung", "Einspeisung negativ, Bezug positiv."),
    "soc": (
        "Ladestand Batteriespeicher",
        "Optional. Ohne Ladestand zählen nur Einspeisung und Netzbezug.",
    ),
    "compressor": ("Verdichter", "Ein, solange der Verdichter läuft."),
    "contact": (
        "Kontakt Raumthermostat",
        "Ein bedeutet gesperrt, Aus bedeutet freigegeben.",
    ),
    "notify": (
        "Benachrichtigung an",
        "Für die Takt-Meldung. Ohne Auswahl erscheint sie in Home Assistant.",
    ),
}
F_EN = {
    "water_temp": ("Hot water temperature", "Current temperature in the tank."),
    "water_target": ("Hot water target", "Target temperature of the heat pump."),
    "water_button": (
        "Prepare hot water",
        "Starts hot water preparation of the heat pump.",
    ),
    "weather": (
        "Weather",
        "Must provide an hourly forecast. Without weather, the check runs in the middle of the time window.",
    ),
    "outdoor": (
        "Outdoor temperature",
        "Optional. For the comparison with the forecast.",
    ),
    "heater": ("Heating element", "Switch of the heating element."),
    "grid": ("Grid power", "Feed-in negative, draw positive."),
    "soc": ("Battery level", "Optional. Without it, only feed-in and grid draw count."),
    "compressor": ("Compressor", "On while the compressor is running."),
    "contact": ("Room thermostat contact", "On means locked, off means released."),
    "notify": (
        "Notify",
        "For the short-cycling alert. Without a selection it appears in Home Assistant.",
    ),
}


def texts(de):
    i = 3 if de else 4
    F = F_DE if de else F_EN
    desc = (
        "Jede Funktion braucht nur ihre eigenen Entitäten. Nicht benötigte Felder bleiben leer."
        if de
        else "Each function only needs its own entities. Leave fields you do not need empty."
    )
    step = lambda title: {
        "title": title,
        "description": desc,
        "data": {k: v[0] for k, v in F.items()},
        "data_description": {k: v[1] for k, v in F.items()},
    }
    err = {
        "incomplete": "Keine Funktion ist vollständig. Nötig sind zum Beispiel Verdichter oder Kontakt Raumthermostat."
        if de
        else "No function is complete. For example, select the compressor or the room thermostat contact."
    }
    ent = {}
    for r in R:
        e = {"name": r[i]}
        if len(r) > 5:
            e["state"] = r[5] if de else r[6]
        ent.setdefault(r[0], {})[r[1]] = e
    out = {
        "config": {
            "abort": {
                "single_instance_allowed": "Bereits eingerichtet. Es ist nur eine Instanz möglich."
                if de
                else "Already configured. Only one instance is possible."
            },
            "error": err,
            "step": {"user": step("Entitäten zuordnen" if de else "Assign entities")},
        },
        "options": {
            "error": err,
            "step": {"init": step("Entitäten zuordnen" if de else "Assign entities")},
        },
        "entity": ent,
    }
    attr = {
        "geprueft": {"name": "Geprüft" if de else "Checked"},
        "ist": {"name": "Ist" if de else "Actual"},
        "soll": {"name": "Soll" if de else "Target"},
    }
    ent["sensor"]["water_result"]["state_attributes"] = attr
    ent["sensor"]["heater_status"]["state_attributes"] = {
        "pause_bis": {"name": "Pause bis" if de else "Paused until"}
    }
    return out


def dump(p, o):
    p.write_text(json.dumps(o, indent=2, ensure_ascii=False) + "\n")


dump(T / "translations/de.json", texts(True))
dump(T / "translations/en.json", texts(False))
ic = {}
for r in R:
    if r[2]:
        ic.setdefault(r[0], {})[r[1]] = {"default": r[2]}
ic["binary_sensor"] = {
    "lock_locked": {
        "default": "mdi:lock-open-variant-outline",
        "state": {"on": "mdi:lock"},
    },
    "compressor_cycling": {
        "default": "mdi:check-circle-outline",
        "state": {"on": "mdi:alert"},
    },
}
dump(T / "icons.json", {"entity": ic})
