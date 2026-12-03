"""The local history of finished cleans of one vacuum.

The records are kept in a Home Assistant ``Store`` and filled one request at a
time; the caller decides when a request may be sent.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .const import (
    DOMAIN,
    HISTORY_SAVE_DELAY,
    MAX_RETENTION,
    RECORD_MAX_RETRIES,
    RECORD_RETRY_SECONDS,
    STORAGE_VERSION,
)
from .parsing import CleanRecordDetail, CleanRecordParseError
from .source import CleanDataSource
from .util import short_id

_LOGGER = logging.getLogger(__name__)

# Failed record requests per vacuum: id -> (attempts, time of the last one). Kept
# for the Home Assistant run, so a reload does not reset the retry limit.
FAILURES: HassKey[dict[str, dict[int, tuple[int, float]]]] = HassKey(
    f"{DOMAIN}_record_failures"
)


@dataclass(frozen=True)
class HistoryEntry:
    """A cached record under the id it was requested with.

    The record's ``begin`` may differ from that id.
    """

    record_id: int
    record: CleanRecordDetail


type HistoryListener = Callable[[tuple[HistoryEntry, ...], bool], None]


def history_store_key(duid: str) -> str:
    return f"{DOMAIN}.history.{duid}"


def history_store(hass: HomeAssistant, duid: str) -> Store[dict[str, Any]]:
    """Return the store that holds the history of a vacuum."""
    return Store(hass, STORAGE_VERSION, history_store_key(duid), atomic_writes=True)


class CleanHistory:
    """Caches the newest clean records of one vacuum.

    Ids come from the robot's list (``source.record_ids()``). Records that were
    listed when the history was first created, or that were cached once before,
    are announced as silent.
    """

    def __init__(
        self, hass: HomeAssistant, duid: str, source: CleanDataSource, retention: int
    ) -> None:
        self.hass = hass
        self.duid = duid
        self.source = source
        self.retention = retention
        self._store = history_store(hass, duid)
        self._records: dict[int, CleanRecordDetail] = {}
        # Ids that are never announced. None until a history exists: the ids the
        # robot lists first become the silent backlog.
        self._known: set[int] | None = None
        self._failures = hass.data.setdefault(FAILURES, {}).setdefault(duid, {})
        self._listeners: list[HistoryListener] = []
        self._lock = asyncio.Lock()
        self._request: asyncio.Task[CleanRecordDetail] | None = None
        self._loaded = False
        self._stopped = False
        self._save_requested = False

    @property
    def _ready(self) -> bool:
        return self._loaded and not self._stopped

    async def async_load(self) -> None:
        """Read the cache; unusable content gives an empty history."""
        try:
            data = await self._store.async_load()
            if data is not None:
                self._restore(data)
        except Exception as err:
            _LOGGER.debug(
                "History of %s unreadable (%s); starting empty",
                short_id(self.duid),
                type(err).__name__,
            )
        if self._stopped:
            return
        self._loaded = True
        if self._prune():
            self._save()
        self.async_observe()
        _LOGGER.debug(
            "History of %s loaded: %d records",
            short_id(self.duid),
            len(self._records),
        )

    def _restore(self, data: Any) -> None:
        """Take over stored data; raise if it is not a history at all."""
        items, known = data["records"], data["known"]
        if not isinstance(items, list) or not isinstance(known, list):
            raise ValueError("not a history")
        known = {item for item in known if type(item) is int}
        records: dict[int, CleanRecordDetail] = {}
        dropped = 0
        for item in items:
            try:
                record_id = item["id"]
                if type(record_id) is not int:
                    raise TypeError("record id is not an integer")
                records[record_id] = CleanRecordDetail.from_dict(item["record"])
            except (KeyError, TypeError, CleanRecordParseError):
                dropped += 1
        if dropped:
            _LOGGER.debug(
                "History of %s: %d unusable entries dropped",
                short_id(self.duid),
                dropped,
            )
        self._records = records
        self._known = known

    def entries(self) -> list[HistoryEntry]:
        """Return the cached records with their ids, newest first."""
        return [
            HistoryEntry(record_id, self._records[record_id])
            for record_id in sorted(self._records, reverse=True)
        ]

    def records(self) -> list[CleanRecordDetail]:
        """Return the cached records, newest first."""
        return [entry.record for entry in self.entries()]

    def get(self, record_id: int) -> CleanRecordDetail | None:
        return self._records.get(record_id)

    def add_listener(self, listener: HistoryListener) -> Callable[[], None]:
        """Call ``listener(new, silent)`` when a record is added to the cache.

        ``silent`` is true for cleans that are not news: those that existed when
        the history was created, and those that were cached once before.

        Returns a function that removes the listener again.
        """
        self._listeners.append(listener)

        def remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove

    @callback
    def async_observe(self) -> None:
        """Take the silent backlog of a new history once the robot lists records.

        Called on every update, so that a clean finishing before the first request
        is not mistaken for an old one.
        """
        if not self._ready or self._known is not None:
            return
        if listed := self._listed():
            self._known = set(listed)
            self._save()

    async def async_fetch_next(self) -> CleanRecordDetail | None:
        """Fetch the newest missing record, with at most one request.

        Does nothing while another request of this history is in flight.
        """
        if not self._ready or self._lock.locked():
            return None
        async with self._lock:
            self.async_observe()
            record_id = self._next_missing()
            if record_id is None:
                return None
            return await self._fetch(record_id)

    async def async_ensure(self, record_id: int) -> CleanRecordDetail | None:
        """Return a record from the cache, else fetch it with one request.

        None if the robot does not list the id, the request failed, or the id is
        waiting for its retry.
        """
        if (record := self.get(record_id)) is not None:
            return record
        async with self._lock:
            if (record := self.get(record_id)) is not None:
                return record
            if (
                not self._ready
                or record_id not in self._listed()
                or self._blocked(record_id)
            ):
                return None
            self.async_observe()
            return await self._fetch(record_id)

    async def async_stop(self) -> None:
        """Abandon the request in flight and write what is not on disk yet.

        Nothing is written after this returns. Safe to call more than once.
        """
        self._stopped = True
        self._listeners.clear()
        if (request := self._request) is not None:
            request.cancel()
            await asyncio.wait({request})
        if self._save_requested:
            self._save_requested = False
            # Replaces a pending delayed save and waits for a running one.
            await self._store.async_save(self._data())

    def _listed(self) -> list[int]:
        try:
            return self.source.record_ids()
        except Exception as err:
            _LOGGER.debug(
                "Record list of %s unreadable: %s",
                short_id(self.duid),
                type(err).__name__,
            )
            return []

    def _next_missing(self) -> int | None:
        # Only ids that would stay in the cache are wanted, so a pruned id is not
        # fetched again.
        wanted = sorted({*self._listed(), *self._records}, reverse=True)
        return next(
            (
                record_id
                for record_id in wanted[: self.retention]
                if record_id not in self._records and not self._blocked(record_id)
            ),
            None,
        )

    def _blocked(self, record_id: int) -> bool:
        """Whether a failed id may not be requested now."""
        if record_id not in self._failures:
            return False
        attempts, last = self._failures[record_id]
        return (
            attempts > RECORD_MAX_RETRIES
            or time.monotonic() - last < RECORD_RETRY_SECONDS
        )

    async def _fetch(self, record_id: int) -> CleanRecordDetail | None:
        """Send one record request; the caller holds the lock."""
        request = self.hass.async_create_background_task(
            self.source.record(record_id),
            f"{DOMAIN} clean record {short_id(self.duid)}",
        )
        self._request = request
        try:
            await asyncio.wait({request})
        except asyncio.CancelledError:
            request.cancel()
            await asyncio.wait({request})
            raise
        finally:
            self._request = None
        if request.cancelled():
            return None
        # Read even when stopped, so asyncio does not report it as unhandled.
        error = request.exception()
        if self._stopped:
            return None
        if error is not None:
            attempts = self._failures.get(record_id, (0, 0.0))[0] + 1
            self._failures[record_id] = (attempts, time.monotonic())
            _LOGGER.debug(
                "Record fetch of %s failed (attempt %d of %d): %s",
                short_id(self.duid),
                attempts,
                RECORD_MAX_RETRIES + 1,
                type(error).__name__,
            )
            return None
        record = request.result()
        self._failures.pop(record_id, None)
        self._add(record_id, record)
        return record

    def _add(self, record_id: int, record: CleanRecordDetail) -> None:
        # Only listed ids are fetched, and observing the list set this.
        assert self._known is not None
        silent = record_id in self._known
        self._known.add(record_id)
        self._records[record_id] = record
        self._prune()
        self._save()
        _LOGGER.debug(
            "History of %s: record fetched, %d cached",
            short_id(self.duid),
            len(self._records),
        )
        # An old record fetched on demand may not fit in the cache.
        if record_id in self._records:
            self._notify((HistoryEntry(record_id, record),), silent)

    def _prune(self) -> bool:
        """Drop the oldest records beyond the retention."""
        excess = sorted(self._records, reverse=True)[self.retention :]
        for record_id in excess:
            del self._records[record_id]
        return bool(excess)

    def _save(self) -> None:
        self._save_requested = True
        self._store.async_delay_save(self._data, HISTORY_SAVE_DELAY)

    def _data(self) -> dict[str, Any]:
        return {
            "records": [
                {"id": entry.record_id, "record": entry.record.to_dict()}
                for entry in self.entries()
            ],
            # The robot keeps far fewer ids than this, so none it lists is lost.
            "known": sorted(self._known or (), reverse=True)[:MAX_RETENTION],
        }

    def _notify(self, new: tuple[HistoryEntry, ...], silent: bool) -> None:
        for listener in tuple(self._listeners):
            try:
                listener(new, silent)
            except Exception:
                _LOGGER.exception("A clean history listener failed")
