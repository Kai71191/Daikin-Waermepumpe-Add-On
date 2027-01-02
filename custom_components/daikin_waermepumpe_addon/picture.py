"""Bild beim Abtauen: aufnehmen, in einem Ringspeicher ablegen und verschicken."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import io
from pathlib import Path
import re
import shutil
from typing import TYPE_CHECKING, Any

from aiohttp import web

from homeassistant.components.camera import async_get_image
from homeassistant.components.http import KEY_HASS, HomeAssistantView
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import (
    CONF_CAMERA,
    CONF_CAMERA_PRESET,
    CONF_DEFROSTING,
    CONF_PICTURE_NOTIFY,
    DOMAIN,
    LOGGER,
    PICTURE,
)
from .defrost import cause_of
from .notifier import async_notify

if TYPE_CHECKING:
    from .manager import AddonManager

URL = f"/api/{DOMAIN}/abtaubild"
# Zeitpunkt in UTC, damit die Namen in der Reihenfolge der Aufnahme stehen
NAME = re.compile(r"(\d{8}T\d{6}Z)(_test)?\.(jpg|png|webp)")
TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
TIMEOUT = 15
# Kommt kein Bild, folgt nach dieser Pause in Sekunden ein zweiter Versuch
RETRY = 2
# So lange nach dem Beginn gehört ein Bild noch zum Abtauvorgang
BELONGS = timedelta(minutes=3)
SMALL = (320, 320)
CAUSES = {
    "cold": "Temperatur",
    "time": "Zeitgrenze",
    "runtime": "Ölrückführung (vermutet)",
    "early": "zu früh laut Handbuch",
    "warm": "zu warm laut Handbuch",
}


def folder_of(hass: HomeAssistant) -> Path:
    """Ablage der Bilder, absichtlich nicht im öffentlichen Ordner „www“."""
    return Path(hass.config.path(DOMAIN, "abtaubilder"))


def taken_at(name: str) -> datetime:
    """Zeitpunkt der Aufnahme."""
    return datetime.strptime(name[:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)


def _stored(folder: Path) -> list[str]:
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir() if NAME.fullmatch(p.name))


def _prune(folder: Path, keep: int) -> list[str]:
    """Die ältesten Bilder löschen, bis die Anzahl stimmt."""
    names = _stored(folder)
    for name in names[:-keep]:
        (folder / name).unlink(missing_ok=True)
    return names[-keep:]


def _store(folder: Path, name: str, content: bytes, keep: int) -> list[str]:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(content)
    return _prune(folder, keep)


def _read(path: Path, small: bool) -> bytes:
    content = path.read_bytes()
    if not small:
        return content
    from PIL import Image  # noqa: PLC0415

    with Image.open(io.BytesIO(content)) as image:
        image.thumbnail(SMALL)
        out = io.BytesIO()
        image.convert("RGB").save(out, "JPEG", quality=80)
    return out.getvalue()


def remove_all(folder: Path) -> None:
    """Alle Bilder löschen, wenn die Integration gelöscht wird."""
    shutil.rmtree(folder, ignore_errors=True)
    if folder.parent.is_dir() and not any(folder.parent.iterdir()):
        folder.parent.rmdir()


class PictureTaker:
    """Nimmt zu Beginn jedes Abtauens ein Bild auf."""

    def __init__(self, manager: AddonManager) -> None:
        """Initialisieren."""
        self.manager = manager
        # Dateinamen, das älteste Bild zuerst
        self.files: list[str] = []
        # Letzter bekannter Zustand der Abtaumeldung
        self._last: bool | None = None
        self._lock = asyncio.Lock()
        self._tasks: set[asyncio.Task[None]] = set()

    def load(self, data: dict[str, Any]) -> None:
        """Gespeichert sind nur die Bilder selbst."""

    @callback
    def data(self) -> dict[str, Any]:
        """Stand zum Speichern."""
        return {}

    async def async_prepare(self) -> None:
        """Vorhandene Bilder einlesen."""
        self.files = await self.manager.hass.async_add_executor_job(
            _stored, self.folder
        )

    @property
    def folder(self) -> Path:
        """Ablage der Bilder."""
        return folder_of(self.manager.hass)

    @property
    def settings(self) -> dict[str, Any]:
        """Einstellungen."""
        return self.manager.settings[PICTURE]

    def snapshot(self, now: datetime) -> dict[str, Any]:
        """Angezeigter Stand."""
        return {"files": list(self.files)}

    def card_data(self) -> list[dict[str, Any]]:
        """Bilder für die Karte, das neueste zuerst."""
        return [
            {"name": name, "at": taken_at(name).isoformat(), "test": "_test" in name}
            for name in reversed(self.files)
        ]

    def picture_of(self, event: dict[str, Any]) -> str | None:
        """Bild zu einem Abtauvorgang."""
        # Im Dateinamen stehen nur ganze Sekunden
        start = datetime.fromisoformat(event["at"]) - timedelta(seconds=1)
        for name in self.files:
            if "_test" not in name and start <= taken_at(name) <= start + BELONGS:
                return name
        return None

    @property
    def presets(self) -> list[str]:
        """Positionen, die die Kamera anfahren kann."""
        eid = self.manager.entities[CONF_CAMERA_PRESET]
        state = self.manager.hass.states.get(eid) if eid else None
        return list(state.attributes.get("options") or []) if state else []

    @callback
    def settings_changed(self, changes: dict[str, Any]) -> None:
        """Bei weniger Plätzen die ältesten Bilder gleich löschen."""
        if "keep" in changes:
            self._run(self._async_prune(), "aufräumen")

    async def async_update(self, now: datetime) -> None:
        """Beginn des Abtauens erkennen."""
        active = self.manager.switch_state(CONF_DEFROSTING)
        if active is None:
            return
        before, self._last = self._last, active
        # Direkt nach einem Neustart ist der Anfang schon verpasst
        if active and before is False and self.settings["enabled"]:
            self.take()

    @callback
    def take(self, test: bool = False) -> None:
        """Aufnahme starten, ohne die übrigen Prüfungen aufzuhalten."""
        self._run(self._async_take(test), "aufnehmen")

    @callback
    def _run(self, job: Any, name: str) -> None:
        task = self.manager.entry.async_create_background_task(
            self.manager.hass, job, f"{DOMAIN} Abtaubild {name}"
        )
        if not task.done():
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def async_stop(self) -> None:
        """Laufende Aufnahme abbrechen; die Kamera fährt dabei zurück."""
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _async_prune(self) -> None:
        async with self._lock:
            self.files = await self.manager.hass.async_add_executor_job(
                _prune, self.folder, self.settings["keep"]
            )
        self.manager.publish()

    # --------------------------------------------------------------- Aufnahme

    async def _async_take(self, test: bool) -> None:
        async with self._lock:
            settings = dict(self.settings)
            event = None if test else self._event()
            image = None
            moved = bool(
                settings["preset_at"] and self.manager.entities[CONF_CAMERA_PRESET]
            )
            try:
                if moved:
                    await self._async_move(settings["preset_at"])
                await self._async_wait(settings["wait"])
                image = await self._async_image()
            finally:
                if moved and settings["preset_after"]:
                    await self._async_move(settings["preset_after"])
            name = await self._async_store(image, test, settings) if image else None
        self.manager.publish()
        if not settings["notify"] and not test:
            return
        title, text = (self._fill(settings[key], event) for key in ("title", "message"))
        if name is None:
            text = f"{text}\nDie Kamera hat kein Bild geliefert."
        await async_notify(
            self.manager.hass,
            self.manager.entry.options.get(CONF_PICTURE_NOTIFY) or self.manager.targets,
            f"Test: {title}" if test else title,
            text,
            image=f"{URL}/{name}" if name else None,
            key="picture",
        )

    def _event(self) -> dict[str, Any] | None:
        """Der Vorgang, der gerade begonnen hat, falls die Diagnose läuft."""
        event = self.manager.defrost.last
        return event if event and event["end"] is None else None

    async def _async_wait(self, seconds: int) -> None:
        await asyncio.sleep(seconds)

    async def _async_move(self, option: str) -> None:
        await self.manager.async_call(
            CONF_CAMERA_PRESET, "select_option", {"option": option}
        )

    async def _async_image(self) -> tuple[str, bytes] | None:
        """Bild der Kamera; ein zweiter Versuch, falls sie noch schwenkt."""
        eid = self.manager.entities[CONF_CAMERA]
        assert eid is not None
        for last in (False, True):
            try:
                image = await async_get_image(self.manager.hass, eid, TIMEOUT)
            except (HomeAssistantError, TimeoutError) as err:
                LOGGER.warning("Kein Bild von %s: %s", eid, err)
            else:
                return TYPES.get(image.content_type, "jpg"), image.content
            if not last:
                await self._async_wait(RETRY)
        return None

    async def _async_store(
        self, image: tuple[str, bytes], test: bool, settings: dict[str, Any]
    ) -> str | None:
        """Im Ringspeicher ablegen, das älteste Bild fällt heraus."""
        ending, content = image
        mark = "_test" if test else ""
        name = f"{dt_util.utcnow():%Y%m%dT%H%M%SZ}{mark}.{ending}"
        try:
            self.files = await self.manager.hass.async_add_executor_job(
                _store, self.folder, name, content, settings["keep"]
            )
        except OSError as err:
            LOGGER.warning("Abtaubild nicht gespeichert: %s", err)
            return None
        return name

    def _fill(self, text: str, event: dict[str, Any] | None) -> str:
        """Platzhalter in Titel und Text ersetzen."""

        def number(value: float | None) -> str:
            return "–" if value is None else f"{value:.1f}".replace(".", ",")

        ta, tb = self.manager.defrost.position
        run = None
        if event:
            ta, tb, run = event["ta"], event["tb"], event["run"]
        values = {
            "ausloeser": CAUSES.get((event and cause_of(event)) or "", "unbekannt"),
            "aussen": number(ta),
            "waermetauscher": number(tb),
            "laufzeit": "–" if run is None else f"{run // 60}:{run % 60:02} h",
            "uhrzeit": dt_util.now().strftime("%H:%M"),
        }
        for key, value in values.items():
            text = text.replace(f"{{{key}}}", value)
        return text


class PictureView(HomeAssistantView):
    """Liefert die Bilder, nur nach Anmeldung."""

    url = f"{URL}/{{name}}"
    name = f"api:{DOMAIN}:abtaubild"

    async def get(self, request: web.Request, name: str) -> web.Response:
        """Ein Bild, auf Wunsch verkleinert."""
        hass = request.app[KEY_HASS]
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        # Nur bekannte Namen, damit niemand andere Dateien abrufen kann
        if not entries or name not in entries[0].runtime_data.picture.files:
            return web.Response(status=404)
        small = "klein" in request.query
        try:
            content = await hass.async_add_executor_job(
                _read, folder_of(hass) / name, small
            )
        except OSError:
            return web.Response(status=404)
        ending = "jpg" if small else name.rsplit(".", 1)[-1]
        kind = next(key for key, value in TYPES.items() if value == ending)
        return web.Response(
            body=content,
            content_type=kind,
            headers={"Cache-Control": "private, max-age=2592000, immutable"},
        )
