"""The clean activity state on its own: the dock tail and the history gate."""

from custom_components.roborock_dashboard.activity import CleanActivity
from custom_components.roborock_dashboard.const import (
    LIVE_TAIL_MAX_SECONDS,
    LIVE_TAIL_QUIET_SECONDS,
)
from custom_components.roborock_dashboard.parsing import (
    CleanTimeline,
    CleanTimelineEventType,
)
from tests.live_helpers import FakeStatus, timeline_event
from tests.timeline_helpers import BASE

ENDED = CleanTimeline(BASE, [timeline_event(CleanTimelineEventType.task_end, BASE)])


def test_without_a_tail_there_is_nothing_to_follow() -> None:
    activity = CleanActivity()
    activity.follow_tail(FakeStatus(), 0.0)
    assert not activity.in_tail
    assert not activity.final_pending


def test_the_tail_ends_when_the_dock_stays_quiet() -> None:
    activity = CleanActivity()
    activity.end_clean(0.0)
    activity.final_pending = False
    activity.follow_tail(FakeStatus(), LIVE_TAIL_QUIET_SECONDS - 1)
    assert activity.in_tail
    activity.follow_tail(FakeStatus(), LIVE_TAIL_QUIET_SECONDS)
    assert not activity.in_tail
    assert activity.final_pending


def test_the_gate_is_noted_on_change_and_closed_by_a_new_clean() -> None:
    activity = CleanActivity()
    activity.end_clean(0.0)
    assert activity.waits_for_dock
    assert activity.check_task_end(ENDED) == "opened by task end"
    assert activity.check_task_end(ENDED) is None
    assert not activity.waits_for_dock
    activity.start_clean((BASE, 1))
    activity.end_clean(LIVE_TAIL_MAX_SECONDS)
    assert activity.check_task_end(ENDED) == (
        "still closed: task end from before this clean"
    )
    assert activity.waits_for_dock
    activity.stop()
    assert not activity.in_tail
    assert not activity.final_pending
