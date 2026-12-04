"""Tracking of the clean activity of one vacuum, from core's status trait.

When a clean is in progress, the dock tail after it, and the gate that lets
records be read early in that tail. Nothing here sends a request or logs; the
caller passes the time in.
"""

from __future__ import annotations

from typing import Any

from roborock import RoborockInCleaning, RoborockStateCode

from .const import LIVE_TAIL_MAX_SECONDS, LIVE_TAIL_QUIET_SECONDS
from .parsing import CleanTimeline, CleanTimelineEventType

# States in which a robot that finished a clean is still busy with its dock.
_DOCK_ACTIVITY_STATES = frozenset(
    {
        RoborockStateCode.returning_home,
        RoborockStateCode.docking,
        RoborockStateCode.emptying_the_bin,
        RoborockStateCode.washing_the_mop,
        RoborockStateCode.washing_the_mop_2,
        RoborockStateCode.going_to_wash_the_mop,
        RoborockStateCode.attaching_the_mop,
        RoborockStateCode.detaching_the_mop,
        RoborockStateCode.back_to_dock_washing_duster,
    }
)

# Timeline events that mean cleaning went on after the end of a task.
_CLEANING_AGAIN = frozenset(
    {CleanTimelineEventType.clean_start, CleanTimelineEventType.clean_resume}
)


def read_attr(obj: Any, name: str) -> Any:
    """Read an attribute of a status object; odd objects give ``None``."""
    try:
        return getattr(obj, name, None)
    except Exception:
        return None


def is_clean_active(status: Any) -> bool:
    """Whether a clean is in progress according to core's status trait.

    A clean is in progress while ``in_cleaning`` is anything but ``complete``.
    The dock activities that belong to a clean (emptying the bin, washing the
    mop, docking, returning home) count only while such a clean is open, so the
    open clean decides on its own. Missing or ``None`` attributes mean idle.
    """
    in_cleaning = read_attr(status, "in_cleaning")
    return in_cleaning is not None and in_cleaning != RoborockInCleaning.complete


def is_dock_busy(status: Any) -> bool:
    """Whether the robot's state is a dock activity (or the way to the dock).

    This only keeps the reading going after a clean; it never starts one.
    """
    state = read_attr(status, "state")
    return isinstance(state, int) and state in _DOCK_ACTIVITY_STATES


def _no_task_end(timeline: CleanTimeline, before: tuple[int | None, int]) -> str | None:
    """Why a timeline does not show that the clean just ended is finished.

    ``before`` names the timeline and the number of its events known when that
    clean started; the robot may still answer with them, so they say nothing
    about it. ``None`` if a newer task end is there, with no cleaning after it.
    """
    begin, count = before
    known = count if timeline.begin == begin else 0
    resumed = False
    for index in range(len(timeline.events) - 1, -1, -1):
        event_type = timeline.events[index].event_type
        if event_type is CleanTimelineEventType.task_end:
            if index < known:
                return "task end from before this clean"
            return "cleaning resumed after the task end" if resumed else None
        resumed = resumed or event_type in _CLEANING_AGAIN
    return "no task end"


class CleanActivity:
    """Whether a vacuum cleans, whether the tail lasts and what the gate says."""

    def __init__(self) -> None:
        # Whether the last status handled showed a clean in progress.
        self.was_active = False
        # One read that skips the throttle: right after the activity ends, and
        # once more when the tail ends.
        self.final_pending = False
        # While the dock may still add events after a clean: when the tail ends
        # at the latest, and when it ends unless dock activity is seen again.
        self._tail: tuple[float, float] | None = None
        # Whether a timeline read made in this tail showed that the task ended,
        # and what was last noted about it.
        self._task_ended = False
        self._noted_gate: str | None = None
        # The events that were handled when the current clean started: the
        # timeline they belong to and their number.
        self._before_clean: tuple[int | None, int] = (None, 0)

    @property
    def in_tail(self) -> bool:
        """Whether the dock may still add events after a clean."""
        return self._tail is not None

    @property
    def waits_for_dock(self) -> bool:
        """Whether the tail lasts and no read showed that the task ended."""
        return self._tail is not None and not self._task_ended

    def start_clean(self, handled: tuple[int | None, int]) -> None:
        """A new clean began; ``handled`` are the events known by now."""
        self.final_pending = False
        self._tail = None
        self._reset_gate()
        self._before_clean = handled

    def end_clean(self, now: float) -> None:
        """The clean ended: the tail begins."""
        self.final_pending = True
        self._reset_gate()
        self._tail = (now + LIVE_TAIL_MAX_SECONDS, now + LIVE_TAIL_QUIET_SECONDS)

    def follow_tail(self, status: Any, now: float) -> None:
        """Extend the tail while the dock is busy, or end it with one read."""
        if self._tail is None:
            return
        latest_end, quiet_end = self._tail
        busy = is_dock_busy(status)
        if now >= latest_end or (not busy and now >= quiet_end):
            self._tail = None
            self.final_pending = True
        elif busy:
            self._tail = (latest_end, now + LIVE_TAIL_QUIET_SECONDS)

    def check_task_end(self, timeline: CleanTimeline) -> str | None:
        """Open or close the history gate after a timeline read made in the tail.

        Returns what to say about the gate, or ``None`` if that did not change.
        """
        reason = _no_task_end(timeline, self._before_clean)
        self._task_ended = reason is None
        note = "opened by task end" if reason is None else f"still closed: {reason}"
        if note == self._noted_gate:
            return None
        self._noted_gate = note
        return note

    def stop(self) -> None:
        """Forget the tail and the read it still wanted."""
        self.final_pending = False
        self._tail = None

    def _reset_gate(self) -> None:
        """Forget what the timeline said about the end of the previous clean."""
        self._task_ended = False
        self._noted_gate = None
