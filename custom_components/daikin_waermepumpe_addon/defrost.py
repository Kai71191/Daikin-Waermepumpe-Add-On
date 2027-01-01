"""Zeigt, wo die Wärmepumpe im Abtaudiagramm steht, und merkt sich das Abtauen."""

from __future__ import annotations

from bisect import bisect_right
from collections import deque
from collections.abc import Iterable
from datetime import datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import State, callback
from homeassistant.util import dt as dt_util

from .const import (
    CONF_COMPRESSOR,
    CONF_DEFROST_TA,
    CONF_DEFROST_TB,
    CONF_DEFROSTING,
    DEFROST,
    LOGGER,
)

if TYPE_CHECKING:
    from .manager import AddonManager

# Grenzlinien als (Außenluft Ta, Wärmetauscher Tb) in °C
# Darüber wird nicht abgetaut, darunter erst nach Ablauf der zwei Stunden
UPPER = ((-20.0, -11.0), (5.0, -1.0), (10.0, -1.0))
# Darunter wird sofort abgetaut
LOWER = ((-20.0, -28.0), (2.5, -10.0), (10.0, -10.0))

KEEP = timedelta(days=31)
# Der Wärmetauscher wird beim Abtauen schnell warm. Kommt die Meldung etwas
# später als der Vorgang, zählt deshalb der kälteste Wert kurz davor.
LOOKBACK = timedelta(minutes=3)
# Längere Vorgänge gibt es nicht, dann fehlte die Meldung zum Ende
LONGEST = timedelta(hours=1)
# Längere Lücken zählen nicht zur Laufzeit
GAP = timedelta(minutes=2)


def limit(line: tuple[tuple[float, float], ...], ta: float) -> float:
    """Grenztemperatur bei dieser Außenluft, außerhalb gilt der Randwert."""
    index = bisect_right([x for x, _ in line], ta)
    if index == 0:
        return line[0][1]
    if index == len(line):
        return line[-1][1]
    (x0, y0), (x1, y1) = line[index - 1], line[index]
    return y0 + (y1 - y0) * (ta - x0) / (x1 - x0)


def zone_of(ta: float | None, tb: float | None) -> str | None:
    """Bereich im Diagramm: free, timed oder now."""
    if ta is None or tb is None:
        return None
    if tb > limit(UPPER, ta):
        return "free"
    return "timed" if tb > limit(LOWER, ta) else "now"


def coldest(
    points: Iterable[tuple[float | None, float | None]],
) -> tuple[float | None, float | None]:
    """Messpunkt mit dem kältesten Wärmetauscher."""
    known = [(ta, tb) for ta, tb in points if ta is not None and tb is not None]
    return min(known, key=lambda point: point[1], default=(None, None))


def _number(state: State) -> float | None:
    try:
        return float(state.state)
    except ValueError:
        return None


