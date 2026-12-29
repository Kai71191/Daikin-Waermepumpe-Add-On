"""Räume mit Temperatur, Feuchte und Taupunkt."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
)
from homeassistant.util import slugify

from .const import CONF_FLOW, DOMAIN

if TYPE_CHECKING:
    from .manager import AddonManager

NAME, FLOOR = "name", "etage"
TEMPERATURE, HUMIDITY, DEW_POINT = "temperatur", "feuchte", "taupunkt"
VALUES = (TEMPERATURE, HUMIDITY, DEW_POINT)


def _measurable(room: dict[str, Any]) -> dict[str, Any]:
    if DEW_POINT in room or (TEMPERATURE in room and HUMIDITY in room):
        return room
    raise vol.Invalid(f"{room[NAME]}: Temperatur und Feuchte angeben")


ROOMS_SCHEMA = vol.Schema(
    [
        vol.All(
            {
                vol.Required(NAME): vol.All(str, vol.Strip, vol.Length(min=1, max=40)),
                vol.Optional(FLOOR): vol.All(str, vol.Strip, vol.Length(max=40)),
                **{vol.Optional(key): cv.entity_id for key in VALUES},
            },
            _measurable,
        )
    ]
)


def clean(rooms: Any) -> list[dict[str, Any]]:
    """Eingabe prüfen; leere Angaben fallen weg."""
    if not isinstance(rooms, list):
        raise vol.Invalid("Erwartet wird eine Liste von Räumen")
    result = ROOMS_SCHEMA(
        [
            {k: v for k, v in room.items() if v not in (None, "")}
            if isinstance(room, dict)
            else room
            for room in rooms
        ]
    )
    seen: set[str] = set()
    for room in result:
        if (key := unique_id(room)) in seen:
            raise vol.Invalid(f"{room[NAME]}: Diesen Namen gibt es schon")
        seen.add(key)
    return result


def unique_id(room: dict[str, Any]) -> str:
    """Kennung des Taupunkt-Sensors."""
    return f"room_{slugify(room[NAME])}_dew_point"


def suggest(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Räume aus den Bereichen von Home Assistant vorschlagen.

    Zuerst zählen die am Bereich hinterlegten Sensoren, sonst ein Gerät, das als
    einziges im Bereich Temperatur und Feuchte misst.
    """
    entities, devices = er.async_get(hass), dr.async_get(hass)
    floors = fr.async_get(hass)
    found: list[tuple[int, str, dict[str, Any]]] = []
    for area in ar.async_get(hass).async_list_areas():
        temperature, humidity = area.temperature_entity_id, area.humidity_entity_id
        if not temperature or not humidity:
            pairs = [
                pair
                for device in dr.async_entries_for_area(devices, area.id)
                if (pair := _climate_pair(entities, device.id))
            ]
            if len(pairs) != 1:
                continue
            temperature, humidity = pairs[0]
        room = {NAME: area.name[:40]}
        floor = floors.async_get_floor(area.floor_id) if area.floor_id else None
        if floor:
            room[FLOOR] = floor.name[:40]
        room |= {TEMPERATURE: temperature, HUMIDITY: humidity}
        # Räume ohne Etage ans Ende
        level = 99 if floor is None else floor.level or 0
        found.append((level, area.name, room))
    return [room for *_, room in sorted(found, key=lambda item: item[:2])]


def _climate_pair(
    registry: er.EntityRegistry, device_id: str
) -> tuple[str, str] | None:
    """Temperatur- und Feuchtesensor eines Geräts, wenn es je genau einen gibt."""
    kinds: dict[str, list[str]] = {"temperature": [], "humidity": []}
    for entry in er.async_entries_for_device(registry, device_id):
        kind = entry.device_class or entry.original_device_class
        if entry.domain == "sensor" and not entry.entity_category and kind in kinds:
            kinds[kind].append(entry.entity_id)
    if any(len(ids) != 1 for ids in kinds.values()):
        return None
    return kinds["temperature"][0], kinds["humidity"][0]


