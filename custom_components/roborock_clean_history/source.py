"""Seam between the integration and where clean timelines come from."""

from typing import Protocol

from .parsing import CleanTimeline


class LiveTimelineUnsupported(Exception):
    """The robot cannot report a live clean timeline."""


class CleanDataSource(Protocol):
    """Where clean data comes from (raw commands now, a library later).

    Later stages add ``records()``, ``record(id)``, ``timeline(record_id)`` and
    ``record_map(record_id)``; they are not part of this stage.
    """

    supports_history: bool
    supports_live: bool

    async def live_timeline(self, current: CleanTimeline | None) -> CleanTimeline:
        """Return the live timeline updated from ``current`` (incremental)."""
        ...
