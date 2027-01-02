"""Zeigt, wo die Wärmepumpe im Abtaudiagramm steht, und merkt sich das Abtauen."""

from __future__ import annotations

from bisect import bisect_right
from collections import deque
from collections.abc import Iterable
from datetime import datetime, timedelta
from functools import partial
from statistics import median
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import State, callback
from homeassistant.util import dt as dt_util

from .const import (
    CONF_COMPRESSOR,
    CONF_DEFROST_TA,
    CONF_DEFROST_TB,
    CONF_DEFROST_TE,
    CONF_DEFROSTING,
    CONF_THERMAL,
    DEFROST,
    LOGGER,
    PICTURE,
)

if TYPE_CHECKING:
    from .manager import AddonManager

# Grenzlinien aus dem Servicehandbuch ESIE12-04A (ERLQ004-008CAV3) als
# (Außenluft Ta, Wärmetauscher Tb) in °C
# Darüber wird nicht abgetaut, darunter erst nach Ablauf der Zeitgrenze
UPPER = ((-25.0, -14.0), (-20.0, -11.0), (5.0, -1.0), (10.0, -1.0))
# Darunter wird das Abtauen angefordert
LOWER = ((-25.0, -32.0), (2.5, -10.0), (10.0, -10.0))
# Linker Rand des Diagramms
LEFT = -20.0

# So viele Minuten muss der Verdichter seit dem letzten Abtauen mindestens laufen
MIN_RUN = 25
# Zwischen den Linien wird nach dieser Laufzeit abgetaut
MAX_RUN = 120
# Ohne Kälte wird nach vielen Stunden trotzdem abgetaut, vermutlich um Öl zum
# Verdichter zurückzuholen. Kürzere Laufzeiten gelten als nicht erklärt
LONG_RUN = 480

KEEP = timedelta(days=31)
# Der Wärmetauscher wird beim Abtauen schnell warm. Kommt die Meldung etwas
# später als der Vorgang, zählt deshalb der kälteste Wert kurz davor.
LOOKBACK = timedelta(minutes=3)
# Längere Vorgänge gibt es nicht, dann fehlte die Meldung zum Ende
LONGEST = timedelta(minutes=20)
# Längere Lücken zählen nicht zur Laufzeit
GAP = timedelta(minutes=2)
# Wärmeleistung und Verdampfungstemperatur vor dem Abtauen sind der mittlere
# Wert dieser Zeitspanne
SPAN = timedelta(minutes=10)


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


def cause_of(event: dict[str, Any]) -> str | None:
    """Was das Abtauen nach dem Handbuch ausgelöst hat.

    cold: kalt genug, time: Zeitgrenze erreicht, early: kalt, aber vor der Zeit,
    runtime: nicht kalt, aber nach langer Laufzeit, warm: weder noch. Das
    Handbuch nennt Wärmetauscher oder Verdampfungstemperatur, deshalb zählt die
    kältere der beiden. Kleine Abweichungen der Messwerte sind erlaubt.
    """
    ta, run = event["ta"], event["run"]
    known = [value for value in (event["tb"], event.get("te")) if value is not None]
    if ta is None or run is None or not known:
        return None
    above = min(known) - limit(UPPER, ta)
    if above > 0 and run >= LONG_RUN:
        return "runtime"
    if above > 1:
        return "warm"
    if run >= MIN_RUN - 2:
        if min(known) <= limit(LOWER, ta) + 1:
            return "cold"
        if run >= MAX_RUN - 5:
            return "time"
    return "early"


def interval_of(events: list[dict[str, Any]]) -> int | None:
    """Laufzeit in Minuten, nach der bisher ohne Kälte abgetaut wurde."""
    runs = [event["run"] for event in events if cause_of(event) == "runtime"]
    return round(median(runs)) if len(runs) > 1 else None


def _by_te(event: dict[str, Any], cause: str | None) -> bool:
    """Ob der Auslöser nur mit der Verdampfungstemperatur passt."""
    return cause in ("cold", "time") and cause != cause_of({**event, "te": None})


