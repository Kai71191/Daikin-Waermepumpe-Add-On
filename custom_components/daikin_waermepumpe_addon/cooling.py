"""An heißen Tagen kühlen und vor Kondenswasser schützen.

Gestartet wird höchstens einmal am Tag. Wer danach von Hand einen anderen Modus
wählt, wird nicht überstimmt. Der Taupunktwächter gilt immer, wenn gekühlt wird,
auch wenn jemand das Kühlen von Hand eingeschaltet hat.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .const import CONF_DAY_TEMP, CONF_MODE, COOLING
from .schedule import local_time

if TYPE_CHECKING:
    from .manager import AddonManager

# Die Namen der Modi hängen von der Sprache der Wärmepumpen-Software ab
MODE_COOLING = "cooling"
_ALIASES = {
    MODE_COOLING: ("cooling", "kühlen"),
    "standby": ("standby", "bereitschaft"),
}

# So lange muss die Reserve zu klein sein. Unter 0 K wird sofort gestoppt.
LOW_FOR = timedelta(minutes=3)
# So lange darf der Taupunkt unbekannt sein
UNKNOWN_FOR = timedelta(minutes=10)
# So lange darf die Rückmeldung nach einem Stopp dauern
SETTLE = timedelta(minutes=1)
# Frühestens danach wird wieder gekühlt
HALT_FOR = timedelta(minutes=30)


def _text(value: float | None) -> str:
    return "unbekannt" if value is None else f"{value:.1f} °C".replace(".", ",")


def _at(halt: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(halt["at"])


class CoolingControl:
    """Stellt den Betriebsmodus auf Kühlen und am Ende wieder zurück."""

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        self.manager = manager
        self.code = "outside"
        # Tag, an dem zuletzt gestartet wurde
        self._day: str | None = None
        # Von der Integration gestartet und noch nicht beendet
        self.own = False
        # Zuletzt innerhalb der Kühlzeit: Das Ende steht noch aus
        self._open = False
        # Vom Taupunktwächter gestoppt: {"code", "at", "flow"}
        self.halt: dict[str, Any] | None = None
        self._low_since: datetime | None = None
        self._unknown_since: datetime | None = None

    def load(self, data: dict[str, Any]) -> None:
        """Gespeicherten Stand übernehmen."""
        self._day = data.get("day")
        self.own = data.get("own", False)
        self._open = data.get("open", False)
        self.halt = data.get("halt")

    @callback
    def data(self) -> dict[str, Any]:
        """Stand zum Speichern."""
        return {
            "day": self._day,
            "own": self.own,
            "open": self._open,
            "halt": self.halt,
        }

    def snapshot(self, now: datetime) -> dict[str, Any]:
        """Angezeigter Stand."""
        return {
            "code": self.code,
            "options": self.options,
            "temperature": self.manager.number(CONF_DAY_TEMP),
            "halt": self.halt,
        }

    @property
    def settings(self) -> dict[str, Any]:
        """Einstellungen."""
        return self.manager.settings[COOLING]

    @property
    def guarded(self) -> bool:
        """Ob der Taupunktwächter arbeitet."""
        return self.settings["guard"] and self.manager.rooms.ready

    @property
    def active(self) -> bool:
        """Ob die Wärmepumpe im Modus Kühlen ist."""
        return self._cools(self.manager.state(CONF_MODE))

    @callback
    def settings_changed(self, changes: dict[str, Any]) -> None:
        """Ohne Wächter gibt es keinen Stopp mehr."""
        if changes.get("guard") is False:
            self.halt = None

    # ------------------------------------------------------------------ Modi

    @property
    def options(self) -> list[str]:
        """Modi, die die Wärmepumpe anbietet."""
        eid = self.manager.entities[CONF_MODE]
        state = self.manager.hass.states.get(eid) if eid else None
        return list(state.attributes.get("options") or []) if state else []

    def option(self, wanted: str) -> str:
        """Passender Modus der Wärmepumpe."""
        options = self.options
        if wanted in options:
            return wanted
        names = _ALIASES.get(wanted.casefold(), (wanted.casefold(),))
        return next((o for o in options if o.casefold() in names), wanted)

    @property
    def after(self) -> str:
        """Modus nach dem Kühlen."""
        return self.option(self.settings["after"])

    @staticmethod
    def _cools(mode: str | None) -> bool:
        return (mode or "").casefold() in _ALIASES[MODE_COOLING]

    async def _async_select(self, option: str) -> bool:
        return await self.manager.async_call(
            CONF_MODE, "select_option", {"option": option}
        )

    # --------------------------------------------------------------- Prüfung

    async def async_update(self, now: datetime) -> None:
        """Taupunkt prüfen, zur Kühlzeit starten, danach zurückstellen."""
        settings = self.settings
        mode = self.manager.state(CONF_MODE)
        known = mode not in (None, STATE_UNAVAILABLE, STATE_UNKNOWN)
        cools = self._cools(mode)
        day = dt_util.as_local(now).date()
        zone = dt_util.get_default_time_zone()
        inside = (
            local_time(day, settings["from"], zone)
            <= now
            < local_time(day, settings["to"], zone)
        )
        if cools and self.halt and now - _at(self.halt) < SETTLE:
            # Der Stopp ist geschickt, die Wärmepumpe meldet ihn gleich zurück
            return
        risk = self._risk(now)
        if known and cools and risk:
            await self._async_halt(risk, now, settings["enabled"] and inside)
            return
        if not settings["enabled"]:
            self.code = "disabled"
            self.halt = None
            await self.async_release()
            return
        if not known:
            self.code = "unavailable"
            return
        if not inside:
            self.code = "outside"
            self.halt = None
            if self._open and (not cools or await self._async_select(self.after)):
                self._open = self.own = False
                self.manager.save()
            return
        if not self._open:
            self._open = True
            self.manager.save()
        if cools:
            self.code = "cooling"
            self.halt = None
        elif self.halt and mode == self.after:
            if self._clear(now):
                await self._async_start(day.isoformat())
            else:
                self.code = self.halt["code"]
        elif self._day == day.isoformat():
            self.code = "manual"
            self.halt = None
        elif (temperature := self.manager.number(CONF_DAY_TEMP)) is None:
            self.code = "sensor"
        elif temperature <= settings["above"]:
            self.code = "cool"
        elif self.guarded and (reserve := self.manager.rooms.state().reserve) is None:
            self.code = "unknown"
        elif self.guarded and reserve < settings["reserve_start"]:
            self.code = "dew"
        else:
            await self._async_start(day.isoformat())

    async def _async_start(self, day: str) -> None:
        if not await self._async_select(self.option(MODE_COOLING)):
            self.code = "failed"
            return
        self.code = "cooling"
        self._day = day
        self.own = True
        self.halt = None
        self.manager.save()

    async def async_release(self) -> None:
        """Selbst gestartetes Kühlen beenden, sonst nichts anfassen."""
        if self.own and self._cools(self.manager.state(CONF_MODE)):
            if not await self._async_select(self.after):
                return
        if self.own or self._open:
            self.own = self._open = False
            self.manager.save()

    # ------------------------------------------------------- Taupunktwächter

    def _risk(self, now: datetime) -> str | None:
        """Grund, das Kühlen zu stoppen."""
        if not self.guarded:
            self._low_since = self._unknown_since = None
            return None
        reserve = self.manager.rooms.state().reserve
        if reserve is None:
            self._low_since = None
            self._unknown_since = self._unknown_since or now
            return "unknown" if now - self._unknown_since >= UNKNOWN_FOR else None
        self._unknown_since = None
        if reserve >= self.settings["reserve_stop"]:
            self._low_since = None
            return None
        self._low_since = self._low_since or now
        if reserve < 0 or now - self._low_since >= LOW_FOR:
            return "dew"
        return None

    def _clear(self, now: datetime) -> bool:
        """Ob nach einem Stopp wieder gekühlt werden darf.

        Der stehende Vorlauf wird von selbst wärmer und sagt nichts aus.
        Verglichen wird deshalb mit dem Vorlauf beim Stopp.
        """
        assert self.halt is not None
        if now - _at(self.halt) < HALT_FOR:
            return False
        if not self.guarded:
            return True
        state = self.manager.rooms.state()
        if state.reserve is None or state.highest is None:
            return False
        flow = self.halt["flow"]
        return (
            flow is None
            or round(flow - state.highest, 1) >= self.settings["reserve_start"]
        )

    async def _async_halt(self, code: str, now: datetime, again: bool) -> None:
        state = self.manager.rooms.state()
        if not await self._async_select(self.after):
            self.code = "failed"
            return
        self.code = code
        self.own = False
        self._low_since = None
        self.halt = {"code": code, "at": now.isoformat(), "flow": state.flow}
        self.manager.save()
        if not self.settings["notify"]:
            return
        if code == "dew":
            title = "Kühlen gestoppt: Kondensationsgefahr"
            text = (
                f"Vorlauf {_text(state.flow)}, "
                f"Taupunkt {_text(state.highest)} ({state.room})."
            )
            if again and state.flow is not None:
                limit = state.flow - self.settings["reserve_start"]
                text += f" Es geht weiter, wenn der Taupunkt auf {_text(limit)} sinkt."
        else:
            title = "Kühlen gestoppt: Taupunkt unbekannt"
            text = "Vorlauf oder Raumsensoren liefern seit 10 Minuten keine Werte."
        await self.manager.async_notify(title, text)
