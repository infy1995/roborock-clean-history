"""Roborock Clean History: per-clean history on top of the core integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.typing import ConfigType

from .card import async_register_card
from .const import ROBOROCK_DOMAIN
from .manager import CleanHistoryManager

type CleanHistoryConfigEntry = ConfigEntry[list[CleanHistoryManager]]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard card once per Home Assistant start."""
    await async_register_card(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: CleanHistoryConfigEntry
) -> bool:
    """Attach a manager to every V1 coordinator of the loaded core entries."""
    coordinators = []
    active = True

    @callback
    def deactivate() -> None:
        nonlocal active
        active = False

    @callback
    def reload_this_entry() -> None:
        # Core offers no way to remove a callback, so a stale one must be inert:
        # it only acts for the setup that registered it and while we still exist.
        if active and hass.config_entries.async_get_entry(entry.entry_id):
            hass.config_entries.async_schedule_reload(entry.entry_id)

    entry.async_on_unload(deactivate)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))

    for roborock_entry in hass.config_entries.async_entries(ROBOROCK_DOMAIN):
        if roborock_entry.state is not ConfigEntryState.LOADED:
            continue
        coordinators.extend(roborock_entry.runtime_data.v1)
        roborock_entry.async_on_unload(reload_this_entry)

    if not coordinators:
        raise ConfigEntryNotReady("No loaded Roborock vacuums yet")

    managers = [CleanHistoryManager(hass, entry, c) for c in coordinators]
    for manager in managers:
        await manager.async_start()
    entry.runtime_data = managers
    return True


async def _async_options_updated(
    hass: HomeAssistant, entry: CleanHistoryConfigEntry
) -> None:
    """Reload so new options take effect."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: CleanHistoryConfigEntry
) -> bool:
    """Stop all managers."""
    for manager in entry.runtime_data:
        await manager.async_stop()
    return True
