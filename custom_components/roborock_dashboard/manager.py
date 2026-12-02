"""Per-vacuum manager attached to a core Roborock V1 coordinator."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from roborock import RoborockInCleaning

from .const import (
    CONF_LIVE_INTERVAL,
    DEFAULT_LIVE_INTERVAL,
    DOMAIN,
    MAX_LIVE_INTERVAL,
    MIN_LIVE_INTERVAL,
    ROBOROCK_DOMAIN,
)
from .parsing import CleanTimeline, CleanTimelineEvent, CleanTimelineEventType
from .source import CleanDataSource, RawCommandSource

_LOGGER = logging.getLogger(__name__)

type LiveListener = Callable[[LiveClean, tuple[CleanTimelineEvent, ...]], None]


def short_id(duid: str) -> str:
    """Return a short, non-secret label for a device id.

    Only the last 4 characters of a longer id are shown; an id of 4 characters
    or fewer is fully masked.
    """
    if len(duid) <= 4:
        return "***"
    return f"...{duid[-4:]}"


def is_clean_active(status: Any) -> bool:
    """Whether a clean is in progress according to core's status trait.

    A clean is in progress while ``in_cleaning`` is anything but ``complete``.
    The dock activities that belong to a clean (emptying the bin, washing the
    mop, docking, returning home) count only while such a clean is open, so the
    open clean decides on its own. Missing or ``None`` attributes mean idle.
    """
    in_cleaning = getattr(status, "in_cleaning", None)
    return in_cleaning is not None and in_cleaning != RoborockInCleaning.complete


def _room_id(timeline: CleanTimeline) -> int | None:
    """Return the room being cleaned: entered or started and not yet ended."""
    room: int | None = None
    for event in timeline.events:
        if event.event_type in (
            CleanTimelineEventType.segment_enter,
            CleanTimelineEventType.segment_clean_start,
        ):
            room = event.segment_id
        elif (
            event.event_type is CleanTimelineEventType.segment_clean_end
            and event.segment_id == room
        ):
            room = None
    return room


@dataclass
class LiveClean:
    """What is known about the clean in progress (or the last one)."""

    active: bool = False
    supports_live: bool = False
    timeline: CleanTimeline = field(default_factory=lambda: CleanTimeline(None, []))
    last_event: CleanTimelineEvent | None = None
    state: str | None = None
    battery: int | None = None
    area_m2: float | None = None
    duration_s: int | None = None
    room_id: int | None = None


class VacuumManager:
    """Owns the clean history of one vacuum, read from a core coordinator."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, coordinator: Any
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.coordinator = coordinator
        self.duid: str = coordinator.duid
        self.device_name: str = coordinator.device_info.get("name") or self.duid
        self.source: CleanDataSource = RawCommandSource(coordinator.properties_api)
        self.live = LiveClean(**self._status_fields())
        self._listeners: list[LiveListener] = []
        self._unsubscribe_status: Callable[[], None] | None = None
        self._stopped = False
        _LOGGER.debug("Manager created for vacuum %s", short_id(self.duid))

    @property
    def device_entry(self) -> dr.DeviceEntry | None:
        """Return the device registered by the core integration."""
        return dr.async_get(self.hass).async_get_device(
            identifiers={(ROBOROCK_DOMAIN, self.duid)}
        )

    @property
    def live_interval(self) -> int:
        """Minimum seconds between live timeline requests, from the options.

        The number selector stores floats, so the option is cast to ``int``;
        a missing or unusable value falls back to the default, and the result
        is kept within the range the options form offers.
        """
        raw = self.entry.options.get(CONF_LIVE_INTERVAL, DEFAULT_LIVE_INTERVAL)
        try:
            seconds = int(raw)
        except (TypeError, ValueError):
            seconds = DEFAULT_LIVE_INTERVAL
        return max(MIN_LIVE_INTERVAL, min(MAX_LIVE_INTERVAL, seconds))

    def add_live_listener(self, listener: LiveListener) -> Callable[[], None]:
        """Call ``listener(live, new_events)`` after each live refresh.

        Returns a function that removes the listener again.
        """
        self._listeners.append(listener)

        def remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove

    def _status_fields(self) -> dict[str, Any]:
        """Read the live fields that come from core's status trait."""
        status = self.coordinator.properties_api.status
        state = getattr(status, "state", None)
        battery = getattr(status, "battery", None)
        area = getattr(status, "clean_area", None)
        duration = getattr(status, "clean_time", None)
        return {
            "active": is_clean_active(status),
            "supports_live": self.source.supports_live,
            "state": None if state is None else state.name,
            "battery": battery if isinstance(battery, int) else None,
            # Core reports the area in mm2.
            "area_m2": (
                round(area / 1_000_000, 1) if isinstance(area, int | float) else None
            ),
            "duration_s": duration if isinstance(duration, int) else None,
        }

    async def async_start(self) -> None:
        """Subscribe to core's status updates."""
        if self._stopped:
            return
        status = self.coordinator.properties_api.status
        self._unsubscribe_status = status.add_update_listener(self._on_status)
        self.live = replace(self.live, **self._status_fields())
        _LOGGER.debug("Manager for %s started", short_id(self.duid))

    @callback
    def _on_status(self) -> None:
        """Track the status core just updated (runs on the event loop)."""
        if self._stopped:
            return
        try:
            self.live = replace(self.live, **self._status_fields())
        except Exception as err:  # never raise into core
            _LOGGER.debug(
                "Status update of %s ignored: %s",
                short_id(self.duid),
                type(err).__name__,
            )

    async def async_stop(self) -> None:
        """Stop collecting. Safe to call more than once or before the start ends."""
        self._stopped = True
        unsubscribe, self._unsubscribe_status = self._unsubscribe_status, None
        if unsubscribe is not None:
            unsubscribe()
        _LOGGER.debug("Manager for %s stopped", short_id(self.duid))


def async_get_managers(hass: HomeAssistant) -> list[VacuumManager]:
    """Return the managers of all loaded entries of this integration."""
    return [
        manager
        for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        for manager in entry.runtime_data
    ]
