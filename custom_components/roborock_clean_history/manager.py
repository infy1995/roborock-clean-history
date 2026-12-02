"""Per-vacuum manager attached to a core Roborock V1 coordinator."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN, ROBOROCK_DOMAIN


class CleanHistoryManager:
    """Owns the clean history of one vacuum, read from a core coordinator."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, coordinator: Any
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.coordinator = coordinator
        self.duid: str = coordinator.duid
        self.device_name: str = coordinator.device_info.get("name") or self.duid

    @property
    def device_entry(self) -> dr.DeviceEntry | None:
        """Return the device registered by the core integration."""
        return dr.async_get(self.hass).async_get_device(
            identifiers={(ROBOROCK_DOMAIN, self.duid)}
        )

    async def async_start(self) -> None:
        """Start collecting; hook point for stage 2 (no-op in stage 1)."""

    async def async_stop(self) -> None:
        """Stop collecting; hook point for stage 2 (no-op in stage 1)."""


def async_get_managers(hass: HomeAssistant) -> list[CleanHistoryManager]:
    """Return the managers of all loaded entries of this integration."""
    return [
        manager
        for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        for manager in entry.runtime_data
    ]
