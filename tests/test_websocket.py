import json
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from custom_components.roborock_dashboard.manager import LiveClean
from custom_components.roborock_dashboard.parsing import (
    CleanTimeline,
    CleanTimelineEventType,
    CleanTimelineField,
)
from custom_components.roborock_dashboard.websocket import live_payload
from tests.entity_helpers import (
    coordinator,
    entity_id,
    manager_of,
    register_core_device,
    setup_ours,
)
from tests.live_helpers import (
    ACTIVE,
    IDLE,
    FakeStatus,
    make_properties_api,
    make_timeline,
    room_event,
    timeline_event,
)
from tests.timeline_helpers import BASE

KEYS = {
    "supports_live",
    "active",
    "state",
    "battery",
    "area_m2",
    "duration_s",
    "begin",
    "room_id",
    "events",
}


@pytest.fixture(autouse=True)
async def real_websocket_api(
    hass: HomeAssistant, real_http: None, mock_dependencies: None
) -> None:
    """Set up the real ``websocket_api`` (conftest only marks it as loaded)."""
    # conftest added it with ``update``, which skips the set's own bookkeeping.
    set.discard(hass.config.components, "websocket_api")
    assert await async_setup_component(hass, "websocket_api", {})


def _vacuum(duid: str, status: FakeStatus | None = None) -> Any:
    vacuum = coordinator(duid)
    vacuum.properties_api = make_properties_api(status)
    return vacuum


def _register_core_vacuum(hass: HomeAssistant, core, duid: str, name: str) -> str:
    """Register core's vacuum entity on the vacuum's device; return its id."""
    device = register_core_device(hass, core, duid, name)
    return (
        er.async_get(hass)
        .async_get_or_create(
            "vacuum",
            "roborock",
            duid,
            suggested_object_id=name.lower(),
            config_entry=core,
            device_id=device.id,
        )
        .entity_id
    )


async def _setup(hass: HomeAssistant, make_roborock_entry, *duids: str):
    core = make_roborock_entry([_vacuum(duid, FakeStatus(**IDLE)) for duid in duids])
    ids = [_register_core_vacuum(hass, core, d, f"Vac {d}") for d in duids]
    entry = await setup_ours(hass)
    return core, entry, ids


async def test_live_returns_payload_for_vacuum_entity(
    hass: HomeAssistant, make_roborock_entry, hass_ws_client
) -> None:
    status = FakeStatus(**ACTIVE, battery=80, clean_area=12_340_000, clean_time=300)
    core = make_roborock_entry([_vacuum("a", status)])
    vacuum_id = _register_core_vacuum(hass, core, "a", "Kitchen")
    entry = await setup_ours(hass)
    manager = manager_of(entry, "a")
    manager.live.timeline = CleanTimeline(
        BASE,
        [
            timeline_event(CleanTimelineEventType.state_change, BASE + 1),
            room_event(CleanTimelineEventType.segment_enter, 16, BASE + 2),
        ],
    )
    manager.live.room_id = 16

    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "roborock_dashboard/live", "entity_id": vacuum_id}
    )
    msg = await client.receive_json()

    assert msg["success"]
    result = msg["result"]
    assert set(result) == KEYS
    assert result["supports_live"] is True
    assert result["active"] is True
    assert result["state"] == "cleaning"
    assert result["battery"] == 80
    assert result["area_m2"] == 12.3
    assert result["duration_s"] == 300
    assert result["begin"] == BASE
    assert result["room_id"] == 16
    assert [e["time"] for e in result["events"]] == [BASE + 1, BASE + 2]
    assert result["events"][1] == {
        "time": BASE + 2,
        "type": "segment_enter",
        "raw_type": int(CleanTimelineEventType.segment_enter),
        "values": {str(int(CleanTimelineField.segment_id)): 16},
    }


async def test_live_accepts_the_core_vacuum_entity_and_our_entities(
    hass: HomeAssistant, make_roborock_entry, hass_ws_client
) -> None:
    _, _, (vacuum_id,) = await _setup(hass, make_roborock_entry, "a")
    ours = [
        entity_id(hass, "event", "a", "clean_timeline"),
        entity_id(hass, "sensor", "a", "last_clean_event"),
    ]
    client = await hass_ws_client(hass)
    for eid in [vacuum_id, *ours]:
        await client.send_json_auto_id(
            {"type": "roborock_dashboard/live", "entity_id": eid}
        )
        msg = await client.receive_json()
        assert msg["success"], eid
        assert set(msg["result"]) == KEYS

async def test_payload_is_json_serializable_and_has_no_raw_dicts() -> None:
    live = LiveClean(
        active=True,
        supports_live=True,
        timeline=CleanTimeline(
            BASE,
            [
                room_event(CleanTimelineEventType.segment_enter, 16),
                timeline_event(CleanTimelineEventType.unknown, BASE, {99: 7}),
            ],
        ),
        state="cleaning",
        battery=50,
        area_m2=1.5,
        duration_s=60,
        room_id=16,
    )
    payload = live_payload(live)
    assert json.loads(json.dumps(payload)) == payload
    for event in payload["events"]:
        assert set(event) == {"time", "type", "raw_type", "values"}
        assert type(event["type"]) is str
        assert all(
            type(k) is str and type(v) is int for k, v in event["values"].items()
        )
    assert payload["events"][1]["type"] == "unknown"
    assert payload["events"][1]["values"] == {"99": 7}


async def test_payload_of_an_empty_clean() -> None:
    assert live_payload(LiveClean()) == {
        "supports_live": False,
        "active": False,
        "state": None,
        "battery": None,
        "area_m2": None,
        "duration_s": None,
        "begin": None,
        "room_id": None,
        "events": [],
    }


