import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from custom_components.roborock_clean_history.parsing import (
    CleanTimeline,
    CleanTimelineParseError,
    parse_timeline_page,
)
from custom_components.roborock_clean_history.source import (
    CleanDataSource,
    LiveTimelineUnsupported,
    RawCommandSource,
)
from tests.contract import assert_live_timeline_contract

FIXTURE = Path(__file__).parent / "fixtures" / "live_timeline_page.json"
BASE = 1_700_000_000


def event(time: int, raw_type: int = 11) -> dict[str, Any]:
    return {"t": time, "i": raw_type, "e": '{"1":72}'}


def page(
    offset: int,
    count: int,
    *,
    begin: int = BASE,
    more: int = 0,
    need_clear: int = 0,
) -> dict[str, Any]:
    return {
        "begin": begin,
        "from": offset,
        "num": count,
        "more": more,
        "need_clear": need_clear,
        "events": [event(begin + offset + i) for i in range(count)],
    }


def make_api(
    pages: list[dict[str, Any]], **features: Any
) -> tuple[SimpleNamespace, AsyncMock]:
    send = AsyncMock(side_effect=list(pages))
    api = SimpleNamespace(
        command=SimpleNamespace(send=send),
        device_features=SimpleNamespace(**features),
    )
    return api, send


def make_source(pages: list[dict[str, Any]]) -> RawCommandSource:
    api, _ = make_api(pages, is_clean_time_line_supported=True)
    return RawCommandSource(api)


def stored(count: int, begin: int = BASE) -> CleanTimeline:
    parsed = parse_timeline_page(page(0, count, begin=begin))
    return CleanTimeline(begin=parsed.begin, events=list(parsed.events))


def test_unsupported_error_is_a_plain_exception() -> None:
    assert LiveTimelineUnsupported.__bases__ == (Exception,)


def test_protocol_declares_the_stage_two_members() -> None:
    assert {"supports_history", "supports_live"} <= set(CleanDataSource.__annotations__)
    assert callable(CleanDataSource.live_timeline)


async def test_unsupported_source_sends_no_request() -> None:
    api, send = make_api([], is_clean_time_line_supported=False)
    source = RawCommandSource(api)
    assert source.supports_live is False
    with pytest.raises(LiveTimelineUnsupported):
        await source.live_timeline(None)
    send.assert_not_awaited()


async def test_missing_feature_attribute_is_unsupported() -> None:
    api, send = make_api([])
    source = RawCommandSource(api)
    assert source.supports_live is False
    assert source.supports_history is False
    with pytest.raises(LiveTimelineUnsupported):
        await source.live_timeline(None)
    send.assert_not_awaited()


def test_only_true_counts_as_supported() -> None:
    api, _ = make_api(
        [], is_clean_time_line_supported=1, is_clean_history_time_line_supported=True
    )
    source = RawCommandSource(api)
    assert source.supports_live is False
    assert source.supports_history is True


async def test_first_fetch_requests_from_zero() -> None:
    api, send = make_api([page(0, 3)], is_clean_time_line_supported=True)
    timeline = await RawCommandSource(api).live_timeline(None)
    send.assert_awaited_once_with("get_rt_clean_detail", {"type": 0, "from": 0})
    assert timeline.begin == BASE
    assert len(timeline.events) == 3


async def test_fixture_page_parses_into_a_timeline() -> None:
    api, _ = make_api(
        [json.loads(FIXTURE.read_text())], is_clean_time_line_supported=True
    )
    timeline = await RawCommandSource(api).live_timeline(None)
    assert timeline.begin == BASE
    assert len(timeline.events) == 27


async def test_incremental_fetch_appends() -> None:
    api, send = make_api([page(10, 5)], is_clean_time_line_supported=True)
    current = stored(10)
    timeline = await RawCommandSource(api).live_timeline(current)
    send.assert_awaited_once_with("get_rt_clean_detail", {"type": 0, "from": 10})
    assert len(timeline.events) == 15
    assert timeline.events[:10] == current.events


async def test_new_begin_replaces() -> None:
    new_begin = BASE + 5000
    timeline = await make_source([page(10, 2, begin=new_begin)]).live_timeline(
        stored(10)
    )
    assert timeline.begin == new_begin
    assert len(timeline.events) == 2


async def test_need_clear_replaces() -> None:
    timeline = await make_source([page(10, 2, need_clear=1)]).live_timeline(stored(10))
    assert len(timeline.events) == 2


async def test_offset_zero_with_stored_events_replaces() -> None:
    timeline = await make_source([page(0, 4)]).live_timeline(stored(10))
    assert len(timeline.events) == 4


async def test_paging_follows_more_until_done() -> None:
    api, send = make_api(
        [page(0, 3, more=1), page(3, 2)], is_clean_time_line_supported=True
    )
    timeline = await RawCommandSource(api).live_timeline(None)
    assert [call.args[1]["from"] for call in send.await_args_list] == [0, 3]
    assert len(timeline.events) == 5


async def test_paging_stops_at_cap() -> None:
    api, send = make_api(
        [page(i, 1, more=1) for i in range(25)], is_clean_time_line_supported=True
    )
    timeline = await RawCommandSource(api).live_timeline(None)
    assert send.await_count == 20
    assert len(timeline.events) == 20


async def test_empty_response_leaves_state_unchanged() -> None:
    current = stored(3)
    assert await make_source([{}]).live_timeline(current) is current
    empty = await make_source([{}]).live_timeline(None)
    assert empty == CleanTimeline(begin=None, events=[])


async def test_parse_error_propagates() -> None:
    with pytest.raises(CleanTimelineParseError):
        await make_source([{"events": "nope"}]).live_timeline(None)


async def test_send_exception_propagates() -> None:
    api, send = make_api([], is_clean_time_line_supported=True)
    send.side_effect = RuntimeError("boom")
    with pytest.raises(RuntimeError):
        await RawCommandSource(api).live_timeline(None)


async def test_contract_for_raw_source() -> None:
    await assert_live_timeline_contract(make_source)
