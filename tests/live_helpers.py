"""Fake core status trait and properties API for the live clean tests."""

from collections.abc import Callable
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

from roborock import RoborockInCleaning, RoborockStateCode

from custom_components.roborock_dashboard.parsing import (
    CleanTimeline,
    CleanTimelineEvent,
    CleanTimelineEventType,
    CleanTimelineField,
)
from tests.timeline_helpers import BASE


class FakeStatus:
    """Stands in for core's status trait (state, areas and update listeners)."""

    def __init__(self, **values: Any) -> None:
        self.state: Any = None
        self.in_cleaning: Any = None
        self.clean_area: Any = None
        self.clean_time: Any = None
        self.battery: Any = None
        for name, value in values.items():
            setattr(self, name, value)
        self.callbacks: list[Callable[[], None]] = []
        self.unsubscribed = 0

    def add_update_listener(self, callback: Callable[[], None]) -> Callable[[], None]:
        self.callbacks.append(callback)

        def unsubscribe() -> None:
            self.unsubscribed += 1
            if callback in self.callbacks:
                self.callbacks.remove(callback)

        return unsubscribe

    def update(self, **values: Any) -> None:
        """Change the status and notify the listeners the way core does."""
        for name, value in values.items():
            setattr(self, name, value)
        for callback in list(self.callbacks):
            callback()


def make_properties_api(
    status: FakeStatus | None = None, *, live: bool = True
) -> SimpleNamespace:
    """Return a fake ``properties_api`` whose command channel is an AsyncMock."""
    return SimpleNamespace(
        status=status if status is not None else FakeStatus(),
        command=SimpleNamespace(send=AsyncMock(return_value={})),
        device_features=SimpleNamespace(
            is_clean_time_line_supported=live,
            is_clean_history_time_line_supported=False,
        ),
    )


ACTIVE = {
    "in_cleaning": RoborockInCleaning.global_clean_not_complete,
    "state": RoborockStateCode.cleaning,
}
IDLE = {"in_cleaning": RoborockInCleaning.complete, "state": RoborockStateCode.charging}


def timeline_event(
    event_type: CleanTimelineEventType,
    time: int,
    values: dict[int, int] | None = None,
) -> CleanTimelineEvent:
    return CleanTimelineEvent(
        time=time, event_type=event_type, raw_type=int(event_type), values=values or {}
    )


def room_event(
    event_type: CleanTimelineEventType, room: int, time: int = BASE
) -> CleanTimelineEvent:
    return timeline_event(event_type, time, {CleanTimelineField.segment_id: room})


def make_timeline(count: int, begin: int = BASE, start: int = 0) -> CleanTimeline:
    """A timeline of ``count`` state-change events, times ``begin + start + i``."""
    return CleanTimeline(
        begin=begin,
        events=[
            timeline_event(CleanTimelineEventType.state_change, begin + start + i)
            for i in range(count)
        ],
    )
