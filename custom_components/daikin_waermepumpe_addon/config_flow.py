"""Einrichtung und spätere Änderung der zugeordneten Entitäten."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    ObjectSelector,
    ObjectSelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_CAMERA,
    CONF_CAMERA_PRESET,
    CONF_COMPRESSOR,
    CONF_CONTACT,
    CONF_DAY_TEMP,
    CONF_DEFROST_TA,
    CONF_DEFROST_TB,
    CONF_DEFROST_TE,
    CONF_DEFROSTING,
    CONF_ELECTRIC,
    CONF_FLOW,
    CONF_GRID,
    CONF_HEATER,
    CONF_MODE,
    CONF_NOTIFY,
    CONF_OPERATION,
    CONF_OUTDOOR,
    CONF_PICTURE_NOTIFY,
    CONF_PV_PEAK,
    CONF_ROOMS,
    CONF_SOC,
    CONF_THERMAL,
    CONF_WATER_BUTTON,
    CONF_WATER_TARGET,
    CONF_WATER_TEMP,
    CONF_WEATHER,
    DOMAIN,
    ENTITY_KEYS,
    NAME,
    REQUIRED,
)
from .manager import AddonConfigEntry
from .notifier import available_targets
from .rooms import (
    DEW_POINT,
    FLOOR,
    HUMIDITY,
    NAME as ROOM_NAME,
    TEMPERATURE,
    clean,
    suggest,
)

_DOMAINS = {
    CONF_WATER_TEMP: ["sensor", "input_number"],
    CONF_WATER_TARGET: ["number", "input_number"],
    CONF_WATER_BUTTON: ["button", "input_button", "script"],
    CONF_WEATHER: ["weather"],
    CONF_OUTDOOR: ["sensor", "input_number"],
    CONF_PV_PEAK: ["sensor", "input_datetime", "time"],
    CONF_HEATER: ["switch", "input_boolean"],
    CONF_GRID: ["sensor", "input_number"],
    CONF_SOC: ["sensor", "input_number"],
    CONF_COMPRESSOR: ["binary_sensor", "input_boolean"],
    CONF_CONTACT: ["switch", "input_boolean"],
    CONF_MODE: ["select", "input_select"],
    CONF_DAY_TEMP: ["input_number", "sensor", "number"],
    CONF_FLOW: ["sensor", "input_number"],
    CONF_THERMAL: ["sensor", "input_number"],
    CONF_ELECTRIC: ["sensor", "input_number"],
    CONF_OPERATION: ["sensor", "select", "input_select"],
    CONF_DEFROST_TA: ["sensor", "input_number"],
    CONF_DEFROST_TB: ["sensor", "input_number"],
    CONF_DEFROST_TE: ["sensor", "input_number"],
    CONF_DEFROSTING: ["binary_sensor", "input_boolean"],
    CONF_CAMERA: ["camera"],
    CONF_CAMERA_PRESET: ["select", "input_select"],
}
# Passt genau eine vorhandene Entität, ist sie bei der Einrichtung vorausgefüllt.
_GUESSES = {
    CONF_WATER_TEMP: r"sensor\.daikin_can_warmwassertemperatur",
    CONF_WATER_TARGET: r"number\.daikin_can_t_ww_soll_1",
    CONF_WATER_BUTTON: r"button\.daikin_can_warmwasser_bereiten",
    CONF_WEATHER: r"weather\..+",
    CONF_OUTDOOR: r"sensor\.netatmo_outdoor_temperatur",
    CONF_PV_PEAK: r"sensor\.power_highest_peak_time_today",
    CONF_HEATER: r"switch\.heizstab_w(ae|a)rmepumpe",
    CONF_GRID: r"sensor\.shellypro3em_[0-9a-f]+_total_active_power",
    CONF_SOC: r"sensor\..+_soc_system",
    CONF_COMPRESSOR: r"binary_sensor\.daikin_can_verdichter",
    CONF_CONTACT: r"switch\.daikin_can_raumthermostat",
    CONF_MODE: r"select\.daikin_can_betriebsmodus",
    CONF_DAY_TEMP: r"input_number\.temperatur_heute",
    CONF_FLOW: r"sensor\.daikin_can_tvbh",
    CONF_THERMAL: r"sensor\.daikin_can_thermische_leistung",
    CONF_ELECTRIC: r"sensor\.shelly_wp_total_active_power",
    CONF_OPERATION: r"sensor\.daikin_can_betriebsart",
    CONF_DEFROST_TA: r"sensor\.daikin_uart_aussenlufttemperatur",
    CONF_DEFROST_TB: r"sensor\.daikin_uart_temperatur_lamellenwarmetauscher",
    CONF_DEFROST_TE: r"sensor\.daikin_uart_verdampfungstemperatur",
    CONF_DEFROSTING: r"binary_sensor\.daikin_uart_abtauvorgang",
}


def _guess(hass: HomeAssistant) -> dict[str, str]:
    ids = hass.states.async_entity_ids()
    found = {}
    for key, pattern in _GUESSES.items():
        matches = [eid for eid in ids if re.fullmatch(pattern, eid)]
        if len(matches) == 1:
            found[key] = matches[0]
    return found


def _schema(hass: HomeAssistant, chosen: list[str]) -> vol.Schema:
    targets = dict(available_targets(hass))
    for value in chosen:
        # Ein zurzeit fehlendes Ziel soll beim Speichern nicht verloren gehen.
        targets.setdefault(value, value.split(":", 1)[-1])
    fields: dict[Any, Any] = {
        vol.Optional(key): EntitySelector(EntitySelectorConfig(domain=_DOMAINS[key]))
        for key in ENTITY_KEYS
    }
    for key in (CONF_NOTIFY, CONF_PICTURE_NOTIFY):
        fields[vol.Optional(key)] = SelectSelector(
            SelectSelectorConfig(
                options=[
                    SelectOptionDict(value=value, label=label)
                    for value, label in targets.items()
                ],
                multiple=True,
                mode=SelectSelectorMode.DROPDOWN,
            )
        )
    return vol.Schema(fields)


def _check(user_input: dict[str, Any]) -> dict[str, str]:
    """Mindestens eine Funktion muss vollständig sein."""
    for keys in REQUIRED.values():
        if all(user_input.get(key) for key in keys):
            return {}
    return {"base": "incomplete"}


def _complete(user_input: dict[str, Any]) -> dict[str, Any]:
    """Leere Felder mitspeichern, damit sie später leer bleiben."""
    return {**dict.fromkeys(ENTITY_KEYS), **user_input}


class AddonConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ersteinrichtung."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: AddonConfigEntry) -> AddonOptionsFlow:
        """Zuordnung später ändern."""
        return AddonOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Entitäten auswählen."""
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := _check(user_input)):
            return self.async_create_entry(
                title=NAME, data={}, options=_complete(user_input)
            )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                _schema(self.hass, []),
                _guess(self.hass) if user_input is None else user_input,
            ),
            errors=errors,
        )


