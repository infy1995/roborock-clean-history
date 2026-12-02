"""Shared base for the entities of one vacuum, fed by its manager."""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Callable

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DashboardConfigEntry
from .const import DOMAIN, ROBOROCK_DOMAIN, SIGNAL_MANAGER_ADDED
from .manager import LiveClean, VacuumManager
from .parsing import CleanTimelineEvent


class DashboardEntity(Entity):
    """An entity on the core device of a vacuum that follows its live listener."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager: VacuumManager, key: str) -> None:
        self._manager = manager
        self._attr_unique_id = f"{DOMAIN}_{manager.duid}_{key}"
        self._attr_translation_key = key
        # The device belongs to the core integration; only attach to it.
        self._attr_device_info = DeviceInfo(
            identifiers={(ROBOROCK_DOMAIN, manager.duid)}
        )

    async def async_added_to_hass(self) -> None:
        """Listen to the manager until the entity is removed."""
        self.async_on_remove(self._manager.add_live_listener(self._handle_live))

    @abstractmethod
    @callback
    def _handle_live(
        self, live: LiveClean, events: tuple[CleanTimelineEvent, ...]
    ) -> None:
        """Take a live update; ``events`` is empty for a status-only change."""


@callback
def async_add_manager_entities(
    hass: HomeAssistant,
    entry: DashboardConfigEntry,
    async_add_entities: AddEntitiesCallback,
    factory: Callable[[VacuumManager], list[Entity]],
) -> None:
    """Add entities for the managers that exist and for those attached later.

    A manager is only ever handled once, however often it is announced.
    """
    handled: set[str] = set()

    @callback
    def add(managers: list[VacuumManager]) -> None:
        new = [m for m in managers if m.duid not in handled]
        handled.update(m.duid for m in new)
        if new:
            async_add_entities([e for m in new for e in factory(m)])

    @callback
    def manager_added(manager: VacuumManager) -> None:
        add([manager])

    add(entry.runtime_data)
    entry.async_on_unload(
        async_dispatcher_connect(
            hass, SIGNAL_MANAGER_ADDED.format(entry.entry_id), manager_added
        )
    )
