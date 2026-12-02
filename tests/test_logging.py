import logging
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.roborock.coordinator import (
    RoborockDataUpdateCoordinatorA01,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

import custom_components.roborock_clean_history.card as card_module
from custom_components.roborock_clean_history.card import async_register_card
from custom_components.roborock_clean_history.const import CARD_URL, DOMAIN
from custom_components.roborock_clean_history.manager import short_id

from .test_setup import _announce, _coordinator, _setup_ours

PACKAGE = "custom_components.roborock_clean_history"


@pytest.fixture(autouse=True)
def debug_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger=PACKAGE)


async def test_setup_and_attachment_are_logged(
    hass: HomeAssistant, make_roborock_entry, caplog: pytest.LogCaptureFixture
) -> None:
    core = make_roborock_entry([_coordinator("secret-duid-1234")])
    make_roborock_entry([], state=ConfigEntryState.SETUP_RETRY)
    entry = await _setup_ours(hass)

    assert "core Roborock entries: 2 (loaded: 1)" in caplog.text
    assert (
        f"Attached V1 coordinator ...1234 of core entry {core.entry_id}" in caplog.text
    )
    assert "Manager created for vacuum ...1234" in caplog.text
    assert "Manager for ...1234 started" in caplog.text
    assert "is not loaded" in caplog.text
    assert f"Entry {entry.entry_id} set up with 1 manager(s)" in caplog.text

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert f"Unloading entry {entry.entry_id} (1 manager(s))" in caplog.text
    assert "Manager for ...1234 stopped" in caplog.text
    assert f"Entry {entry.entry_id} unloaded" in caplog.text


async def test_no_loaded_core_entry_warns(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    await _setup_ours(hass)
    assert any(
        r.levelno == logging.WARNING and "No loaded core Roborock entry" in r.message
        for r in caplog.records
    )


async def test_late_coordinators_are_logged(
    hass: HomeAssistant, make_roborock_entry, caplog: pytest.LogCaptureFixture
) -> None:
    core = make_roborock_entry([_coordinator("aaaa1111")])
    await _setup_ours(hass)
    _announce(hass, core, _coordinator("bbbb2222"))
    _announce(
        hass, core, _coordinator("cccc3333", kind=RoborockDataUpdateCoordinatorA01)
    )
    await hass.async_block_till_done()
    assert "announced a new V1 coordinator" in caplog.text
    assert "...2222" in caplog.text
    assert "not V1, ignored" in caplog.text

    vacuum = core.runtime_data.v1[0]
    _announce(hass, core, vacuum)
    await hass.async_block_till_done()
    assert "Coordinator ...1111 already attached; skipping" in caplog.text

    second = MockConfigEntry(domain="roborock")
    await hass.config_entries.async_add(second)
    await hass.async_block_till_done()
    assert f"Core Roborock entry {second.entry_id} added; watching it" in caplog.text


async def test_core_unload_callback_is_logged(
    hass: HomeAssistant, make_roborock_entry, caplog: pytest.LogCaptureFixture
) -> None:
    core = make_roborock_entry([_coordinator("a")])
    entry = await _setup_ours(hass)
    with patch.object(hass.config_entries, "async_schedule_reload"):
        await core._async_process_on_unload(hass)
    assert f"reloading {entry.entry_id}" in caplog.text


async def test_inactive_core_unload_callback_is_logged(
    hass: HomeAssistant, make_roborock_entry, caplog: pytest.LogCaptureFixture
) -> None:
    core = make_roborock_entry([_coordinator("a")])
    entry = await _setup_ours(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await core._async_process_on_unload(hass)
    assert "ignored (we are inactive)" in caplog.text


async def test_options_change_is_logged(
    hass: HomeAssistant, make_roborock_entry, caplog: pytest.LogCaptureFixture
) -> None:
    make_roborock_entry([_coordinator("a")])
    entry = await _setup_ours(hass)
    with patch.object(
        hass.config_entries, "async_reload", AsyncMock(return_value=True)
    ):
        hass.config_entries.async_update_entry(entry, options={"retention_cleans": 50})
        await hass.async_block_till_done()
    assert "changed to {'retention_cleans': 50}; reloading" in caplog.text


async def test_card_registration_is_logged(
    hass: HomeAssistant, lovelace_storage, caplog: pytest.LogCaptureFixture
) -> None:
    with patch.object(hass.http, "async_register_static_paths", AsyncMock()):
        await async_register_card(hass)
        assert "Registering the card resource" in caplog.text
        await async_register_card(hass)
        assert "is already registered" in caplog.text
        item = lovelace_storage.async_items()[0]
        await lovelace_storage.async_update_item(item["id"], {"url": f"{CARD_URL}?v=0"})
        await async_register_card(hass)
        assert "Updating the card resource" in caplog.text


async def test_missing_bundle_warns(
    hass: HomeAssistant, lovelace_storage, caplog: pytest.LogCaptureFixture, tmp_path
) -> None:
    with (
        patch.object(card_module, "BUNDLE_PATH", tmp_path / "missing.js"),
        patch.object(hass.http, "async_register_static_paths", AsyncMock()),
    ):
        await async_register_card(hass)
    assert any(
        r.levelno == logging.WARNING and "Card bundle" in r.message
        for r in caplog.records
    )


async def test_secrets_are_never_logged(
    hass: HomeAssistant, make_roborock_entry, caplog: pytest.LogCaptureFixture
) -> None:
    secret = "SECRET-TOKEN-user@example.com"
    core = make_roborock_entry(
        [_coordinator("duid-0000-ABCD", device_info={"name": "My Robo"})]
    )
    hass.config_entries.async_update_entry(
        core, title=secret, data={"user_data": secret, "token": secret}
    )
    entry = await _setup_ours(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_reload(entry.entry_id)

    assert secret not in caplog.text
    assert "user@example.com" not in caplog.text
    assert "duid-0000-ABCD" not in caplog.text
    assert "My Robo" not in caplog.text
    assert DOMAIN in caplog.text


def test_manager_short_id_hides_the_device_id() -> None:

    assert short_id("abcdefgh1234") == "...1234"


async def test_config_flow_logs(
    hass: HomeAssistant, make_roborock_entry, caplog: pytest.LogCaptureFixture
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["reason"] == "no_roborock"
    assert any(
        r.levelno == logging.WARNING and "no entries" in r.message
        for r in caplog.records
    )

    make_roborock_entry([_coordinator("a")])
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={}
    )
    assert "Creating the Roborock Clean History entry" in caplog.text
    entry = result["result"]

    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        flow["flow_id"], {"retention_cleans": 20, "live_refresh_seconds": 30}
    )
    assert "Options saved:" in caplog.text