_VALUE = EntitySelector(EntitySelectorConfig(domain=["sensor", "input_number"]))
_ROOM_LIST = ObjectSelector(
    ObjectSelectorConfig(
        multiple=True,
        label_field=ROOM_NAME,
        description_field=FLOOR,
        translation_key="rooms",
        fields={
            ROOM_NAME: {"required": True, "selector": TextSelector()},
            FLOOR: {"selector": TextSelector()},
            TEMPERATURE: {"selector": _VALUE},
            HUMIDITY: {"selector": _VALUE},
            DEW_POINT: {"selector": _VALUE},
        },
    )
)


class AddonOptionsFlow(OptionsFlow):
    """Entitäten und Räume ändern."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Bereich wählen."""
        return self.async_show_menu(
            step_id="init", menu_options=["entities", "rooms", "rooms_text"]
        )

    async def async_step_entities(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Zugeordnete Entitäten."""
        errors: dict[str, str] = {}
        current = self.config_entry.options
        if user_input is not None and not (errors := _check(user_input)):
            data = _complete(user_input)
            if rooms := current.get(CONF_ROOMS):
                data[CONF_ROOMS] = rooms
            return self.async_create_entry(data=data)
        # Felder, die es bei der letzten Einrichtung noch nicht gab, vorausfüllen
        guess = {k: v for k, v in _guess(self.hass).items() if k not in current}
        known = {k: v for k, v in current.items() if v is not None}
        chosen = [
            target
            for key in (CONF_NOTIFY, CONF_PICTURE_NOTIFY)
            for target in current.get(key, [])
        ]
        return self.async_show_form(
            step_id="entities",
            data_schema=self.add_suggested_values_to_schema(
                _schema(self.hass, chosen),
                {**guess, **known} if user_input is None else user_input,
            ),
            errors=errors,
        )

    async def async_step_rooms(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Räume einzeln bearbeiten."""
        return self._rooms("rooms", _ROOM_LIST, user_input, suggest(self.hass))

    async def async_step_rooms_text(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Alle Räume als YAML einfügen."""
        return self._rooms("rooms_text", ObjectSelector(), user_input)

    def _rooms(
        self,
        step: str,
        field: ObjectSelector,
        user_input: dict[str, Any] | None,
        suggested: list[dict[str, Any]] | None = None,
    ) -> ConfigFlowResult:
        current = self.config_entry.options
        # Beim ersten Mal mit den Bereichen von Home Assistant beginnen
        rooms = list(current.get(CONF_ROOMS, suggested) or [])
        errors: dict[str, str] = {}
        reason = ""
        if user_input is not None:
            rooms = user_input.get(CONF_ROOMS) or []
            try:
                return self.async_create_entry(
                    data={**current, CONF_ROOMS: clean(rooms)}
                )
            except vol.Invalid as err:
                errors["base"], reason = "rooms", str(err)
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Optional(CONF_ROOMS): field}), {CONF_ROOMS: rooms}
            ),
            errors=errors,
            description_placeholders={"reason": reason},
        )
