"""Source-agnostic contract for ``CleanDataSource.live_timeline``.

``make_source`` receives the queued raw pages a source should serve, in order,
and returns a source that supports live timelines. A future library-backed
source reuses this helper with the same fixtures.
"""

from collections.abc import Callable
from typing import Any

from custom_components.roborock_clean_history.parsing import CleanTimelineEvent
from custom_components.roborock_clean_history.source import CleanDataSource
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