def dew_point(temperature: float, humidity: float) -> float | None:
    """Taupunkt nach der Magnus-Formel."""
    if not 0 < humidity <= 100:
        return None
    value = math.log(humidity / 100) + 17.62 * temperature / (243.12 + temperature)
    return 243.12 * value / (17.62 - value)


@dataclass(frozen=True, slots=True)
class DewState:
    """Lage im ganzen Haus."""

    flow: float | None
    highest: float | None
    room: str | None
    missing: tuple[str, ...]

    @property
    def reserve(self) -> float | None:
        """Abstand des Vorlaufs zum höchsten Taupunkt."""
        if self.flow is None or self.highest is None:
            return None
        return round(self.flow - self.highest, 1)


class Rooms:
    """Liest die Werte aller Räume."""

    def __init__(self, manager: AddonManager, rooms: list[dict[str, Any]]) -> None:
        """Initialisieren."""
        self.manager = manager
        self.rooms = rooms

    @property
    def ready(self) -> bool:
        """Ob Räume und Vorlauf zugeordnet sind."""
        return bool(self.rooms and self.manager.entities[CONF_FLOW])

    @property
    def entity_ids(self) -> set[str]:
        """Alle Sensoren der Räume."""
        return {room[key] for room in self.rooms for key in VALUES if key in room}

    def values(self, room: dict[str, Any]) -> dict[str, float | None]:
        """Messwerte eines Raums.

        Der Taupunkt wird berechnet. Ein eigener Sensor dafür springt nur ein,
        wenn Temperatur oder Feuchte fehlen.
        """
        values = {key: self.manager.value(room.get(key)) for key in VALUES}
        temperature, humidity = values[TEMPERATURE], values[HUMIDITY]
        if temperature is not None and humidity is not None:
            values[DEW_POINT] = dew_point(temperature, humidity)
        return {
            key: value if value is None else round(value, 1)
            for key, value in values.items()
        }

    def reserve(self, room: dict[str, Any]) -> float | None:
        """Abstand des Vorlaufs zum Taupunkt dieses Raums."""
        flow, point = self.manager.number(CONF_FLOW), self.values(room)[DEW_POINT]
        return None if flow is None or point is None else round(flow - point, 1)

    def sensor(self, room: dict[str, Any]) -> str | None:
        """Taupunkt-Sensor, den die Integration für den Raum anlegt."""
        return er.async_get(self.manager.hass).async_get_entity_id(
            "sensor", DOMAIN, unique_id(room)
        )

    def state(self) -> DewState:
        """Höchster Taupunkt und Räume ohne Wert."""
        highest, name, missing = None, None, []
        for room in self.rooms:
            point = self.values(room)[DEW_POINT]
            if point is None:
                missing.append(room[NAME])
            elif highest is None or point > highest:
                highest, name = point, room[NAME]
        return DewState(self.manager.number(CONF_FLOW), highest, name, tuple(missing))

    def snapshot(self) -> dict[str, Any]:
        """Stand für die Karte."""
        state = self.state()
        return {
            "flow": state.flow,
            "flow_entity": self.manager.entities[CONF_FLOW],
            "highest": state.highest,
            "highest_entity": next(
                (self.sensor(r) for r in self.rooms if r[NAME] == state.room), None
            ),
            "room": state.room,
            "reserve": state.reserve,
            "missing": list(state.missing),
            "rooms": [
                {
                    "name": room[NAME],
                    "floor": room.get(FLOOR),
                    "values": self.values(room),
                    "entities": {
                        TEMPERATURE: room.get(TEMPERATURE),
                        HUMIDITY: room.get(HUMIDITY),
                        DEW_POINT: self.sensor(room),
                    },
                }
                for room in self.rooms
            ],
        }
