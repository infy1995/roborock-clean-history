"""Data models for the Roborock V1 clean timeline."""

from dataclasses import dataclass
from datetime import UTC, datetime

from roborock import RoborockStateCode

from .enums import (
    CleanTimelineChangeSource,
    CleanTimelineEventType,
    CleanTimelineField,
)


@dataclass(frozen=True)
class CleanTimelineEvent:
    """One timeline event with its raw code and decoded payload values."""

    time: int
    event_type: CleanTimelineEventType
    raw_type: int
    values: dict[int, int]

    @property
    def time_datetime(self) -> datetime:
        return datetime.fromtimestamp(self.time, tz=UTC)

    @property
    def battery(self) -> int | None:
        return self.values.get(CleanTimelineField.battery)

    @property
    def segment_id(self) -> int | None:
        return self.values.get(CleanTimelineField.segment_id)

    @property
    def old_state(self) -> RoborockStateCode | None:
        code = self.values.get(CleanTimelineField.old_state)
        return None if code is None else RoborockStateCode(code)

    @property
    def new_state(self) -> RoborockStateCode | None:
        code = self.values.get(CleanTimelineField.new_state)
        return None if code is None else RoborockStateCode(code)

    @property
    def change_source(self) -> CleanTimelineChangeSource | None:
        code = self.values.get(CleanTimelineField.change_source)
        return None if code is None else CleanTimelineChangeSource(code)

    @property
    def start_type(self) -> int | None:
        return self.values.get(CleanTimelineField.start_type)

    @property
    def clean_type(self) -> int | None:
        return self.values.get(CleanTimelineField.clean_type)

    @property
    def error_code(self) -> int | None:
        return self.values.get(CleanTimelineField.error_code)

    @property
    def sub_error_code(self) -> int | None:
        return self.values.get(CleanTimelineField.sub_error_code)


@dataclass
class CleanTimeline:
    """All events of one clean, identified by its begin timestamp."""

    begin: int | None
    events: list[CleanTimelineEvent]


@dataclass(frozen=True)
class TimelinePage:
    """One page of a `get_rt_clean_detail` / `get_clean_detail` response."""

    begin: int | None
    offset: int
    num: int
    more: bool
    need_clear: bool
    events: tuple[CleanTimelineEvent, ...]