def _visible(line: tuple[tuple[float, float], ...]) -> list[tuple[float, float]]:
    """Grenzlinie ab dem linken Rand des Diagramms."""
    return [(LEFT, limit(line, LEFT)), *(point for point in line if point[0] > LEFT)]


def _on_time(states: list[State], start: datetime, end: datetime) -> timedelta:
    """Wie lange ein Schalter in dieser Zeit eingeschaltet war."""
    total = timedelta()
    for index, state in enumerate(states):
        if state.state != STATE_ON:
            continue
        until = states[index + 1].last_changed if index + 1 < len(states) else end
        total += max(min(until, end) - max(state.last_changed, start), timedelta())
    return total


def _middle(values: Iterable[float | None], factor: float = 1) -> float | None:
    """Mittlerer Wert, auf eine Stelle gerundet."""
    known = [value for value in values if value is not None]
    return round(median(known) * factor, 1) if known else None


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
        # {"at", "end", "ta", "tb", "te", "run", "heat"}; end ist None, solange
        # abgetaut wird. run sind Minuten, heat kW vor dem Beginn
        self.events: list[dict[str, Any]] = []
        # Verdichterlaufzeit in Sekunden seit dem letzten Abtauen
        self.run = 0.0
        # Letzter bekannter Zustand der Abtaumeldung
        self._last: bool | None = None
        # Aus diesen Entitäten stammen die gemerkten Vorgänge
        self._source: list[str | None] | None = None
        self._recent: deque[tuple[datetime, float | None, float | None]] = deque()
        # Wärmeleistung und Verdampfungstemperatur bei laufendem Verdichter
        self._before: deque[tuple[datetime, float | None, float | None]] = deque()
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
            "te": self.manager.number(CONF_DEFROST_TE),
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
        te = self.manager.number(CONF_DEFROST_TE)
        since = now - timedelta(days=self.settings["days"])
        return {
            "enabled": self.settings["enabled"],
            "ta": ta,
            "tb": tb,
            "te": te,
            "ta_entity": entities[CONF_DEFROST_TA],
            "tb_entity": entities[CONF_DEFROST_TB],
            "te_entity": entities[CONF_DEFROST_TE],
            "defrost_entity": entities[CONF_DEFROSTING],
            "zone": zone_of(ta, tb),
            "te_zone": zone_of(ta, te),
            "active": self.active,
            "running": self.manager.switch_state(CONF_COMPRESSOR),
            "upper": _visible(UPPER),
            "lower": _visible(LOWER),
            "min_run": MIN_RUN,
            "max_run": MAX_RUN,
            "interval": interval_of(self.events),
            "pictures": self.manager.picture.card_data()
            if self.manager.ready(PICTURE)
            else [],
            "upper_limit": None if ta is None else round(limit(UPPER, ta), 1),
            "lower_limit": None if ta is None else round(limit(LOWER, ta), 1),
            "days": self.settings["days"],
            "today": self.today(now),
            # Erst nach einem bekannten Abtauen ist der Anfang der Zählung klar
            "run": int(self.run // 60)
            if self.events and entities[CONF_COMPRESSOR]
            else None,
            "events": [
                {
                    "heat": None,
                    "te": None,
                    **event,
                    "zone": zone_of(event["ta"], event["tb"]),
                    "cause": (cause := cause_of(event)),
                    "by_te": _by_te(event, cause),
                    "picture": self.manager.picture.picture_of(event),
                }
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
            self._before.clear()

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
        self._measure(now)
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
                    "run": int(self.run // 60)
                    if self.events and self.manager.entities[CONF_COMPRESSOR]
                    else None,
                    "heat": _middle((heat for _, heat, _ in self._before), 1 / 1000),
                    "te": _middle(te for *_, te in self._before),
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

    @callback
    def _measure(self, now: datetime) -> None:
        """Wärmeleistung und Verdampfungstemperatur merken."""
        if self._ran_at and not self.active:
            number = self.manager.number
            self._before.append((now, number(CONF_THERMAL), number(CONF_DEFROST_TE)))
        while self._before and self._before[0][0] < now - SPAN:
            self._before.popleft()

    # ---------------------------------------------------------- Vergangenheit

    async def _async_past(self, now: datetime) -> None:
        """Frühere Vorgänge einmalig aus der Aufzeichnung von Home Assistant holen."""
        entities = self.manager.entities
        source = [
            entities[key]
            for key in (
                CONF_DEFROST_TA,
                CONF_DEFROST_TB,
                CONF_DEFROSTING,
                CONF_COMPRESSOR,
                CONF_THERMAL,
                CONF_DEFROST_TE,
            )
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
            self._merge(found)

    @callback
    def _merge(self, found: list[dict[str, Any]]) -> None:
        """Vorgänge aus der Aufzeichnung übernehmen, ältere behalten."""
        for event in found:
            at = datetime.fromisoformat(event["at"])
            for known in self.events:
                if abs(datetime.fromisoformat(known["at"]) - at) <= LOOKBACK:
                    for key in ("run", "heat", "te"):
                        if event[key] is None:
                            event[key] = known.get(key)
        first = datetime.fromisoformat(found[0]["at"]) - LOOKBACK
        self.events = [
            e for e in self.events if datetime.fromisoformat(e["at"]) < first
        ] + found

    async def _async_recorded(
        self, source: list[str | None], now: datetime
    ) -> list[dict[str, Any]]:
        # Erst hier, weil die Aufzeichnung in Home Assistant abschaltbar ist
        from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415

        hass = self.manager.hass
        ta_id, tb_id, flag, compressor, thermal, te_id = source

        async def states(
            start: datetime, end: datetime, *ids: str | None
        ) -> dict[str, list[State]]:
            return await get_instance(hass).async_add_executor_job(
                partial(
                    history.get_significant_states,
                    hass,
                    start,
                    end,
                    [eid for eid in ids if eid],
                    significant_changes_only=False,
                    no_attributes=True,
                )
            )

        # Ohne Zustand ist die Einheit unbekannt, dann bleibt die Leistung leer
        if thermal and hass.states.get(thermal) is None:
            thermal = None
        factor = 1 if self.manager.unit(thermal) == "kW" else 1 / 1000
        past = await states(now - KEEP, now, flag, compressor)
        running = past.get(compressor or "", [])
        found: list[dict[str, Any]] = []
        ended: datetime | None = None
        before = None
        for state in past.get(flag or "", []):
            if state.state not in (STATE_ON, STATE_OFF) or state.state == before:
                continue
            at = state.last_changed
            if state.state == STATE_OFF:
                if found and found[-1]["end"] is None:
                    found[-1]["end"] = at.isoformat()
                if before == STATE_ON:
                    ended = at
            elif before == STATE_OFF:
                near = await states(at - LOOKBACK, at, ta_id, tb_id)
                outside = [_number(s) for s in near.get(ta_id or "", [])]
                ta = next((v for v in reversed(outside) if v is not None), None)
                ta, tb = coldest((ta, _number(s)) for s in near.get(tb_id or "", []))
                wanted = [eid for eid in (thermal, te_id) if eid]
                shortly = await states(at - SPAN, at, *wanted) if wanted else {}
                heat, te = (
                    [_number(s) for s in shortly.get(eid or "", [])]
                    for eid in (thermal, te_id)
                )
                found.append(
                    {
                        "at": at.isoformat(),
                        "end": None,
                        "ta": ta,
                        "tb": tb,
                        "run": int(_on_time(running, ended, at).total_seconds() // 60)
                        if ended and compressor
                        else None,
                        "heat": _middle(heat, factor),
                        "te": _middle(te),
                    }
                )
            before = state.state
        if ended and before == STATE_OFF:
            self.run = _on_time(running, ended, now).total_seconds()
        return found
