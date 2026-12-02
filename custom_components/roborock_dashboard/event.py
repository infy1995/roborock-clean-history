"""The clean timeline event entity."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DashboardConfigEntry
from .entity import DashboardEntity, async_add_manager_entities
from .manager import LiveClean, VacuumManager
from .parsing import CleanTimelineEvent, CleanTimelineEventType

EVENT_TYPES = [t.name for t in CleanTimelineEventType]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DashboardConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add a timeline event entity per vacuum."""
    async_add_manager_entities(
        hass,
        entry,
        async_add_entities,
        lambda m, device: [CleanTimelineEventEntity(m, device)],
    )


class CleanTimelineEventEntity(DashboardEntity, EventEntity):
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
