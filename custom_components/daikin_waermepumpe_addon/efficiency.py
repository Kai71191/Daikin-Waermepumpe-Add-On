"""Arbeitszahl aus Wärme- und Strommenge.

Gezählt wird nur, solange der Verdichter läuft.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .const import (
    CONF_COMPRESSOR,
    CONF_ELECTRIC,
    CONF_OPERATION,
    CONF_THERMAL,
    EFFICIENCY,
)

if TYPE_CHECKING:
    from .manager import AddonManager

HEAT, WATER, COOL, OTHER, IDLE = "heat", "water", "cool", "other", "idle"
TOTAL = "total"
KINDS = (TOTAL, HEAT, WATER, COOL)
PERIODS = ("day", "month", "year")

# Längere Lücken (Neustart, Ausfall) werden nicht hochgerechnet
MAX_GAP = 120
# Zusätzlich wird bei jedem Start und Stopp des Verdichters gesichert
SAVE_EVERY = timedelta(minutes=30)
# Darunter wäre das Verhältnis noch Zufall
MIN_ENERGY = 0.1
MIN_POWER = 100

# Reihenfolge wichtig: „hot water heating“ ist Warmwasser
_WORDS = (
    (WATER, ("water", "wasser", "dhw")),
    (COOL, ("cool", "kühl", "kuehl")),
    # Abtauen entzieht dem Haus Wärme und zählt deshalb zum Heizen
    (HEAT, ("heat", "heiz", "defrost", "abtau")),
)


def classify(state: str | None) -> str:
    """Betriebsart der Wärmepumpe einordnen, deutsch oder englisch."""
    text = (state or "").casefold()
    for kind, words in _WORDS:
        if any(word in text for word in words):
            return kind
    return OTHER


def _empty(key: str) -> dict[str, Any]:
    return {"key": key, **{k: [0.0, 0.0] for k in (HEAT, WATER, COOL, OTHER)}}


class EfficiencyMeter:
    """Summiert Wärme und Strom je Tag, Monat und Jahr in kWh."""

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        self.manager = manager
        self.periods: dict[str, dict[str, Any]] = {}
        self.previous: dict[str, dict[str, Any]] = {}
        # Seit dem letzten Aufruf gültige Werte: Art, Wärme, Strom in Watt
        self._held: tuple[str, float, float] | None = None
        self._last: datetime | None = None
        self._saved: datetime | None = None
        self._dirty = False
        # Wärme und Strom seit der letzten Anzeige der aktuellen Leistungszahl
        self._recent = [0.0, 0.0]
        self.current: float | None = None

    def load(self, data: dict[str, Any]) -> None:
        """Gespeicherten Stand übernehmen."""
        self.periods = data.get("periods") or {}
        self.previous = data.get("previous") or {}
        self._roll(dt_util.utcnow())

    @callback
    def data(self) -> dict[str, Any]:
        """Stand zum Speichern."""
        return {"periods": self.periods, "previous": self.previous}

    def snapshot(self, now: datetime) -> dict[str, Any]:
        """Angezeigter Stand."""
        return {
            "kind": self.kind,
        }

    @callback
    def settings_changed(self, changes: dict[str, Any]) -> None:
        """Nichts vorzubereiten."""

    # ---------------------------------------------------------------- Zählen

    @callback
    def sample(self, now: datetime) -> None:
        """Zeit seit dem letzten Aufruf mit den bisherigen Werten verbuchen."""
        if self._held and self._last:
            seconds = (now - self._last).total_seconds()
            if 0 < seconds <= MAX_GAP:
                kind, thermal, electric = self._held
                if kind != IDLE:
                    self._add(kind, thermal * seconds, electric * seconds)
        self._last = now
        self._held = self._read()
        self._roll(now)

    def _add(self, kind: str, thermal: float, electric: float) -> None:
        """Wattsekunden verbuchen."""
        for bucket in self.periods.values():
            bucket[kind][0] += thermal / 3_600_000
            bucket[kind][1] += electric / 3_600_000
        self._recent[0] += thermal
        self._recent[1] += electric
        self._dirty = True

    def _read(self) -> tuple[str, float, float] | None:
        manager = self.manager
        thermal = manager.number(CONF_THERMAL)
        electric = manager.number(CONF_ELECTRIC)
        running = manager.switch_state(CONF_COMPRESSOR)
        if (
            not manager.settings[EFFICIENCY]["enabled"]
            or electric is None
            or running is None
        ):
            return None
        electric = max(electric, 0)
        if not running:
            return IDLE, 0, 0
        if thermal is None:
            return None
        kind = classify(manager.state(CONF_OPERATION))
        # Beim Kühlen ist die Leistung negativ, gemeint ist die Kälte
        return kind, abs(thermal) if kind == COOL else thermal, electric

    @callback
    def _roll(self, now: datetime) -> None:
        """Mit einem neuen Tag, Monat oder Jahr neu beginnen."""
        day = dt_util.as_local(now).date().isoformat()
        for period, key in zip(PERIODS, (day, day[:7], day[:4]), strict=True):
            bucket = self.periods.get(period)
            if bucket is None or bucket["key"] != key:
                if bucket:
                    self.previous[period] = bucket
                self.periods[period] = _empty(key)

    async def async_update(self, now: datetime) -> None:
        """Im Zeittakt zählen und regelmäßig sichern."""
        self.sample(now)
        if self._saved is None:
            self._saved = now
        if self._dirty and now - self._saved >= SAVE_EVERY:
            self._saved, self._dirty = now, False
            self.manager.save()

    # --------------------------------------------------------------- Abfragen

    @property
    def kind(self) -> str | None:
        """Als was gerade gezählt wird."""
        return self._held[0] if self._held else None

    @callback
    def refresh(self) -> None:
        """Aktuelle Leistungszahl neu bilden, gemittelt seit dem letzten Aufruf."""
        thermal, electric = self._recent
        self._recent = [0.0, 0.0]
        self.current = None
        if not self._held or self._held[0] == IDLE:
            return
        if electric <= 0:
            # Direkt nach dem Start gibt es noch keinen Mittelwert
            _, thermal, electric = self._held
            if electric < MIN_POWER:
                return
        self.current = round(max(thermal, 0) / electric, 1)

    def sums(
        self, kind: str, period: str, previous: bool = False
    ) -> tuple[float, float]:
        """Wärme und Strom; gesamt ist alles außer Kühlen."""
        bucket = (self.previous if previous else self.periods).get(period)
        if not bucket:
            return 0.0, 0.0
        kinds = (HEAT, WATER, OTHER) if kind == TOTAL else (kind,)
        return (
            sum(bucket[k][0] for k in kinds),
            sum(bucket[k][1] for k in kinds),
        )

    def factor(self, kind: str, period: str, previous: bool = False) -> float | None:
        """Arbeitszahl."""
        thermal, electric = self.sums(kind, period, previous)
        if electric < MIN_ENERGY:
            return None
        return round(max(thermal, 0) / electric, 2)

    def heat(self, period: str) -> float:
        """Erzeugte Wärme in kWh, ohne Kühlen."""
        return self.sums(TOTAL, period)[0]

    @staticmethod
    def start_of(period: str) -> datetime:
        """Beginn des laufenden Zeitraums."""
        today: date = dt_util.now().date()
        if period != "day":
            today = today.replace(day=1)
        if period == "year":
            today = today.replace(month=1)
        return dt_util.start_of_local_day(today)
