"""Roborock Clean History: per-clean history on top of the core integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.typing import ConfigType

from .const import ROBOROCK_DOMAIN
from .manager import CleanHistoryManager

type CleanHistoryConfigEntry = ConfigEntry[list[CleanHistoryManager]]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the integration (stage 1: nothing to register yet)."""
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: CleanHistoryConfigEntry
) -> bool:
    """Attach a manager to every V1 coordinator of the loaded core entries."""
    coordinators = []

    @callback
    def reload_this_entry() -> None:
        hass.config_entries.async_schedule_reload(entry.entry_id)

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


async def async_unload_entry(
    hass: HomeAssistant, entry: CleanHistoryConfigEntry
) -> bool:
    """Stop all managers."""
    for manager in entry.runtime_data:
        await manager.async_stop()
    return True
