"""Raw timeline pages and stored timelines shared by the source tests."""

from typing import Any

from custom_components.roborock_clean_history.parsing import (
    CleanTimeline,
    parse_timeline_page,
)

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


def stored(count: int, begin: int = BASE) -> CleanTimeline:
    parsed = parse_timeline_page(page(0, count, begin=begin))
    return CleanTimeline(begin=parsed.begin, events=list(parsed.events))
