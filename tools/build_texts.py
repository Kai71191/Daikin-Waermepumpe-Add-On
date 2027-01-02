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
    early="Vorzeitig gestartet",
    cold="Nicht nachgeladen, zu kalt",
    warm="Nicht nötig, warm genug",
    outdoor="Wartet, draußen noch zu kalt",
    standby="Wartet, Wärmepumpe in Bereitschaft",
    heater="Heizstab läuft",
    season="Heizstab-Zeitraum",
    sensor="Wert fehlt",
    failed="Start fehlgeschlagen",
    missed="Verpasst",
)
RES_EN = dict(
    started="Heat pump started",
    early="Started early",
    cold="Not reheated, too cold",
    warm="Not needed, warm enough",
    outdoor="Waiting, still too cold outside",
    standby="Waiting, heat pump in standby",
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
KIND_DE = dict(
    heat="Heizen",
    water="Warmwasser",
    cool="Kühlen",
    other="Sonstiges",
    idle="Verdichter aus",
)
KIND_EN = dict(
    heat="Heating",
    water="Hot water",
    cool="Cooling",
    other="Other",
    idle="Compressor off",
)
MODE_DE = dict(standby="Standby", heating="Heizen", cooling="Kühlen", summer="Sommer")
MODE_EN = dict(standby="Standby", heating="Heating", cooling="Cooling", summer="Summer")
COOL_DE = dict(
    cooling="Kühlt",
    cool="Nicht nötig, nicht warm genug",
    dew="Taupunkt zu hoch",
    unknown="Taupunkt unbekannt",
    outside="Außerhalb der Kühlzeit",
    manual="Von Hand beendet, morgen wieder",
    disabled="Ausgeschaltet",
    sensor="Temperatur fehlt",
    failed="Umschalten fehlgeschlagen",
    unavailable="Betriebsmodus nicht erreichbar",
)
COOL_EN = dict(
    cooling="Cooling",
    cool="Not needed, not warm enough",
    dew="Dew point too high",
    unknown="Dew point unknown",
    outside="Outside cooling hours",
    manual="Ended by hand, again tomorrow",
    disabled="Switched off",
    sensor="Temperature missing",
    failed="Switching failed",
    unavailable="Operating mode unavailable",
)
KEYS = "january february march april may june july august september october november december".split()
MO_DE = dict(
    zip(
        KEYS,
        "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(),
    )
)
MO_EN = {key: key.capitalize() for key in KEYS}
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
        "rooms_dew_point",
        "mdi:water-thermometer-outline",
        "{room} Taupunkt",
        "{room} dew point",
    ),
    (
        "switch",
        "water_early",
        "mdi:clock-fast",
        "Früher, wenn schon warm genug",
        "Earlier if already warm enough",
    ),
    (
        "switch",
        "water_fallback",
        "mdi:thermometer-chevron-down",
        "Auch nachladen, wenn kälter",
        "Reheat even if colder",
    ),
    (
        "sensor",
        "water_outside",
        "mdi:thermometer",
        "Außentemperatur Ist",
        "Outdoor temperature now",
    ),
    (
        "sensor",
        "water_current",
        "mdi:thermometer-water",
        "Warmwasser Ist",
        "Hot water now",
    ),
    (
        "sensor",
        "water_warmest",
        "mdi:weather-sunny",
        "Wärmster Zeitpunkt laut Vorhersage",
        "Warmest time by forecast",
    ),
    (
        "sensor",
        "water_expected",
        "mdi:sun-thermometer-outline",
        "Erwartete Außentemperatur",
        "Expected outdoor temperature",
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
    ("switch", "heater_enabled", "mdi:heating-coil", "Aktiv", "Active"),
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
    (
        "number",
        "heater_start_day",
        "mdi:calendar-start",
        "Zeitraum Anfang Tag",
        "Period begin day",
    ),
    (
        "select",
        "heater_start_month",
        "mdi:calendar-start",
        "Zeitraum Anfang Monat",
        "Period begin month",
        MO_DE,
        MO_EN,
    ),
    (
        "number",
        "heater_end_day",
        "mdi:calendar-end",
        "Zeitraum Ende Tag",
        "Period end day",
    ),
    (
        "select",
        "heater_end_month",
        "mdi:calendar-end",
        "Zeitraum Ende Monat",
        "Period end month",
        MO_DE,
        MO_EN,
    ),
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
        "Aktiv",
        "Active",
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
        "switch",
        "compressor_standby",
        "mdi:power-standby",
        "Bei Takten in Bereitschaft",
        "Standby on short-cycling",
    ),
    (
        "number",
        "compressor_standby_minutes",
        "mdi:timer-pause-outline",
        "Dauer der Bereitschaft",
        "Standby duration",
    ),
    (
        "sensor",
        "compressor_standby_until",
        "mdi:power-standby",
        "Bereitschaft bis",
        "Standby until",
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
    ("switch", "cooling_enabled", "mdi:snowflake", "Aktiv", "Active"),
    ("number", "cooling_above", "mdi:thermometer-high", "Kühlen über", "Cool above"),
    ("time", "cooling_from", "mdi:clock-start", "Kühlen von", "Cool from"),
    ("time", "cooling_to", "mdi:clock-end", "Kühlen bis", "Cool until"),
    (
        "select",
        "cooling_after",
        "mdi:keyboard-return",
        "Modus danach",
        "Mode afterwards",
        MODE_DE,
        MODE_EN,
    ),
    (
        "sensor",
        "cooling_status",
        "mdi:information-outline",
        "Status",
        "Status",
        COOL_DE,
        COOL_EN,
    ),
    (
        "sensor",
        "cooling_day_temp",
        "mdi:sun-thermometer-outline",
        "Temperatur heute",
        "Temperature today",
    ),
    (
        "switch",
        "cooling_guard",
        "mdi:water-alert-outline",
        "Taupunktwächter",
        "Dew point guard",
    ),
    (
        "switch",
        "cooling_notify",
        "mdi:bell-outline",
        "Meldung bei Stopp",
        "Notify on stop",
    ),
    (
        "number",
        "cooling_reserve_stop",
        "mdi:water-off-outline",
        "Stopp unter Reserve",
        "Stop below reserve",
    ),
    (
        "number",
        "cooling_reserve_start",
        "mdi:water-check-outline",
        "Weiter ab Reserve",
        "Resume from reserve",
    ),
    (
        "sensor",
        "cooling_reserve",
        "mdi:arrow-expand-vertical",
        "Taupunktreserve",
        "Dew point reserve",
    ),
    (
        "sensor",
        "cooling_room",
        "mdi:home-alert-outline",
        "Kritischster Raum",
        "Most critical room",
    ),
    ("switch", "efficiency_enabled", "mdi:chart-line", "Aktiv", "Active"),
    ("sensor", "efficiency_now", "mdi:speedometer", "Aktuell", "Current"),
    (
        "sensor",
        "efficiency_kind",
        "mdi:tag-outline",
        "Zählt gerade als",
        "Currently counted as",
        KIND_DE,
        KIND_EN,
    ),
    *[
        ("sensor", f"efficiency_{kind}_{period}", icon, f"{de} {pde}", f"{en} {pen}")
        for kind, icon, de, en in (
            ("total", "mdi:sigma", "Gesamt", "Total"),
            ("heat", "mdi:radiator", "Heizen", "Heating"),
            ("water", "mdi:water-boiler", "Warmwasser", "Hot water"),
            ("cool", "mdi:snowflake", "Kühlen", "Cooling"),
        )
        for period, pde, pen in (
            ("day", "heute", "today"),
            ("month", "Monat", "month"),
            ("year", "Jahr", "year"),
        )
    ],
    (
        "switch",
        "defrost_enabled",
        "mdi:snowflake-melt",
        "Aktiv",
        "Active",
    ),
    (
        "sensor",
        "defrost_status",
        "mdi:chart-scatter-plot",
        "Bereich",
        "Zone",
        dict(
            free="Kein Abtauen",
            timed="Abtauen nach 2 Stunden",
            now="Abtauen angefordert",
            active="Taut gerade ab",
        ),
        dict(
            free="No defrost",
            timed="Defrost after 2 hours",
            now="Defrost requested",
            active="Defrosting",
        ),
    ),
    (
        "sensor",
        "defrost_last",
        "mdi:history",
        "Letztes Abtauen",
        "Last defrost",
    ),
    (
        "sensor",
        "defrost_today",
        "mdi:calendar-today",
        "Abtauvorgänge heute",
        "Defrosts today",
    ),
    (
        "number",
        "defrost_days",
        "mdi:calendar-range",
        "Punkte anzeigen für",
        "Show points for",
    ),
    ("switch", "picture_enabled", "mdi:camera", "Aktiv", "Active"),
    ("image", "picture_last", "mdi:image", "Letztes Bild", "Last picture"),
    (
        "switch",
        "picture_notify",
        "mdi:message-image-outline",
        "Meldung mit Bild",
        "Notification with picture",
    ),
    (
        "select",
        "picture_preset_at",
        "mdi:cctv",
        "Kameraposition für das Bild",
        "Camera position for the picture",
        dict(stay="Nicht bewegen"),
        dict(stay="Do not move"),
    ),
    (
        "select",
        "picture_preset_after",
        "mdi:undo-variant",
        "Kameraposition danach",
        "Camera position afterwards",
        dict(stay="Nicht bewegen"),
        dict(stay="Do not move"),
    ),
    (
        "number",
        "picture_wait",
        "mdi:timer-outline",
        "Wartezeit vor dem Bild",
        "Wait before the picture",
    ),
    (
        "number",
        "picture_keep",
        "mdi:image-multiple-outline",
        "Bilder behalten",
        "Pictures to keep",
    ),
    ("text", "picture_title", "mdi:format-title", "Titel", "Title"),
    ("text", "picture_message", "mdi:message-text-outline", "Text", "Text"),
    ("button", "picture_test", "mdi:camera-iris", "Testbild", "Test picture"),
    (
        "sensor",
        "water_planned",
        "mdi:clock-check-outline",
        "Geplantes Nachladen",
        "Planned reheating",
    ),
    (
        "switch",
        "water_pv",
        "mdi:solar-power",
        "PV-Spitze bevorzugen",
        "Prefer PV peak",
    ),
    (
        "number",
        "water_pv_colder",
        "mdi:thermometer-minus",
        "PV-Spitze darf kälter sein um",
        "PV peak may be colder by",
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
    "pv_peak": (
        "PV-Spitze heute",
        "Optional. Uhrzeit, zu der die PV-Prognose am höchsten ist, zum Beispiel von Forecast.Solar.",
    ),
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
    "mode": (
        "Betriebsmodus",
        "Auswahl der Wärmepumpe mit dem Modus „cooling“. Für den Kühlbetrieb.",
    ),
    "day_temp": (
        "Temperatur heute",
        "Vorhergesagte Höchsttemperatur des Tages. Für den Kühlbetrieb.",
    ),
    "flow": ("Vorlauf", "Vorlauftemperatur für den Taupunktwächter."),
    "thermal": (
        "Thermische Leistung",
        "Für die Arbeitszahl. Beim Kühlen darf der Wert negativ sein.",
    ),
    "electric": (
        "Elektrische Leistung",
        "Stromaufnahme der Wärmepumpe. Für die Arbeitszahl.",
    ),
    "operation": (
        "Betriebsart",
        "Heizen, Warmwasser oder Kühlen. Teilt die Arbeitszahl auf.",
    ),
    "defrost_ta": (
        "Außenluft (Ta)",
        "Außentemperatur am Außengerät. Für die Abtaudiagnose.",
    ),
    "defrost_tb": (
        "Wärmetauscher (Tb)",
        "Temperatur des Wärmetauschers im Außengerät. Für die Abtaudiagnose.",
    ),
    "defrost_te": (
        "Verdampfungstemperatur (Te)",
        "Optional. Nur für Außengeräte, die sie beim Heizen messen. Bei RRLQ006 und RRLQ008 (CAV3) leer lassen.",
    ),
    "defrosting": (
        "Abtauvorgang",
        "Ein, solange abgetaut wird. Für das Abtaudiagramm und das Abtaubild.",
    ),
    "camera": ("Kamera", "Nimmt beim Abtauen ein Bild auf."),
    "camera_preset": (
        "Kameraposition",
        "Optional. Auswahl, mit der die Kamera eine Position anfährt. Welche, stellst du beim Gerät „Abtaubild“ ein.",
    ),
    "notify": (
        "Benachrichtigung an",
        "Für alle Meldungen. Ohne Auswahl erscheinen sie in Home Assistant.",
    ),
    "picture_notify": (
        "Abtaubild an",
        "Optional. Andere Ziele für die Meldung beim Abtauen. Leer: dieselben wie oben.",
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
    "pv_peak": (
        "PV peak today",
        "Optional. Time of the highest solar forecast, for example from Forecast.Solar.",
    ),
    "heater": ("Heating element", "Switch of the heating element."),
    "grid": ("Grid power", "Feed-in negative, draw positive."),
    "soc": ("Battery level", "Optional. Without it, only feed-in and grid draw count."),
    "compressor": ("Compressor", "On while the compressor is running."),
    "contact": ("Room thermostat contact", "On means locked, off means released."),
    "mode": (
        "Operating mode",
        'Heat pump selection with the mode "cooling". For cooling.',
    ),
    "day_temp": ("Today's temperature", "Forecast maximum of the day. For cooling."),
    "flow": ("Flow temperature", "For the dew point guard."),
    "thermal": (
        "Thermal power",
        "For the performance factor. May be negative while cooling.",
    ),
    "electric": (
        "Electrical power",
        "Power draw of the heat pump. For the performance factor.",
    ),
    "operation": (
        "Operating state",
        "Heating, hot water or cooling. Splits the performance factor.",
    ),
    "defrost_ta": (
        "Outdoor air (Ta)",
        "Air temperature at the outdoor unit. For the defrost diagnosis.",
    ),
    "defrost_tb": (
        "Heat exchanger (Tb)",
        "Temperature of the outdoor heat exchanger. For the defrost diagnosis.",
    ),
    "defrost_te": (
        "Evaporating temperature (Te)",
        "Optional. Only for outdoor units that measure it while heating. Leave empty for RRLQ006 and RRLQ008 (CAV3).",
    ),
    "defrosting": (
        "Defrosting",
        "On while defrosting. For the defrost diagram and the defrost picture.",
    ),
    "camera": ("Camera", "Takes a picture when defrosting starts."),
    "camera_preset": (
        "Camera position",
        "Optional. Selection that moves the camera to a position. Choose which one on the device “Abtaubild”.",
    ),
    "notify": (
        "Notify",
        "For all notifications. Without a selection they appear in Home Assistant.",
    ),
    "picture_notify": (
        "Defrost picture to",
        "Optional. Other targets for the defrost notification. Empty: same as above.",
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
            "error": {**err, "rooms": "{reason}"},
            "step": {
                "init": {
                    "title": "Daikin Wärmepumpe Add-On",
                    "menu_options": {
                        "entities": "Entitäten zuordnen" if de else "Assign entities",
                        "rooms": "Räume bearbeiten" if de else "Edit rooms",
                        "rooms_text": "Räume als Text einfügen"
                        if de
                        else "Paste rooms as text",
                    },
                },
                "entities": step("Entitäten zuordnen" if de else "Assign entities"),
                "rooms": {
                    "title": "Räume bearbeiten" if de else "Edit rooms",
                    "description": "Der Taupunkt wird aus Temperatur und Feuchte berechnet und je Raum als Sensor angelegt. Sind noch keine Räume eingetragen, werden passende aus deinen Bereichen vorgeschlagen."
                    if de
                    else "The dew point is calculated from temperature and humidity and added as a sensor for each room. If there are no rooms yet, matching ones from your areas are suggested.",
                    "data": {"rooms": "Räume" if de else "Rooms"},
                },
                "rooms_text": {
                    "title": "Räume als Text einfügen" if de else "Paste rooms as text",
                    "description": "Liste im YAML-Format. Je Raum name, temperatur und feuchte, dazu wahlweise etage."
                    if de
                    else "List in YAML format. For each room name, temperatur and feuchte (humidity), optionally etage (floor).",
                    "data": {"rooms": "Räume" if de else "Rooms"},
                },
            },
        },
        "entity": ent,
        "selector": {
            "rooms": {
                "fields": {
                    "name": {"name": "Name"},
                    "etage": {"name": "Etage" if de else "Floor"},
                    "temperatur": {"name": "Temperatur" if de else "Temperature"},
                    "feuchte": {"name": "Luftfeuchte" if de else "Humidity"},
                    "taupunkt": {
                        "name": "Eigener Taupunkt-Sensor (nur als Ersatz)"
                        if de
                        else "Own dew point sensor (fallback only)"
                    },
                }
            }
        },
    }
    attr = {
        "geprueft": {"name": "Geprüft" if de else "Checked"},
        "aussen": {"name": "Außentemperatur" if de else "Outdoor temperature"},
        "ist": {"name": "Ist" if de else "Actual"},
        "soll": {"name": "Soll" if de else "Target"},
    }
    ent["sensor"]["water_result"]["state_attributes"] = attr
    ent["sensor"]["heater_status"]["state_attributes"] = {
        "pause_bis": {"name": "Pause bis" if de else "Paused until"}
    }
    names = {
        "vorheriger_zeitraum": ("Zeitraum davor", "Previous period"),
    }
    for key, value in ent["sensor"].items():
        if key.startswith(
            (
                "efficiency_total",
                "efficiency_heat",
                "efficiency_water",
                "efficiency_cool",
            )
        ):
            value["state_attributes"] = {
                k: {"name": v[0 if de else 1]} for k, v in names.items()
            }
    ent["sensor"]["cooling_reserve"]["state_attributes"] = {
        "taupunkt": {"name": "Höchster Taupunkt" if de else "Highest dew point"},
        "ohne_daten": {"name": "Räume ohne Daten" if de else "Rooms without data"},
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
