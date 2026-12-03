"""The event entities: the clean timeline and finished cleans."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from enum import Enum

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DashboardConfigEntry
from .entity import DashboardEntity, LiveDashboardEntity, async_add_manager_entities
from .history import HistoryEntry
from .manager import LiveClean, VacuumManager
from .parsing import CleanRecordDetail, CleanTimelineEvent, CleanTimelineEventType
from .util import short_id

_LOGGER = logging.getLogger(__name__)

EVENT_TYPES = [t.name for t in CleanTimelineEventType]
COMPLETED = "completed"
INTERRUPTED = "interrupted"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DashboardConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the event entities of every vacuum."""
    async_add_manager_entities(
        hass,
        entry,
        async_add_entities,
        lambda m, device: [
            CleanTimelineEventEntity(m, device),
            CleanFinishedEventEntity(m, device),
        ],
    )


class CleanTimelineEventEntity(LiveDashboardEntity, EventEntity):
    """Fires one event for every new event of the live clean timeline."""

    _attr_event_types = EVENT_TYPES

    def __init__(self, manager: VacuumManager, device: DeviceEntry) -> None:
        super().__init__(manager, "clean_timeline", device)

    @callback
    def _handle_live(
        self, live: LiveClean, events: tuple[CleanTimelineEvent, ...]
    ) -> None:
        if not events:
            return
        for event in events:
            self._trigger_event(
                event.event_type.name,
                {
                    "time": event.time_datetime.isoformat(),
                    "segment_id": event.segment_id,
                    "battery": event.battery,
                    "raw_type": event.raw_type,
                    "values": {str(k): v for k, v in event.values.items()},
                },
            )
            # One state change per event, so automations see every one.
            self.async_write_ha_state()


def _iso(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def _name(value: Enum | None) -> str | None:
    return None if value is None else value.name


def _begin_order(entry: HistoryEntry) -> tuple[int, int]:
    # A cached record always has a begin; the id only settles equal ones.
    return (entry.record.begin or 0, entry.record_id)


def _attributes(record_id: int, record: CleanRecordDetail) -> dict[str, object]:
    return {
        "record_id": record_id,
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


class CleanFinishedEventEntity(DashboardEntity, EventEntity):
    """Fires one event for every clean newly recorded in the history.

    The records of one notification fire in the order their cleans began. The
    history fetches new cleans oldest first, one per core update, so those it has
    to catch up on fire in the order they happened. Only a record that had to be
    retried can fire after a newer one.
    """

    _attr_event_types = [COMPLETED, INTERRUPTED]

    def __init__(self, manager: VacuumManager, device: DeviceEntry) -> None:
        super().__init__(manager, "clean_finished", device)

    @callback
    def _subscribe(self) -> Callable[[], None]:
        return self._manager.history.add_listener(self._handle_records)

    @callback
    def _handle_records(self, new: tuple[HistoryEntry, ...], silent: bool) -> None:
        for entry in sorted(new, key=_begin_order):
            if silent:
                _LOGGER.debug(
                    "Clean finished of %s: record %s is not news (silent); no event",
                    short_id(self._manager.duid),
                    entry.record_id,
                )
                continue
            event_type = COMPLETED if entry.record.complete == 1 else INTERRUPTED
            self._trigger_event(event_type, _attributes(entry.record_id, entry.record))
            # One state change per record, so automations see every one.
            self.async_write_ha_state()
            _LOGGER.debug(
                "Clean finished of %s: record %s fired as %s",
                short_id(self._manager.duid),
                entry.record_id,
                event_type,
            )
