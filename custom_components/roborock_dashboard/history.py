"""The local history of finished cleans of one vacuum.

The records are kept in a Home Assistant ``Store`` and filled one request at a
time; the caller decides when a request may be sent.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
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

# The two outcomes of a finished clean.
COMPLETED = "completed"
INTERRUPTED = "interrupted"

# Failed record requests per history store: id -> (attempts, time of the last one).
# Kept for the Home Assistant run, so a reload does not reset the retry limit.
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

    @property
    def begin_order(self) -> tuple[int, int]:
        """Sort key: when the clean began; the id only settles equal begins."""
        # A cached record always has a begin.
        return (self.record.begin or 0, self.record_id)

    @property
    def result(self) -> str:
        """How the clean ended: ``COMPLETED``, else ``INTERRUPTED``.

        A record that does not say it is complete counts as interrupted.
        """
        return COMPLETED if self.record.complete == 1 else INTERRUPTED

    def summary(self) -> dict[str, object]:
        """Return the record in short, as plain JSON.

        The attributes of the "Clean finished" event and the items of the
        websocket history.
        """
        record = self.record
        return {
            "record_id": self.record_id,
            "begin": _iso(record.begin_datetime),
            "end": _iso(record.end_datetime),
            "duration_s": record.duration,
            "area_m2": record.area_m2,
            "cleaned_area_m2": record.cleaned_area_m2,
            "clean_times": record.clean_times,
            "start_type": _name(record.start_type),
            "clean_type": _name(record.clean_type),
            "finish_reason": _name(record.finish_reason),
            "error": record.error,
        }


def _iso(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def _name(value: Enum | None) -> str | None:
    return None if value is None else value.name


type HistoryListener = Callable[[tuple[HistoryEntry, ...], bool], None]


def history_store_key(duid: str) -> str:
    """Return the key (file name) of the store of a vacuum's history.

    Home Assistant names its stores in messages and repair issues, so the key
    holds a hash of the device id rather than the id.
    """
    digest = hashlib.sha256(duid.encode()).hexdigest()[:16]
    return f"{DOMAIN}.history.{digest}"


def history_store(hass: HomeAssistant, key: str) -> Store[dict[str, Any]]:
    """Return the store with this history key."""
    return Store(hass, STORAGE_VERSION, key, atomic_writes=True)


async def async_delete_history(hass: HomeAssistant, key: str) -> None:
    """Delete the stored history with this key and forget its failed records."""
    await history_store(hass, key).async_remove()
    hass.data.get(FAILURES, {}).pop(key, None)
    _LOGGER.debug("Deleted the history store %s", key)


class CleanHistory:
    """Caches the newest clean records of one vacuum.

    Ids come from the robot's list (``source.record_ids()``). Records that were
    listed when the history was first created, or that were cached once before,
    are announced as silent. The others are news: they are fetched first, oldest
    first, so they are announced in the order the cleans happened. The silent
    ones follow, newest first.

    A new record read while the dock was still working ("early") is read once
    more after that work, when no record is missing.
    """

    def __init__(
        self, hass: HomeAssistant, duid: str, source: CleanDataSource, retention: int
    ) -> None:
        self.hass = hass
        self.duid = duid
        self.source = source
        self.retention = retention
        self._store = history_store(hass, history_store_key(duid))
        self._records: dict[int, CleanRecordDetail] = {}
        # Ids that are never announced. None until a history exists: the ids the
        # robot lists first become the silent backlog.
        self._known: set[int] | None = None
        # Cached records that were read early and are to be read again.
        self._reread: set[int] = set()
        # Records whose early request failed: not asked early again.
        self._early_failed: set[int] = set()
        self._failures = hass.data.setdefault(FAILURES, {}).setdefault(
            self._store.key, {}
        )
        self._listeners: list[HistoryListener] = []
        self._lock = asyncio.Lock()
        self._request: asyncio.Task[CleanRecordDetail] | None = None
        self._loaded = False
        self._stopped = False
        # Set when the store could not be read: its file is then left alone.
        self._read_only = False
        # Whether anything was handed to the store since the last write of our
        # own (`async_stop`), which has to repeat it.
        self._unflushed = False
        # What was last logged, so that idle updates do not repeat a line.
        self._logged_missing: int | None = None
        self._logged_wait: str | None = None
        self._logged_list_error: str | None = None
        self._logged_older = 0
        # Whether records of the silent backlog are still to be fetched.
        self._filling = False

    @property
    def _ready(self) -> bool:
        return self._loaded and not self._stopped

    async def async_load(self) -> None:
        """Read the cache.

        Content that is not a history is replaced by an empty one. A store that
        cannot be read at all (a read error, another version) keeps its file: the
        history of this run starts empty and is not saved.
        """
        try:
            data = await self._store.async_load()
        except Exception as err:
            self._read_only = True
            _LOGGER.debug(
                "History of %s unreadable (%s); the file is kept and nothing is "
                "saved in this run",
                short_id(self.duid),
                type(err).__name__,
            )
        else:
            if data is not None:
                self._take_over(data)
        if self._stopped:
            return
        self._loaded = True
        _LOGGER.debug(
            "History of %s loaded: %d records (store %s)",
            short_id(self.duid),
            len(self._records),
            self._store.key,
        )
        if self._reread:
            _LOGGER.debug(
                "History of %s: %d records to be read again after the dock work",
                short_id(self.duid),
                len(self._reread),
            )
        if self._prune():
            self._save()
        self.async_observe()

    def _take_over(self, data: Any) -> None:
        try:
            self._restore(data)
        except Exception as err:
            _LOGGER.debug(
                "History of %s unreadable (%s); starting empty",
                short_id(self.duid),
                type(err).__name__,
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
        self._reread = self._restore_reread(data.get("reread", []))

    def _restore_reread(self, stored: Any) -> set[int]:
        """Return the stored ids to be read again; older stores have none."""
        if not isinstance(stored, list):
            _LOGGER.debug(
                "History of %s: list of records to be read again unusable; dropped",
                short_id(self.duid),
            )
            return set()
        return {item for item in stored if type(item) is int and item in self._records}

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

    def is_listed(self, record_id: int) -> bool:
        """Whether the robot's list of past cleans holds this id now."""
        return record_id in self._listed()

    @property
    def complete(self) -> bool:
        """Whether the first fill is finished.

        False until the robot's list was seen, and while a record of the silent
        backlog is still to be fetched; records given up on do not count.
        """
        if not self._ready or self._known is None:
            return False
        return not self._fill_pending(self._missing(self._listed()))

    def _fill_pending(self, missing: list[int]) -> bool:
        known = self._known or set()
        return any(i in known and not self._given_up(i) for i in missing)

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
        if not self._ready:
            return
        if self._known is None and (listed := self._listed()):
            self._known = set(listed)
            _LOGGER.debug(
                "History of %s: new history, %d listed records form the silent backlog",
                short_id(self.duid),
                len(self._known),
            )
            self._save()
        self._drop_unlisted()
        self._report()

    @callback
    def async_note_wait(self, reason: str, early: bool = False) -> None:
        """Log why pending records are not requested now, when the reason changes.

        ``early``: the dock still works, so records that wait for its end anyway
        (to be read again, or failed early) are left out.
        """
        count = len(self._due_pending(early))
        again = 0 if early else len(self._rereads())
        waiting = None
        if count:
            waiting = f"{count} records pending, fetch waits"
        elif again:
            waiting = f"{again} records to read again, wait"
        # The reason and the kind of line make it news, not the number.
        key = None if waiting is None else f"{bool(count)} {reason}"
        if key == self._logged_wait:
            return
        self._logged_wait = key
        if waiting is not None:
            _LOGGER.debug("History of %s: %s: %s", short_id(self.duid), waiting, reason)

    @callback
    def async_next_due(self, early: bool = False) -> int | None:
        """Return the id to request now, if any.

        Missing records go first. Records to be read again are due only if not
        ``early``, that is once the dock work is over. Logs when the only records
        left are failed ones that are not due yet.
        """
        record_id = self._next_missing(early)
        if record_id is None and not early:
            record_id = next((i for i in self._rereads() if not self._blocked(i)), None)
        if record_id is None:
            self.async_note_wait("waiting for retry", early)
        return record_id

    async def async_fetch_next(self, early: bool = False) -> CleanRecordDetail | None:
        """Fetch the next due record, with at most one request.

        ``early``: the dock still works, so a record fetched now is read again
        later. Does nothing while another request of this history is in flight.
        """
        if not self._ready:
            return None
        if self._lock.locked():
            self.async_note_wait("record request in flight", early)
            return None
        async with self._lock:
            self.async_observe()
            if (record_id := self.async_next_due(early)) is None:
                return None
            return await self._fetch(record_id, early)

    async def async_ensure(
        self, record_id: int, early: bool = False
    ) -> CleanRecordDetail | None:
        """Return a record from the cache, else fetch it with one request.

        None if no request may be sent (the history is not ready, another request
        of it is in flight, the robot does not list the id, or the id is given up
        or waiting for its retry) or if the request failed or was abandoned. As
        with ``async_fetch_next``, the caller decides whether the vacuum is free.
        """
        if (record := self.get(record_id)) is not None:
            return record
        if not self._ready:
            refusal = "history not ready"
        elif self._lock.locked():
            refusal = "record request in flight"
        elif not self.is_listed(record_id):
            refusal = "not listed by the robot"
        elif self._given_up(record_id):
            refusal = "given up"
        elif early and record_id in self._early_failed:
            refusal = "waiting for the end of the dock work"
        elif self._blocked(record_id):
            refusal = "waiting for retry"
        else:
            async with self._lock:
                self.async_observe()
                return await self._fetch(record_id, early)
        _LOGGER.debug(
            "History of %s: record %s not requested: %s",
            short_id(self.duid),
            record_id,
            refusal,
        )
        return None

    async def async_stop(self) -> None:
        """Abandon the request in flight and make sure the history is on disk.

        If anything was saved in this run, it is written once more, also when the
        delayed write has started: that write may still be running, and a reload
        must not load the previous file and announce a record again. Nothing is
        written after this returns. Safe to call more than once.
        """
        self._stopped = True
        self._listeners.clear()
        if (request := self._request) is not None:
            request.cancel()
            await asyncio.wait({request})
        if self._read_only:
            outcome = "the stored file is kept"
        elif self._unflushed:
            # Replaces a pending delayed save and waits for one being written.
            await self._store.async_save(self._data())
            self._unflushed = False
            outcome = "changes written"
        else:
            outcome = "nothing to write"
        _LOGGER.debug("History of %s stopped (%s)", short_id(self.duid), outcome)

    def _listed(self) -> list[int]:
        try:
            listed = self.source.record_ids()
        except Exception as err:
            error = type(err).__name__
            if error != self._logged_list_error:
                self._logged_list_error = error
                _LOGGER.debug(
                    "Record list of %s unreadable: %s", short_id(self.duid), error
                )
            return []
        self._logged_list_error = None
        return listed

    def _missing(self, listed: list[int]) -> list[int]:
        """Return the ids to be cached that are not, newest first."""
        return [i for i in self._wanted(listed) if i not in self._records]

    def _wanted(self, listed: list[int]) -> list[int]:
        """Return the ids that belong in the cache, newest first."""
        # Only these are requested, so a pruned id is not fetched again. Ids are
        # begin times: if the robot's clock were set back while the cache is full,
        # new cleans would count as old ones here.
        return sorted({*listed, *self._records}, reverse=True)[: self.retention]

    def _pending(self) -> list[int]:
        """Return the missing ids that will still be requested, in request order.

        First those to be announced, oldest first, then the silent ones, newest
        first.
        """
        missing = [i for i in self._missing(self._listed()) if not self._given_up(i)]
        known = self._known or set()
        news = [i for i in reversed(missing) if i not in known]
        return news + [i for i in missing if i in known]

    def _due_pending(self, early: bool) -> list[int]:
        """Return the pending ids that may be asked at this stage."""
        pending = self._pending()
        if early:
            return [i for i in pending if i not in self._early_failed]
        return pending

    def _next_missing(self, early: bool) -> int | None:
        return next((i for i in self._due_pending(early) if not self._blocked(i)), None)

    def _rereads(self) -> list[int]:
        """Return the ids that can be read again, oldest first.

        Like every request, one needs the robot to list the id now.
        """
        if not self._reread:
            return []
        listed = self._reread.intersection(self._listed())
        return [i for i in sorted(listed) if not self._given_up(i)]

    def _drop_unlisted(self) -> None:
        """Forget second reads of records the robot no longer lists."""
        # An empty list may only mean that core has not read it.
        if not self._reread or not (listed := self._listed()):
            return
        if gone := self._reread.difference(listed):
            for record_id in sorted(gone):
                self._drop_reread(record_id, "not listed by the robot")
            self._save()

    def _drop_reread(self, record_id: int, reason: str) -> None:
        if record_id in self._reread:
            self._reread.remove(record_id)
            _LOGGER.debug(
                "History of %s: record %s will not be read again: %s",
                short_id(self.duid),
                record_id,
                reason,
            )

    def _report(self) -> None:
        """Log changes of the number of missing records and the end of a fill."""
        if not (listed := self._listed()) or self._known is None:
            return
        older = len(set(listed) - set(self._wanted(listed)) - self._records.keys())
        if older != self._logged_older:
            self._logged_older = older
            _LOGGER.debug(
                "History of %s: %d listed records are older than the newest %d kept "
                "and not fetched",
                short_id(self.duid),
                older,
                self.retention,
            )
        missing = self._missing(listed)
        if len(missing) != self._logged_missing:
            self._logged_missing = len(missing)
            _LOGGER.debug(
                "History of %s: %d records missing", short_id(self.duid), len(missing)
            )
        filling = self._fill_pending(missing)
        if self._filling and not filling:
            _LOGGER.debug(
                "History of %s: first fill finished, %d cached",
                short_id(self.duid),
                len(self._records),
            )
        self._filling = filling

    def _given_up(self, record_id: int) -> bool:
        """Whether a failed id is not requested again in this run."""
        return self._failures.get(record_id, (0, 0.0))[0] > RECORD_MAX_RETRIES

    def _blocked(self, record_id: int) -> bool:
        """Whether a failed id may not be requested now."""
        if record_id not in self._failures:
            return False
        return (
            self._given_up(record_id)
            or time.monotonic() - self._failures[record_id][1] < RECORD_RETRY_SECONDS
        )

    async def _fetch(self, record_id: int, early: bool) -> CleanRecordDetail | None:
        """Send one record request; the caller holds the lock."""
        self._logged_wait = None
        if not early:
            self._early_failed.discard(record_id)
        # A cached record is only ever asked for to read it again.
        again = record_id in self._records
        _LOGGER.debug(
            "History of %s: reading record %s again after the dock work"
            if again
            else "History of %s: fetching record %s",
            short_id(self.duid),
            record_id,
        )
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
            self._log_abandoned(record_id)
            raise
        finally:
            self._request = None
        if request.cancelled():
            self._log_abandoned(record_id)
            return None
        # Read even when stopped, so asyncio does not report it as unhandled.
        error = request.exception()
        if self._stopped:
            _LOGGER.debug(
                "History of %s: record %s answer discarded after the stop",
                short_id(self.duid),
                record_id,
            )
            return None
        if error is not None:
            if early:
                self._note_early_failure(record_id, error)
            else:
                self._note_failure(record_id, error)
            if again:
                _LOGGER.debug(
                    "History of %s: the cached record %s is kept",
                    short_id(self.duid),
                    record_id,
                )
            self._report()
            return None
        record = request.result()
        self._failures.pop(record_id, None)
        if again:
            self._replace(record_id, record)
        else:
            self._add(record_id, record, early)
        self._report()
        return record

    def _log_abandoned(self, record_id: int) -> None:
        _LOGGER.debug(
            "History of %s: record %s request abandoned",
            short_id(self.duid),
            record_id,
        )

    def _note_early_failure(self, record_id: int, error: BaseException) -> None:
        """Leave a record that failed while the dock works until it is done.

        The robot may just not have it ready, so no attempt is counted.
        """
        self._early_failed.add(record_id)
        _LOGGER.debug(
            "History of %s: record %s failed while the dock works (%s); it is asked "
            "again after the dock work and no attempt is counted",
            short_id(self.duid),
            record_id,
            type(error).__name__,
        )

    def _note_failure(self, record_id: int, error: BaseException) -> None:
        attempts = self._failures.get(record_id, (0, 0.0))[0] + 1
        self._failures[record_id] = (attempts, time.monotonic())
        _LOGGER.debug(
            "History of %s: record %s failed (attempt %d of %d): %s",
            short_id(self.duid),
            record_id,
            attempts,
            RECORD_MAX_RETRIES + 1,
            type(error).__name__,
        )
        if self._given_up(record_id):
            _LOGGER.debug(
                "History of %s: giving up on record %s after %d attempts until "
                "Home Assistant restarts",
                short_id(self.duid),
                record_id,
                attempts,
            )
        else:
            _LOGGER.debug(
                "History of %s: record %s will be asked again in %d minutes at "
                "the earliest",
                short_id(self.duid),
                record_id,
                RECORD_RETRY_SECONDS // 60,
            )

    def _add(self, record_id: int, record: CleanRecordDetail, early: bool) -> None:
        # Only listed ids are fetched, and observing the list set this.
        assert self._known is not None
        silent = record_id in self._known
        self._known.add(record_id)
        self._records[record_id] = record
        self._prune()
        # Only a clean that is news can be the one the dock is working on.
        if early and not silent and record_id in self._records:
            self._reread.add(record_id)
            _LOGGER.debug(
                "History of %s: record %s read while the dock works; it will be "
                "read again afterwards",
                short_id(self.duid),
                record_id,
            )
        self._save()
        # An old record fetched on demand may not fit in the cache.
        if record_id not in self._records:
            _LOGGER.debug(
                "History of %s: record %s is older than the retention; not kept",
                short_id(self.duid),
                record_id,
            )
            return
        _LOGGER.debug(
            "History of %s: record %s fetched (%s), %d cached",
            short_id(self.duid),
            record_id,
            "silent" if silent else "new",
            len(self._records),
        )
        self._notify((HistoryEntry(record_id, record),), silent)

    def _replace(self, record_id: int, record: CleanRecordDetail) -> None:
        """Take the second read of a cached record.

        It is not news, so no listener is told: the cache just holds it.
        """
        changed = record != self._records[record_id]
        self._records[record_id] = record
        self._reread.discard(record_id)
        self._save()
        _LOGGER.debug(
            "History of %s: record %s read again, %s",
            short_id(self.duid),
            record_id,
            "updated" if changed else "unchanged",
        )

    def _prune(self) -> bool:
        """Drop the oldest records beyond the retention."""
        excess = sorted(self._records, reverse=True)[self.retention :]
        for record_id in excess:
            del self._records[record_id]
            self._drop_reread(record_id, "pruned")
        if excess:
            _LOGGER.debug(
                "History of %s: %d records beyond the retention of %d pruned",
                short_id(self.duid),
                len(excess),
                self.retention,
            )
        return bool(excess)

    def _save(self) -> None:
        if self._read_only:
            return
        self._unflushed = True
        self._store.async_delay_save(self._data, HISTORY_SAVE_DELAY)

    def _data(self) -> dict[str, Any]:
        """Return what is written to the store; called when it is written."""
        _LOGGER.debug(
            "History of %s: writing %d records",
            short_id(self.duid),
            len(self._records),
        )
        return {
            "records": [
                {"id": entry.record_id, "record": entry.record.to_dict()}
                for entry in self.entries()
            ],
            # The robot keeps far fewer ids than this, so none it lists is lost.
            "known": sorted(self._known or (), reverse=True)[:MAX_RETENTION],
            # Optional: stores written by older versions lack it.
            "reread": sorted(self._reread, reverse=True),
        }

    def _notify(self, new: tuple[HistoryEntry, ...], silent: bool) -> None:
        for listener in tuple(self._listeners):
            try:
                listener(new, silent)
            except Exception:
                _LOGGER.exception("A clean history listener failed")
