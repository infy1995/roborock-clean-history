"""Roborock Clean History: per-clean history on top of the core integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.typing import ConfigType

from .card import async_register_card
from .const import DOMAIN, ROBOROCK_DOMAIN, SIGNAL_COORDINATOR_ADDED
from .manager import CleanHistoryManager

type CleanHistoryConfigEntry = ConfigEntry[list[CleanHistoryManager]]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard card once per Home Assistant start."""
    await async_register_card(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: CleanHistoryConfigEntry
) -> bool:
    """Attach a manager to every V1 coordinator of the core Roborock entries.

    Core creates its coordinators in background tasks after an entry is loaded
    and announces each one on a dispatcher signal. So this listens to every core
    entry (loaded or not, present now or added later) and attaches a manager
    to each V1 coordinator, both the ones that exist now and the ones that follow.
    """
    if not any(
        core_entry.state is ConfigEntryState.LOADED
        for core_entry in hass.config_entries.async_entries(ROBOROCK_DOMAIN)
    ):
        raise ConfigEntryNotReady("No loaded Roborock entry yet")

    managers: list[CleanHistoryManager] = []
    reload_on_unload: set[str] = set()
    active = True

    @callback
    def deactivate() -> None:
        nonlocal active
        active = False

    @callback
    def reload_this_entry() -> None:
        # Core offers no way to remove an on-unload callback (the dispatcher
        # connections above are removed by our own unload), so a stale one must be
        # inert: it only acts for the setup that registered it and while we exist.
        if active and hass.config_entries.async_get_entry(entry.entry_id):
            hass.config_entries.async_schedule_reload(entry.entry_id)

    async def attach(core_entry: ConfigEntry, coordinator: Any) -> None:
        if any(m.duid == coordinator.duid for m in managers):
            return
        if core_entry.entry_id not in reload_on_unload:
            # The managers of an unloaded core entry hold dead coordinators.
            reload_on_unload.add(core_entry.entry_id)
            core_entry.async_on_unload(reload_this_entry)
        manager = CleanHistoryManager(hass, entry, coordinator)
        managers.append(manager)
        await manager.async_start()

    def watch(core_entry: ConfigEntry) -> None:
        async def coordinator_added(coordinator: Any) -> None:
            if coordinator in core_entry.runtime_data.v1:
                await attach(core_entry, coordinator)

        entry.async_on_unload(
            async_dispatcher_connect(
                hass,
                SIGNAL_COORDINATOR_ADDED.format(core_entry.entry_id),
                coordinator_added,
            )
        )

    @callback
    def config_entry_changed(change: ConfigEntryChange, changed: ConfigEntry) -> None:
        if change is ConfigEntryChange.ADDED and changed.domain == ROBOROCK_DOMAIN:
            watch(changed)

    entry.runtime_data = managers
    entry.async_on_unload(deactivate)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    entry.async_on_unload(
        async_dispatcher_connect(
            hass, SIGNAL_CONFIG_ENTRY_CHANGED, config_entry_changed
        )
    )

    existing = list(hass.config_entries.async_entries(ROBOROCK_DOMAIN))
    for core_entry in existing:
        watch(core_entry)
    for core_entry in existing:
        if core_entry.state is ConfigEntryState.LOADED:
            for coordinator in core_entry.runtime_data.v1:
                await attach(core_entry, coordinator)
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
