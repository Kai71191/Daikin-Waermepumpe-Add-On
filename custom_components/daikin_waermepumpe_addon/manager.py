"""Herzstück: hält die Einstellungen und stößt die einzelnen Bereiche an.

Alle zehn Sekunden und bei jeder wichtigen Zustandsänderung prüft jeder Bereich
seinen Soll-Zustand neu. Verpasste Schaltungen (Neustart, Gerät nicht
erreichbar) werden dadurch von selbst nachgeholt.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from copy import deepcopy
from datetime import datetime, timedelta
import math
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_UNIT_OF_MEASUREMENT,
    EVENT_CORE_CONFIG_UPDATE,
    EVENT_HOMEASSISTANT_STOP,
    STATE_OFF,
    STATE_ON,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_entity_registry_updated_event,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .compressor import CompressorWatch
from .const import (
    COMPRESSOR,
    CONF_COMPRESSOR,
    CONF_CONTACT,
    CONF_ELECTRIC,
    CONF_GRID,
    CONF_HEATER,
    CONF_MODE,
    CONF_NOTIFY,
    CONF_OPERATION,
    CONF_ROOMS,
    CONF_THERMAL,
    CONF_WATER_BUTTON,
    CONF_WATER_TARGET,
    COOLING,
    DEFROST,
    DOMAIN,
    EFFICIENCY,
    ENTITY_KEYS,
    HEATER,
    LOCK,
    LOGGER,
    PICTURE,
    REQUIRED,
    SCHEMAS,
    SIGNAL_UPDATE,
    WATER,
    merged,
    validate,
)
from .cooling import CoolingControl
from .defrost import DefrostWatch
from .efficiency import EfficiencyMeter
from .heater import HeaterControl
from .lock import LockControl
from .notifier import async_notify
from .picture import PictureTaker
from .rooms import Rooms
from .water import WaterControl

SAVE_DELAY = 2
INTERVAL = timedelta(seconds=10)
# Laufend schwankende Werte erscheinen nur in diesem Takt. Das schont die
# Datenbank und damit den Datenträger; geregelt wird weiterhin sofort.
SLOW = timedelta(minutes=1)
SLOWEST = timedelta(minutes=5)

type AddonConfigEntry = ConfigEntry[AddonManager]


class AddonManager:
    """Verwaltet alle Funktionen und die Räume."""

    def __init__(self, hass: HomeAssistant, entry: AddonConfigEntry) -> None:
        """Initialisieren."""
        self.hass = hass
        self.entry = entry
        self.entities: dict[str, str | None] = {
            key: entry.options.get(key) or None for key in ENTITY_KEYS
        }
        self.targets: list[str] = list(entry.options.get(CONF_NOTIFY, []))
        self.settings: dict[str, dict[str, Any]] = merged(None)
        self.heater = HeaterControl(self)
        self.water = WaterControl(self)
        self.compressor = CompressorWatch(self)
        self.lock = LockControl(self)
        self.cooling = CoolingControl(self)
        self.efficiency = EfficiencyMeter(self)
        self.defrost = DefrostWatch(self)
        self.picture = PictureTaker(self)
        self.rooms = Rooms(self, list(entry.options.get(CONF_ROOMS) or []))
        # Der Heizstab zuerst: Das Nachladen richtet sich danach, ob er läuft.
        self._parts = {
            HEATER: self.heater,
            WATER: self.water,
            COMPRESSOR: self.compressor,
            LOCK: self.lock,
            COOLING: self.cooling,
            EFFICIENCY: self.efficiency,
            DEFROST: self.defrost,
            # Nach der Diagnose, damit der neue Vorgang schon bekannt ist
            PICTURE: self.picture,
        }
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN)
        self._busy = asyncio.Lock()
        self._listeners: set[Callable[[], None]] = set()
        self._paced: dict[timedelta, set[Callable[[], None]]] = {
            SLOW: set(),
            SLOWEST: set(),
        }
        self._paced_at: dict[timedelta, datetime] = {}
        self._unsub: list[Callable[[], None]] = []
        self._shown: dict[str, Any] | None = None
        self._started = False
        self._again = False

    # ---------------------------------------------------------------- Aufbau

    def ready(self, area: str) -> bool:
        """Ob alle nötigen Entitäten des Bereichs gewählt sind."""
        return all(self.entities[key] for key in REQUIRED[area])

    async def async_setup(self) -> None:
        """Gespeicherten Stand laden und Überwachung starten."""
        data = await self._store.async_load() or {}
        self.settings = merged(data.get("settings"))
        for area, part in self._parts.items():
            part.load(data.get(area) or {})
        await self.picture.async_prepare()

        chosen = {eid for eid in self.entities.values() if eid}
        chosen |= self.rooms.entity_ids
        if chosen:
            self._unsub += [
                async_track_state_change_event(self.hass, chosen, self._state_changed),
                async_track_entity_registry_updated_event(
                    self.hass, chosen, self._registry_updated
                ),
            ]
        self._unsub += [
            async_track_time_interval(
                self.hass, self._tick, INTERVAL, cancel_on_shutdown=True
            ),
            self.hass.bus.async_listen(EVENT_CORE_CONFIG_UPDATE, self._moved),
            self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self._stopping),
            async_at_started(self.hass, self._on_started),
        ]

    async def async_unload(self) -> None:
        """Überwachung beenden, Heizstab sicher ausschalten, Stand sichern."""
        self._started = False
        for unsub in self._unsub:
            unsub()
        self._unsub.clear()
        await self.picture.async_stop()
        async with self._busy:
            await self.heater.async_release()
            if self.entry.disabled_by:
                await self._async_restore()
            await self._store.async_save(self._data())

    async def async_restore_stored(self) -> None:
        """Nach dem Löschen der Integration aufräumen."""
        data = await self._store.async_load() or {}
        self.heater.load(data.get(HEATER) or {})
        self.compressor.load(data.get(COMPRESSOR) or {})
        self.lock.load(data.get(LOCK) or {})
        self.cooling.load(data.get(COOLING) or {})
        self.settings = merged(data.get("settings"))
        await self._async_restore()

    async def _async_restore(self) -> None:
        """Sperre, Bereitschaft und Kühlen beenden, Soll zurückstellen."""
        if self.entities[CONF_MODE]:
            await self.compressor.async_resume(dt_util.utcnow())
            await self.cooling.async_release()
        if self.entities[CONF_CONTACT]:
            await self.lock.async_release()
        await self.heater.async_restore_target()

    async def _on_started(self, _hass: HomeAssistant) -> None:
        self._started = True
        await self.async_evaluate()
        self.show_paced()

    async def _stopping(self, _event: Event) -> None:
        """Ohne Home Assistant schaltet niemand zurück.

        Deshalb geht der Heizstab aus, und eine Bereitschaft wegen Taktens endet.
        """
        self._started = False
        await self.picture.async_stop()
        async with self._busy:
            await self.heater.async_release()
            if self.entities[CONF_MODE]:
                await self.compressor.async_resume(dt_util.utcnow())
            await self._store.async_save(self._data())

    @callback
    def _data(self) -> dict[str, Any]:
        return {
            "settings": self.settings,
            **{area: part.data() for area, part in self._parts.items()},
        }

    @callback
    def save(self) -> None:
        """Stand verzögert sichern."""
        self._store.async_delay_save(self._data, SAVE_DELAY)

    # ------------------------------------------------------------ Ereignisse

    @callback
    def _tick(self, _now: datetime) -> None:
        self._refresh()

    @callback
    def _refresh(self) -> None:
        # Läuft schon eine Prüfung, genügt danach eine einzige weitere.
        if not self._started or self._again:
            return
        self._again = True
        self.entry.async_create_task(self.hass, self.async_evaluate())

    @callback
    def _moved(self, _event: Event) -> None:
        """Zeitzone geändert."""
        self._refresh()

    @callback
    def _state_changed(self, event: Event) -> None:
        eid = event.data["entity_id"]
        old = event.data["old_state"]
        new = event.data["new_state"]
        before, after = old and old.state, new and new.state
        if before == after:
            return
        now = dt_util.utcnow()
        if eid == self.entities[CONF_COMPRESSOR]:
            self.compressor.changed(after, now)
        if eid == self.entities[CONF_HEATER]:
            self.heater.switched(before, after, now)
        if self.ready(EFFICIENCY) and eid in (
            self.entities[CONF_THERMAL],
            self.entities[CONF_ELECTRIC],
            self.entities[CONF_COMPRESSOR],
            self.entities[CONF_OPERATION],
        ):
            self.efficiency.sample(now)
        if eid in (self.entities[CONF_THERMAL], self.entities[CONF_ELECTRIC]):
            return
        if eid == self.entities[CONF_GRID]:
            # Kommt oft im Sekundentakt: nur merken, geprüft wird im Zeittakt.
            self.heater.mark(now)
            return
        self._refresh()

    @callback
    def _registry_updated(self, event: Event) -> None:
        """Entität wurde umbenannt: Zuordnung mitnehmen."""
        old, new = event.data.get("old_entity_id"), event.data["entity_id"]
        if event.data["action"] != "update" or not old or old == new:
            return
        options = {
            key: new if value == old else value
            for key, value in self.entry.options.items()
        }
        if rooms := options.get(CONF_ROOMS):
            options[CONF_ROOMS] = [
                {key: new if value == old else value for key, value in room.items()}
                for room in rooms
            ]
        self.hass.config_entries.async_update_entry(self.entry, options=options)

    # ------------------------------------------------------------- Prüfungen

    async def async_evaluate(self) -> None:
        """Alle Bereiche nacheinander prüfen und den Stand melden."""
        async with self._busy:
            self._again = False
            if not self._started:
                return
            for area, part in self._parts.items():
                if not self.ready(area):
                    continue
                try:
                    await part.async_update(dt_util.utcnow())
                except Exception:  # noqa: BLE001
                    # Ein Fehler darf die übrigen Bereiche nicht anhalten.
                    LOGGER.exception("Prüfung von %s fehlgeschlagen", area)
        self.publish()
        self.show_paced(dt_util.utcnow())

    @callback
    def publish(self) -> None:
        """Entitäten benachrichtigen, wenn sich etwas änderte."""
        snapshot = self.snapshot()
        if snapshot == self._shown:
            return
        self._shown = snapshot
        async_dispatcher_send(self.hass, SIGNAL_UPDATE, self)
        for listener in list(self._listeners):
            listener()

    @callback
    def show_paced(self, now: datetime | None = None) -> None:
        """Schwankende Werte anzeigen, ohne Zeitangabe sofort alle."""
        for pace, listeners in self._paced.items():
            last = self._paced_at.get(pace)
            if now and last and now - last < pace:
                continue
            self._paced_at[pace] = now or dt_util.utcnow()
            if pace == SLOW:
                self.efficiency.refresh()
            for listener in list(listeners):
                listener()

    @callback
    def async_add_listener(
        self, listener: Callable[[], None], pace: timedelta | None = None
    ) -> Callable[[], None]:
        """Entität bei Änderungen oder nur in einem festen Takt benachrichtigen."""
        listeners = self._paced[pace] if pace else self._listeners
        listeners.add(listener)
        return lambda: listeners.discard(listener)

    def snapshot(self) -> dict[str, Any]:
        """Alles, was die Entitäten anzeigen."""
        now = dt_util.utcnow()
        return {
            "settings": deepcopy(self.settings),
            "rooms": self.rooms.snapshot() if self.rooms.rooms else None,
            **{
                area: part.snapshot(now)
                for area, part in self._parts.items()
                if self.ready(area)
            },
        }

    def room_data(self) -> dict[str, Any]:
        """Räume und Lage für die Karte."""
        cooling, halt = self.settings[COOLING], self.cooling.halt
        return {
            **self.rooms.snapshot(),
            "stop": cooling["reserve_stop"],
            "start": cooling["reserve_start"],
            "guard": self.ready(COOLING) and self.cooling.guarded,
            "cooling": self.ready(COOLING) and self.cooling.active,
            "halted": halt["code"] if halt else None,
        }

    # --------------------------------------------------------------- Zugriff

    def state(self, key: str) -> str | None:
        """Zustand einer zugeordneten Entität."""
        eid = self.entities[key]
        state = self.hass.states.get(eid) if eid else None
        return state.state if state else None

    def switch_state(self, key: str) -> bool | None:
        """Ein, Aus oder unbekannt."""
        return {STATE_ON: True, STATE_OFF: False}.get(self.state(key) or "")

    def number(self, key: str) -> float | None:
        """Zahlenwert einer zugeordneten Entität."""
        return self.value(self.entities[key])

    def value(self, eid: str | None) -> float | None:
        """Zahlenwert; Leistung in kW wird in Watt umgerechnet."""
        state = self.hass.states.get(eid) if eid else None
        if state is None:
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        if not math.isfinite(value):
            return None
        if self.unit(eid) == "kW":
            value *= 1000
        return value

    def unit(self, eid: str | None) -> str | None:
        """Einheit einer Entität."""
        state = self.hass.states.get(eid) if eid else None
        return state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) if state else None

    async def async_call(
        self, key: str, service: str, data: dict[str, Any] | None = None
    ) -> bool:
        """Dienst für eine zugeordnete Entität aufrufen."""
        eid = self.entities[key]
        assert eid is not None
        try:
            await self.hass.services.async_call(
                eid.split(".")[0],
                service,
                {ATTR_ENTITY_ID: eid, **(data or {})},
                blocking=True,
            )
        except (HomeAssistantError, vol.Invalid, TimeoutError) as err:
            LOGGER.warning("%s für %s fehlgeschlagen: %s", service, eid, err)
            return False
        return True

    async def async_switch(self, key: str, on: bool) -> bool:
        """Schalter stellen."""
        return await self.async_call(key, "turn_on" if on else "turn_off")

    async def async_set_mode(self, option: str) -> bool:
        """Betriebsmodus der Wärmepumpe setzen."""
        return await self.async_call(CONF_MODE, "select_option", {"option": option})

    async def async_set_target(self, value: float) -> bool:
        """Warmwasser-Soll der Wärmepumpe setzen."""
        return await self.async_call(CONF_WATER_TARGET, "set_value", {"value": value})

    async def async_press_water(self) -> bool:
        """Warmwasserbereitung der Wärmepumpe starten."""
        eid = self.entities[CONF_WATER_BUTTON] or ""
        return await self.async_call(
            CONF_WATER_BUTTON, "turn_on" if eid.startswith("script.") else "press"
        )

    async def async_notify(self, title: str, message: str) -> None:
        """Meldung an alle gewählten Ziele."""
        await async_notify(self.hass, self.targets, title, message)

    # ----------------------------------------------------------- Bedienung

    async def async_update_settings(self, area: str, changes: dict[str, Any]) -> None:
        """Einstellungen eines Bereichs ändern und sofort anwenden."""
        values = {**self.settings[area], **SCHEMAS[area](changes)}
        validate(area, values)
        self.settings[area] = values
        self._parts[area].settings_changed(changes)
        self.save()
        await self.async_evaluate()
        self.show_paced()
