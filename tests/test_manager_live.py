import logging
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from roborock import RoborockInCleaning, RoborockStateCode

from custom_components.roborock_dashboard.const import DOMAIN
from custom_components.roborock_dashboard.manager import (
    LiveClean,
    VacuumManager,
    _room_id,
    is_clean_active,
)
from custom_components.roborock_dashboard.parsing import (
    CleanTimeline,
    CleanTimelineEventType,
)
from tests.live_helpers import (
    ACTIVE,
    FakeStatus,
    make_properties_api,
    room_event,
)

PACKAGE = "custom_components.roborock_dashboard"
DUID = "duid-live-1234"
OPEN = RoborockInCleaning.global_clean_not_complete
DONE = RoborockInCleaning.complete


@pytest.fixture(autouse=True)
def debug_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger=PACKAGE)


def make_manager(
    hass: HomeAssistant,
    status: FakeStatus | None = None,
    *,
    options: dict[str, Any] | None = None,
    live: bool = True,
) -> tuple[VacuumManager, FakeStatus, SimpleNamespace]:
    status = status if status is not None else FakeStatus()
    api = make_properties_api(status, live=live)
    coordinator = SimpleNamespace(duid=DUID, device_info={}, properties_api=api)
    entry = MockConfigEntry(domain=DOMAIN, options=options or {})
    entry.add_to_hass(hass)
    return VacuumManager(hass, entry, coordinator), status, api


def _docked(state: RoborockStateCode, in_cleaning: Any) -> SimpleNamespace:
    return SimpleNamespace(in_cleaning=in_cleaning, state=state)


DOCK_STATES = (
    RoborockStateCode.emptying_the_bin,
    RoborockStateCode.washing_the_mop,
    RoborockStateCode.washing_the_mop_2,
    RoborockStateCode.going_to_wash_the_mop,
    RoborockStateCode.docking,
    RoborockStateCode.returning_home,
)


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (SimpleNamespace(in_cleaning=DONE), False),
        (SimpleNamespace(in_cleaning=None), False),
        (SimpleNamespace(in_cleaning=OPEN), True),
        (
            SimpleNamespace(in_cleaning=RoborockInCleaning.zone_clean_not_complete),
            True,
        ),
        (
            SimpleNamespace(in_cleaning=RoborockInCleaning.segment_clean_not_complete),
            True,
        ),
        # Dock activities belong to a clean only while it is open.
        *((_docked(state, OPEN), True) for state in DOCK_STATES),
        *((_docked(state, DONE), False) for state in DOCK_STATES),
        # Idle, and a state the library does not know.
        (_docked(RoborockStateCode.charging, None), False),
        (_docked(RoborockStateCode.unknown, DONE), False),
        (_docked(RoborockStateCode.unknown, OPEN), True),
        (SimpleNamespace(in_cleaning=DONE, state=None), False),
        (SimpleNamespace(), False),
        (None, False),
    ],
)
def test_active_detection(status: Any, expected: bool) -> None:
    assert is_clean_active(status) is expected


def test_room_id_tracking() -> None:
    enter = CleanTimelineEventType.segment_enter
    start = CleanTimelineEventType.segment_clean_start
    end = CleanTimelineEventType.segment_clean_end
    timeline = CleanTimeline(None, [])
    assert _room_id(timeline) is None
    timeline.events.append(room_event(enter, 6))
    assert _room_id(timeline) == 6
    timeline.events.append(room_event(end, 7))  # another room's end changes nothing
    assert _room_id(timeline) == 6
    timeline.events.append(room_event(end, 6))
    assert _room_id(timeline) is None
    timeline.events.append(room_event(start, 9))
    assert _room_id(timeline) == 9
    timeline.events.append(room_event(enter, 4))  # the latest room wins
    assert _room_id(timeline) == 4
    timeline.events.append(room_event(end, 4))
    assert _room_id(timeline) is None


async def test_state_fields_come_from_status(hass: HomeAssistant) -> None:
    status = FakeStatus(**ACTIVE, battery=57, clean_area=23_456_000, clean_time=1234)
    manager, _, _ = make_manager(hass, status)
    assert manager.live == LiveClean(
        active=True,
        supports_live=True,
        state="cleaning",
        battery=57,
        area_m2=23.5,
        duration_s=1234,
    )


async def test_idle_robot_with_empty_status_has_empty_fields(
    hass: HomeAssistant,
) -> None:
    manager, _, _ = make_manager(hass, live=False)
    assert manager.live == LiveClean()
    assert manager.live.timeline.events == []


async def test_status_updates_change_the_live_fields(hass: HomeAssistant) -> None:
    manager, status, _ = make_manager(hass)
    await manager.async_start()
    status.update(**ACTIVE, battery=80, clean_area=1_000_000, clean_time=60)
    assert manager.live.active is True
    assert (manager.live.battery, manager.live.area_m2) == (80, 1.0)
    assert (manager.live.duration_s, manager.live.state) == (60, "cleaning")
    await manager.async_stop()


async def test_option_float_interval_is_cast_and_clamped(hass: HomeAssistant) -> None:
    def interval(options: dict[str, Any]) -> int:
        return make_manager(hass, options=options)[0].live_interval

    assert interval({}) == 15
    assert interval({"live_refresh_seconds": 15.0}) == 15
    assert interval({"live_refresh_seconds": 30.0}) == 30
    assert interval({"live_refresh_seconds": 1}) == 5
    assert interval({"live_refresh_seconds": 500}) == 120
    assert interval({"live_refresh_seconds": None}) == 15
    assert interval({"live_refresh_seconds": "soon"}) == 15


async def test_start_subscribes_and_stop_unsubscribes(hass: HomeAssistant) -> None:
    manager, status, _ = make_manager(hass)
    await manager.async_start()
    assert len(status.callbacks) == 1
    await manager.async_stop()
    assert status.callbacks == []
    assert status.unsubscribed == 1


async def test_stop_is_idempotent_and_safe_before_start(hass: HomeAssistant) -> None:
    manager, status, _ = make_manager(hass)
    await manager.async_stop()
    await manager.async_stop()
    await manager.async_start()  # a stopped manager never subscribes again
    assert status.callbacks == []
    assert status.unsubscribed == 0

    other, other_status, _ = make_manager(hass)
    await other.async_start()
    await other.async_stop()
    await other.async_stop()
    assert other_status.unsubscribed == 1


async def test_status_update_after_stop_is_ignored(hass: HomeAssistant) -> None:
    manager, status, _ = make_manager(hass)
    await manager.async_start()
    callback = status.callbacks[0]
    await manager.async_stop()
    status.state = RoborockStateCode.cleaning
    callback()
    assert manager.live.state is None


async def test_status_errors_never_reach_core(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    manager, status, _ = make_manager(hass)
    await manager.async_start()
    status.state = "not an enum"  # has no ``name``: reading the fields fails
    status.callbacks[0]()  # does not raise
    assert "Status update of ...1234 ignored: AttributeError" in caplog.text
    assert [r for r in caplog.records if r.levelno >= logging.WARNING] == []
    await manager.async_stop()


async def test_listener_removed_on_unsubscribe(hass: HomeAssistant) -> None:
    manager, _, _ = make_manager(hass)
    remove = manager.add_live_listener(lambda *args: None)
    other = manager.add_live_listener(lambda *args: None)
    assert len(manager._listeners) == 2
    remove()
    remove()  # removing twice is harmless
    assert len(manager._listeners) == 1
    other()
    assert manager._listeners == []
