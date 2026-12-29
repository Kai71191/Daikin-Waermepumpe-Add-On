"""Räume mit Temperatur, Feuchte und Taupunkt."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.helpers import config_validation as cv

from .const import CONF_FLOW

if TYPE_CHECKING:
    from .manager import AddonManager

NAME, FLOOR = "name", "etage"
TEMPERATURE, HUMIDITY, DEW_POINT = "temperatur", "feuchte", "taupunkt"
VALUES = (TEMPERATURE, HUMIDITY, DEW_POINT)


def _measurable(room: dict[str, Any]) -> dict[str, Any]:
    if DEW_POINT in room or (TEMPERATURE in room and HUMIDITY in room):
        return room
    raise vol.Invalid(f"{room[NAME]}: Taupunkt oder Temperatur und Feuchte angeben")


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
    return ROOMS_SCHEMA(
        [
            {k: v for k, v in room.items() if v not in (None, "")}
            if isinstance(room, dict)
            else room
            for room in rooms
        ]
    )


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

    def _values(self, room: dict[str, Any]) -> dict[str, float | None]:
        values = {key: self.manager.value(room.get(key)) for key in VALUES}
        temperature, humidity = values[TEMPERATURE], values[HUMIDITY]
        if DEW_POINT not in room and temperature is not None and humidity is not None:
            values[DEW_POINT] = dew_point(temperature, humidity)
        return {
            key: value if value is None else round(value, 1)
            for key, value in values.items()
        }

    def state(self) -> DewState:
        """Höchster Taupunkt und Räume ohne Wert."""
        highest, name, missing = None, None, []
        for room in self.rooms:
            point = self._values(room)[DEW_POINT]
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
                (r.get(DEW_POINT) for r in self.rooms if r[NAME] == state.room), None
            ),
            "room": state.room,
            "reserve": state.reserve,
            "missing": list(state.missing),
            "rooms": [
                {
                    "name": room[NAME],
                    "floor": room.get(FLOOR),
                    "values": self._values(room),
                    "entities": {key: room.get(key) for key in VALUES},
                }
                for room in self.rooms
            ],
        }
