from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.roborock_dashboard import async_unload_entry
from custom_components.roborock_dashboard.const import DOMAIN
from custom_components.roborock_dashboard.event import CleanTimelineEventEntity
from custom_components.roborock_dashboard.parsing import (
    CleanTimelineEvent,
    CleanTimelineEventType,
    CleanTimelineField,
)
from tests.entity_helpers import entity_id, manager_of, setup_ours
from tests.live_helpers import room_event
from tests.test_setup import _coordinator
from tests.timeline_helpers import BASE


async def test_entities_created_for_each_manager_on_the_core_device(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    core = make_roborock_entry([_coordinator("a"), _coordinator("b")])
    devices = dr.async_get(hass)
    for duid in ("a", "b"):
        devices.async_get_or_create(
            config_entry_id=core.entry_id, identifiers={("roborock", duid)}
        )
    entry = await setup_ours(hass)

    registry = er.async_get(hass)
    # Home Assistant keeps one device per config entry; ours shares the core
    # identifiers, so both show as one device and no other device appears.
    assert {frozenset(d.identifiers) for d in devices.devices} == {
        frozenset({("roborock", "a")}),
        frozenset({("roborock", "b")}),
    }
    assert len(list(devices.devices)) == 4
    for duid in ("a", "b"):
        entity = registry.async_get(entity_id(hass, "event", duid, "clean_timeline"))
        assert entity.unique_id == f"{DOMAIN}_{duid}_clean_timeline"
        device = devices.async_get(entity.device_id)
        assert device.identifiers == {("roborock", duid)}
        assert device.config_entry_id == entry.entry_id


async def _fire(hass: HomeAssistant, manager, *events: CleanTimelineEvent) -> None:
    manager._notify(tuple(events))
    await hass.async_block_till_done()


async def test_event_entity_fires_only_new_events_in_order(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    make_roborock_entry([_coordinator("a")])
    entry = await setup_ours(hass)
    original = CleanTimelineEventEntity._trigger_event
    with patch.object(
        CleanTimelineEventEntity, "_trigger_event", autospec=True, side_effect=original
    ) as trigger:
        await _fire(
            hass,
            manager_of(entry, "a"),
            room_event(CleanTimelineEventType.segment_enter, 7, BASE),
            room_event(CleanTimelineEventType.segment_clean_start, 7, BASE + 5),
        )
    assert [call.args[1] for call in trigger.call_args_list] == [
        "segment_enter",
        "segment_clean_start",
    ]
    state = hass.states.get(entity_id(hass, "event", "a", "clean_timeline"))
    assert state.attributes["event_type"] == "segment_clean_start"
    assert state.attributes["segment_id"] == 7
    assert state.attributes["time"] == "2023-11-14T22:13:25+00:00"
    assert state.attributes["raw_type"] == 42
    assert state.attributes["battery"] is None
    assert state.attributes["values"] == {str(int(CleanTimelineField.segment_id)): 7}
    assert state.attributes["event_types"] == [t.name for t in CleanTimelineEventType]


async def test_event_entity_unknown_event_type_uses_unknown_name(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    make_roborock_entry([_coordinator("a")])
    entry = await setup_ours(hass)
    odd = CleanTimelineEvent(
        time=BASE,
        event_type=CleanTimelineEventType(9999),
        raw_type=9999,
        values={1: 55},
    )
    await _fire(hass, manager_of(entry, "a"), odd)
    state = hass.states.get(entity_id(hass, "event", "a", "clean_timeline"))
    assert state.attributes["event_type"] == "unknown"
    assert state.attributes["raw_type"] == 9999
    assert state.attributes["battery"] == 55


async def test_event_entity_ignores_status_only_notifications(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    make_roborock_entry([_coordinator("a")])
    entry = await setup_ours(hass)
    manager = manager_of(entry, "a")
    with patch.object(CleanTimelineEventEntity, "_trigger_event") as trigger:
        with patch.object(CleanTimelineEventEntity, "async_write_ha_state") as write:
            manager._notify(())
            await hass.async_block_till_done()
    trigger.assert_not_called()
    write.assert_not_called()
    state = hass.states.get(entity_id(hass, "event", "a", "clean_timeline"))
    assert state.attributes.get("event_type") is None


async def test_event_entity_unregisters_listener_on_unload(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    make_roborock_entry([_coordinator("a")])
    entry = await setup_ours(hass)
    manager = manager_of(entry, "a")
    assert len(manager._listeners) == 1
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert manager._listeners == []


async def test_unload_that_leaves_entities_keeps_managers_running(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    make_roborock_entry([_coordinator("a")])
    entry = await setup_ours(hass)
    with patch.object(
        hass.config_entries, "async_unload_platforms", return_value=False
    ):
        assert not await async_unload_entry(hass, entry)
    assert manager_of(entry, "a")._stopped is False
