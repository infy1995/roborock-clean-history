"""What a clean history holds in memory, and which ids belong in it.

Nothing here reads from the robot or saves; the caller does both.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from .history_entry import HistoryEntry
from .history_file import StoredHistory
from .parsing import CleanRecordDetail
from .util import short_id

# These lines belong to the history in the log, whichever module writes them.
_LOGGER = logging.getLogger(f"{__package__}.history")


class HistoryCache:
    """The cached records of one vacuum and the silent ids.

    ``given_up`` tells which ids are not requested any more.
    """

    def __init__(
        self, duid: str, retention: int, given_up: Callable[[int], bool]
    ) -> None:
        self.duid = duid
        self.retention = retention
        self._given_up = given_up
        self.records: dict[int, CleanRecordDetail] = {}
        # Ids that are never announced. None until a history exists: the ids the
        # robot lists first become the silent backlog.
        self.known: set[int] | None = None

    def restore(self, stored: StoredHistory) -> None:
        self.records = stored.records
        self.known = stored.known

    def contents(self) -> StoredHistory:
        """Return what is to be stored."""
        return StoredHistory(self.records, self.known)

    def entries(self) -> list[HistoryEntry]:
        """Return the cached records with their ids, newest first."""
        return [
            HistoryEntry(record_id, self.records[record_id])
            for record_id in sorted(self.records, reverse=True)
        ]

    def wanted(self, listed: list[int]) -> list[int]:
        """Return the ids that belong in the cache, newest first."""
        # Only these are requested, so a pruned id is not fetched again. Ids are
        # begin times: if the robot's clock were set back while the cache is full,
        # new cleans would count as old ones here.
        return sorted({*listed, *self.records}, reverse=True)[: self.retention]

    def missing(self, listed: list[int]) -> list[int]:
        """Return the ids to be cached that are not, newest first."""
        return [i for i in self.wanted(listed) if i not in self.records]

    def older(self, listed: list[int]) -> int:
        """Count the listed ids that are too old to be kept."""
        return len(set(listed) - set(self.wanted(listed)) - self.records.keys())

    def fill_pending(self, missing: list[int]) -> bool:
        """Whether one of the missing ids belongs to the silent backlog."""
        known = self.known or set()
        return any(i in known and not self._given_up(i) for i in missing)

    def pending(self, listed: list[int]) -> list[int]:
        """Return the missing ids that will still be requested, in request order.

        First those to be announced, oldest first, then the silent ones, newest
        first.
        """
        missing = [i for i in self.missing(listed) if not self._given_up(i)]
        known = self.known or set()
        news = [i for i in reversed(missing) if i not in known]
        return news + [i for i in missing if i in known]

    def add(self, record_id: int, record: CleanRecordDetail) -> bool:
        """Take a record that was not cached; return whether it is not news.

        An old record may not fit in the cache.
        """
        # Only listed ids are fetched, and observing the list set this.
        assert self.known is not None
        silent = record_id in self.known
        self.known.add(record_id)
        self.records[record_id] = record
        self.prune()
        return silent

    def prune(self) -> bool:
        """Drop the oldest records beyond the retention."""
        excess = sorted(self.records, reverse=True)[self.retention :]
        for record_id in excess:
            del self.records[record_id]
        if excess:
            _LOGGER.debug(
                "History of %s: %d records beyond the retention of %d pruned",
                short_id(self.duid),
                len(excess),
                self.retention,
            )
        return bool(excess)
