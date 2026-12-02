from unittest.mock import AsyncMock, Mock, patch

from homeassistant.components.roborock.coordinator import (
    RoborockB01Q7UpdateCoordinator,
    RoborockB01Q10UpdateCoordinator,
    RoborockDataUpdateCoordinator,
    RoborockDataUpdateCoordinatorA01,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.roborock_clean_history.const import DOMAIN
from custom_components.roborock_clean_history.manager import (
    CleanHistoryManager,
    async_get_managers,
)


def _coordinator(
    duid: str,
    device_info: dict | None = None,
    kind: type = RoborockDataUpdateCoordinator,
) -> Mock:
    """Return a stand-in that core's ``isinstance`` checks accept as ``kind``."""
    return Mock(spec=kind, duid=duid, device_info=device_info or {})


async def _setup_ours(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_manager_name_falls_back_to_duid(hass: HomeAssistant) -> None:
    named = CleanHistoryManager(hass, None, _coordinator("duid1", {"name": "Robo"}))
    unnamed = CleanHistoryManager(hass, None, _coordinator("duid2", {}))
    assert named.device_name == "Robo"
    assert unnamed.device_name == "duid2"
    assert unnamed.duid == "duid2"


async def test_setup_creates_one_manager_per_v1_coordinator(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    make_roborock_entry([_coordinator("a"), _coordinator("b")])
    entry = await _setup_ours(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert len(entry.runtime_data) == 2
    assert [m.duid for m in async_get_managers(hass)] == ["a", "b"]


async def test_setup_without_roborock_entry_is_not_ready(hass: HomeAssistant) -> None:
    entry = await _setup_ours(hass)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_only_v1_coordinators_are_used(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    make_roborock_entry(
        [
            _coordinator("a"),
            _coordinator("wet_dry", kind=RoborockDataUpdateCoordinatorA01),
            _coordinator("q7", kind=RoborockB01Q7UpdateCoordinator),
            _coordinator("q10", kind=RoborockB01Q10UpdateCoordinator),
        ]
    )
    entry = await _setup_ours(hass)
    assert [m.duid for m in entry.runtime_data] == ["a"]


async def test_reload_when_roborock_entry_reloads(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    roborock_entry = make_roborock_entry([_coordinator("a")])
    entry = await _setup_ours(hass)
    with patch.object(
        hass.config_entries, "async_reload", AsyncMock(return_value=True)
    ) as reload_mock:
        await roborock_entry._async_process_on_unload(hass)
        await hass.async_block_till_done()
    reload_mock.assert_awaited_once_with(entry.entry_id)


async def test_unload_stops_managers(hass: HomeAssistant, make_roborock_entry) -> None:
    make_roborock_entry([_coordinator("a"), _coordinator("b")])
    entry = await _setup_ours(hass)
    managers = list(entry.runtime_data)
    with patch.object(CleanHistoryManager, "async_stop", AsyncMock()) as stop_mock:
        assert await hass.config_entries.async_unload(entry.entry_id)
    assert stop_mock.await_count == len(managers)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_device_entry_resolves_core_device(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    roborock_entry = make_roborock_entry([_coordinator("duid1")])
    manager = CleanHistoryManager(hass, None, _coordinator("duid1"))
    assert manager.device_entry is None

    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=roborock_entry.entry_id,
        identifiers={("roborock", "duid1")},
    )
    assert manager.device_entry == device


async def test_non_loaded_roborock_entry_is_skipped(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    class Untouchable:
        @property
        def v1(self):
            raise AssertionError("runtime_data of a non-loaded entry was read")

    broken = MockConfigEntry(domain="roborock", state=ConfigEntryState.SETUP_ERROR)
    broken.add_to_hass(hass)
    broken.runtime_data = Untouchable()
    make_roborock_entry([_coordinator("a")])

    entry = await _setup_ours(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert [m.duid for m in entry.runtime_data] == ["a"]


async def test_core_unload_after_our_unload_schedules_nothing(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    roborock_entry = make_roborock_entry([_coordinator("a")])
    entry = await _setup_ours(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)

    with patch.object(
        hass.config_entries, "async_reload", AsyncMock(return_value=True)
    ) as reload_mock:
        await roborock_entry._async_process_on_unload(hass)
        await hass.async_block_till_done()
    reload_mock.assert_not_awaited()


async def test_core_unload_after_our_removal_schedules_nothing(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    roborock_entry = make_roborock_entry([_coordinator("a")])
    entry = await _setup_ours(hass)
    # Keep the callback live as if the entry vanished without unloading cleanly.
    await hass.config_entries.async_remove(entry.entry_id)

    with patch.object(
        hass.config_entries, "async_reload", AsyncMock(return_value=True)
    ) as reload_mock:
        await roborock_entry._async_process_on_unload(hass)
        await hass.async_block_till_done()
    reload_mock.assert_not_awaited()


async def test_repeated_reloads_do_not_stack_core_callbacks(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    roborock_entry = make_roborock_entry([_coordinator("a")])
    entry = await _setup_ours(hass)
    for _ in range(3):
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    with patch.object(
        hass.config_entries, "async_reload", AsyncMock(return_value=True)
    ) as reload_mock:
        await roborock_entry._async_process_on_unload(hass)
        await hass.async_block_till_done()
    reload_mock.assert_awaited_once_with(entry.entry_id)


async def test_options_change_reloads_entry(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    make_roborock_entry([_coordinator("a")])
    entry = await _setup_ours(hass)
    with patch.object(
        hass.config_entries, "async_reload", AsyncMock(return_value=True)
    ) as reload_mock:
        hass.config_entries.async_update_entry(entry, options={"retention_cleans": 50})
        await hass.async_block_till_done()
    reload_mock.assert_awaited_once_with(entry.entry_id)


async def test_unchanged_options_do_not_reload(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    make_roborock_entry([_coordinator("a")])
    entry = await _setup_ours(hass)
    with patch.object(
        hass.config_entries, "async_reload", AsyncMock(return_value=True)
    ) as reload_mock:
        hass.config_entries.async_update_entry(entry, options=dict(entry.options))
        await hass.async_block_till_done()
    reload_mock.assert_not_awaited()