class DefrostWatch:
    """Beobachtet Außenluft, Wärmetauscher und Abtauvorgänge."""

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        self.manager = manager
        # {"at", "end", "ta", "tb", "run"}; end ist None, solange abgetaut wird
        self.events: list[dict[str, Any]] = []
        # Verdichterlaufzeit in Sekunden seit dem letzten Abtauen
        self.run = 0.0
        # Letzter bekannter Zustand der Abtaumeldung
        self._last: bool | None = None
        # Aus diesen Entitäten stammen die gemerkten Vorgänge
        self._source: list[str | None] | None = None
        self._recent: deque[tuple[datetime, float | None, float | None]] = deque()
        self._ran_at: datetime | None = None

    def load(self, data: dict[str, Any]) -> None:
        """Gespeicherten Stand übernehmen."""
        self.events = list(data.get("events") or [])
        self.run = data.get("run") or 0.0
        self._last = data.get("last")
        self._source = data.get("source")

    @callback
    def data(self) -> dict[str, Any]:
        """Stand zum Speichern."""
        return {
            "events": self.events,
            "run": round(self.run),
            "last": self._last,
            "source": self._source,
        }

    @property
    def settings(self) -> dict[str, Any]:
        """Einstellungen."""
        return self.manager.settings[DEFROST]

    @property
    def active(self) -> bool:
        """Ob gerade abgetaut wird."""
        return self.manager.switch_state(CONF_DEFROSTING) is True

    @property
    def position(self) -> tuple[float | None, float | None]:
        """Außenluft und Wärmetauscher."""
        return (
            self.manager.number(CONF_DEFROST_TA),
            self.manager.number(CONF_DEFROST_TB),
        )

    @property
    def status(self) -> str | None:
        """Bereich im Diagramm oder laufendes Abtauen."""
        if not self.settings["enabled"]:
            return None
        return "active" if self.active else zone_of(*self.position)

    @property
    def last(self) -> dict[str, Any] | None:
        """Jüngster Vorgang."""
        return self.events[-1] if self.events else None

    def today(self, now: datetime) -> int:
        """Vorgänge seit Mitternacht."""
        midnight = dt_util.start_of_local_day(dt_util.as_local(now))
        return sum(datetime.fromisoformat(e["at"]) >= midnight for e in self.events)

    def snapshot(self, now: datetime) -> dict[str, Any]:
        """Angezeigter Stand."""
        return {
            "position": self.position,
            "status": self.status,
            "running": self.manager.switch_state(CONF_COMPRESSOR),
            "run": int(self.run // 60),
            "today": self.today(now),
            "events": [dict(event) for event in self.events],
        }

    def card_data(self, now: datetime) -> dict[str, Any]:
        """Alles für die Abtaukarte."""
        entities = self.manager.entities
        ta, tb = self.position
        since = now - timedelta(days=self.settings["days"])
        return {
            "enabled": self.settings["enabled"],
            "ta": ta,
            "tb": tb,
            "ta_entity": entities[CONF_DEFROST_TA],
            "tb_entity": entities[CONF_DEFROST_TB],
            "defrost_entity": entities[CONF_DEFROSTING],
            "zone": zone_of(ta, tb),
            "active": self.active,
            "running": self.manager.switch_state(CONF_COMPRESSOR),
            "upper": UPPER,
            "lower": LOWER,
            "upper_limit": None if ta is None else round(limit(UPPER, ta), 1),
            "lower_limit": None if ta is None else round(limit(LOWER, ta), 1),
            "days": self.settings["days"],
            "today": self.today(now),
            # Erst nach einem bekannten Abtauen ist der Anfang der Zählung klar
            "run": int(self.run // 60)
            if self.events and entities[CONF_COMPRESSOR]
            else None,
            "events": [
                {**event, "zone": zone_of(event["ta"], event["tb"])}
                for event in self.events
                if datetime.fromisoformat(event["at"]) >= since
            ],
        }

    @callback
    def settings_changed(self, changes: dict[str, Any]) -> None:
        """Nach einer Pause nicht mit dem alten Zustand weitermachen."""
        if "enabled" in changes:
            self._close(dt_util.utcnow())
            self._last = self._ran_at = None
            self._recent.clear()

    # --------------------------------------------------------------- Prüfung

    async def async_update(self, now: datetime) -> None:
        """Messpunkt merken und Abtauvorgänge erkennen."""
        if not self.settings["enabled"]:
            return
        if self.manager.entities[CONF_DEFROSTING]:
            await self._async_past(now)
        self._count_run(now)
        self._recent.append((now, *self.position))
        while self._recent[0][0] < now - LOOKBACK:
            self._recent.popleft()
        active = self.manager.switch_state(CONF_DEFROSTING)
        if active is None or active is self._last:
            return
        before, self._last = self._last, active
        if active and before is False:
            # Direkt nach einem Neustart ist der Anfang schon verpasst
            started = len(self._recent) > 1
            ta, tb = coldest((ta, tb) for _, ta, tb in self._recent if started)
            self._add(
                {
                    "at": now.isoformat(),
                    "end": None,
                    "ta": ta,
                    "tb": tb,
                    "run": int(self.run // 60) if self.events else None,
                }
            )
        elif not active:
            self._close(now)
            if before:
                self.run = 0.0
        self.manager.save()

    @callback
    def _close(self, now: datetime) -> None:
        """Ende des laufenden Vorgangs eintragen."""
        event = self.last
        if not event or event["end"] is not None:
            return
        if now - datetime.fromisoformat(event["at"]) <= LONGEST:
            event["end"] = now.isoformat()

    @callback
    def _add(self, event: dict[str, Any]) -> None:
        oldest = datetime.fromisoformat(event["at"]) - KEEP
        self.events = [
            e for e in self.events if datetime.fromisoformat(e["at"]) > oldest
        ]
        self.events.append(event)

    @callback
    def _count_run(self, now: datetime) -> None:
        """Verdichterlaufzeit weiterzählen."""
        if self._ran_at and now - self._ran_at <= GAP:
            self.run += (now - self._ran_at).total_seconds()
        running = self.manager.switch_state(CONF_COMPRESSOR)
        self._ran_at = now if running else None

    # ---------------------------------------------------------- Vergangenheit

    async def _async_past(self, now: datetime) -> None:
        """Frühere Vorgänge einmalig aus der Aufzeichnung von Home Assistant holen."""
        entities = self.manager.entities
        source = [
            entities[key] for key in (CONF_DEFROST_TA, CONF_DEFROST_TB, CONF_DEFROSTING)
        ]
        if source == self._source:
            return
        self._source = source
        self.manager.save()
        if "recorder" not in self.manager.hass.config.components:
            return
        try:
            found = await self._async_recorded(source, now)
        except Exception as err:  # noqa: BLE001
            # Die Anzeige funktioniert auch ohne die Vergangenheit
            LOGGER.warning("Frühere Abtauvorgänge nicht lesbar: %s", err)
            return
        if found:
            self.events = [e for e in self.events if e["at"] < found[0]["at"]] + found

    async def _async_recorded(
        self, source: list[str | None], now: datetime
    ) -> list[dict[str, Any]]:
        # Erst hier, weil die Aufzeichnung in Home Assistant abschaltbar ist
        from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415

        hass = self.manager.hass
        ta_id, tb_id, flag = source

        async def states(
            start: datetime, end: datetime, *ids: str | None
        ) -> dict[str, list[State]]:
            return await get_instance(hass).async_add_executor_job(
                partial(
                    history.get_significant_states,
                    hass,
                    start,
                    end,
                    list(ids),
                    significant_changes_only=False,
                    no_attributes=True,
                )
            )

        found: list[dict[str, Any]] = []
        before = None
        for state in (await states(now - KEEP, now, flag)).get(flag or "", []):
            if state.state not in (STATE_ON, STATE_OFF) or state.state == before:
                continue
            at = state.last_changed
            if state.state == STATE_OFF:
                if found and found[-1]["end"] is None:
                    found[-1]["end"] = at.isoformat()
            elif before == STATE_OFF:
                past = await states(at - LOOKBACK, at, ta_id, tb_id)
                outside = [_number(s) for s in past.get(ta_id or "", [])]
                ta = next((v for v in reversed(outside) if v is not None), None)
                ta, tb = coldest((ta, _number(s)) for s in past.get(tb_id or "", []))
                found.append(
                    {
                        "at": at.isoformat(),
                        "end": None,
                        "ta": ta,
                        "tb": tb,
                        "run": None,
                    }
                )
            before = state.state
        return found
