"""The event entities: the clean timeline and finished cleans."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DashboardConfigEntry
from .entity import DashboardEntity, LiveDashboardEntity, async_add_manager_entities
from .history import COMPLETED, INTERRUPTED, HistoryEntry
from .manager import LiveClean, VacuumManager
from .parsing import CleanTimelineEvent, CleanTimelineEventType
from .util import short_id

_LOGGER = logging.getLogger(__name__)

EVENT_TYPES = [t.name for t in CleanTimelineEventType]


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


class CleanFinishedEventEntity(DashboardEntity, EventEntity):
    """Fires one event for every clean newly recorded in the history.

    The records of one notification fire in the order their cleans began. The
    history fetches new cleans oldest first, one per core update, so those it has
    to catch up on fire in the order they happened. Only a record that had to be
    retried, or a newer one asked for over the websocket before its turn, breaks
    that order.

    The attributes of the last event follow its cached record, which a second
    read may change; that is not another event.
    """

    _attr_event_types = [COMPLETED, INTERRUPTED]

    def __init__(self, manager: VacuumManager, device: DeviceEntry) -> None:
        super().__init__(manager, "clean_finished", device)

    @callback
    def _subscribe(self) -> Callable[[], None]:
        history = self._manager.history
        removers = (
            history.add_listener(self._handle_records),
            history.add_update_listener(self._handle_update),
        )

        def remove() -> None:
            for remover in removers:
                remover()

        return remove

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """The cached record of the last event as it is now.

        These take the place of the event's own attributes; the event type stays.
        """
        record_id = self.state_attributes.get("record_id")
        if record_id is None:
            return None
        record = self._manager.history.get(record_id)
        return None if record is None else HistoryEntry(record_id, record).summary()

    @callback
    def _handle_update(self, entry: HistoryEntry) -> None:
        if entry.record_id != self.state_attributes.get("record_id"):
            return
        self.async_write_ha_state()
        _LOGGER.debug(
            "Clean finished of %s: record %s read again; attributes updated, no event",
            short_id(self._manager.duid),
            entry.record_id,
        )

    @callback
    def _handle_records(self, new: tuple[HistoryEntry, ...], silent: bool) -> None:
        for entry in sorted(new, key=lambda item: item.begin_order):
            if silent:
                _LOGGER.debug(
                    "Clean finished of %s: record %s is not news (silent); no event",
                    short_id(self._manager.duid),
                    entry.record_id,
                )
                continue
            event_type = entry.result
            self._trigger_event(event_type, entry.summary())
            # One state change per record, so automations see every one.
            self.async_write_ha_state()
            _LOGGER.debug(
                "Clean finished of %s: record %s fired as %s",
                short_id(self._manager.duid),
                entry.record_id,
                event_type,
            )
