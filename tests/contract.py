"""Source-agnostic contracts for ``CleanDataSource``.

A future library-backed source reuses these helpers with the same data.

Live timeline: ``make_source`` receives the queued raw pages a source should
serve, in order, and returns a source that supports live timelines.

Records: ``make_source`` receives what the robot's clean summary lists as record
ids and the queued answers to record requests, in order; an exception in the
queue is raised by the request.
"""

from collections.abc import Callable
from typing import Any

import pytest

from custom_components.roborock_dashboard.parsing import (
    CleanRecordParseError,
    CleanTimelineEvent,
)
from custom_components.roborock_dashboard.source import CleanDataSource
from tests.timeline_helpers import BASE, page, stored


def _times(events: list[CleanTimelineEvent]) -> list[int]:
    return [item.time for item in events]


async def assert_live_timeline_contract(
    make_source: Callable[[list[dict[str, Any]]], CleanDataSource],
) -> None:
    # First fetch builds a timeline from scratch.
    timeline = await make_source([page(0, 3)]).live_timeline(None)
    assert timeline.begin == BASE
    assert _times(timeline.events) == [BASE, BASE + 1, BASE + 2]

    # Later fetches append the new events to the stored ones.
    timeline = await make_source([page(10, 5)]).live_timeline(stored(10))
    assert len(timeline.events) == 15
    assert timeline.events[10].time == BASE + 10

    # A new clean (different begin), need_clear and a restart at offset 0 replace;
    # when the answer is only a tail, the source starts over from the beginning.
    new_begin = BASE + 5000
    timeline = await make_source(
        [page(10, 2, begin=new_begin), page(0, 12, begin=new_begin)]
    ).live_timeline(stored(10))
    assert timeline.begin == new_begin
    assert len(timeline.events) == 12
    timeline = await make_source(
        [page(10, 2, need_clear=1), page(0, 12)]
    ).live_timeline(stored(10))
    assert len(timeline.events) == 12
    timeline = await make_source([page(0, 4)]).live_timeline(stored(10))
    assert len(timeline.events) == 4

    # Several pages are combined.
    timeline = await make_source([page(0, 3, more=1), page(3, 2)]).live_timeline(None)
    assert len(timeline.events) == 5

    # An empty response changes nothing.
    current = stored(3)
    assert await make_source([{}]).live_timeline(current) == current
    assert (await make_source([{}]).live_timeline(None)).events == []

    # The previous timeline is never mutated.
    current = stored(10)
    await make_source([page(10, 5)]).live_timeline(current)
    assert len(current.events) == 10


async def assert_record_contract(
    make_source: Callable[[object, list[object]], CleanDataSource],
) -> None:
    # Ids are listed newest first, once each; anything but an int is dropped.
    ids: list[object] = [BASE, BASE + 20, "junk", True, None, BASE + 10, BASE + 20]
    assert make_source(ids, []).record_ids() == [BASE + 20, BASE + 10, BASE]
    assert make_source(None, []).record_ids() == []
    assert make_source([], []).record_ids() == []

    # One record, with the fields the robot reported.
    answer = [{"begin": BASE, "end": BASE + 60, "area": 2_000_000, "clean_times": 2}]
    record = await make_source([BASE], [answer]).record(BASE)
    assert (record.begin, record.end) == (BASE, BASE + 60)
    assert (record.area, record.clean_times) == (2_000_000, 2)

    # A begin that differs from the requested id is not corrected or rejected.
    record = await make_source([BASE], [{"begin": BASE + 2}]).record(BASE)
    assert record.begin == BASE + 2

    # An answer that is no record, and a failed request, raise.
    for junk in ({}, [], "ok", [{"end": BASE}]):
        with pytest.raises(CleanRecordParseError):
            await make_source([BASE], [junk]).record(BASE)
    with pytest.raises(TimeoutError):
        await make_source([BASE], [TimeoutError()]).record(BASE)
