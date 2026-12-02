"""Seam between the integration and where clean timelines come from."""

import logging
from typing import Any, Protocol

from .parsing import CleanTimeline, parse_timeline_page

_LOGGER = logging.getLogger(__name__)

LIVE_COMMAND = "get_rt_clean_detail"
MAX_PAGES = 20


class LiveTimelineUnsupported(Exception):
    """The robot cannot report a live clean timeline."""


class CleanDataSource(Protocol):
    """Where clean data comes from (raw commands now, a library later).

    Later stages add ``records()``, ``record(id)``, ``timeline(record_id)`` and
    ``record_map(record_id)``; they are not part of this stage.
    """

    @property
    def supports_history(self) -> bool:
        """Whether past cleans can be read."""
        ...

    @property
    def supports_live(self) -> bool:
        """Whether the live timeline of a running clean can be read."""
        ...

    async def live_timeline(self, current: CleanTimeline | None) -> CleanTimeline:
        """Return the live timeline updated from ``current`` (incremental)."""
        ...


class RawCommandSource:
    """Reads the live timeline with core's own Roborock command channel."""

    def __init__(self, properties_api: Any) -> None:
        self._api = properties_api

    @property
    def supports_live(self) -> bool:
        features = self._api.device_features
        return getattr(features, "is_clean_time_line_supported", False) is True

    @property
    def supports_history(self) -> bool:
        features = self._api.device_features
        return getattr(features, "is_clean_history_time_line_supported", False) is True

    async def live_timeline(self, current: CleanTimeline | None) -> CleanTimeline:
        if not self.supports_live:
            raise LiveTimelineUnsupported("robot has no live clean timeline")
        begin = None if current is None else current.begin
        events = [] if current is None else list(current.events)
        changed = False
        for _ in range(MAX_PAGES):
            response = await self._api.command.send(
                LIVE_COMMAND, {"type": 0, "from": len(events)}
            )
            if response == {}:
                break
            page = parse_timeline_page(response)
            if events and (
                page.begin != begin or page.need_clear or page.offset != len(events)
            ):
                # The stored clean is stale or out of step. Drop it; a tail page
                # cannot replace it, so ask again from the start.
                events = []
                begin = None
                changed = True
                if page.offset > 0:
                    continue
            begin = page.begin
            events.extend(page.events)
            changed = True
            if not page.more or not page.events:
                break
        else:
            _LOGGER.debug("Live timeline paging stopped at %s pages", MAX_PAGES)
        if not changed:
            return current if current is not None else CleanTimeline(None, [])
        return CleanTimeline(begin=begin, events=events)
