"""Helpers for the entity tests: set up the integration, find entities."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.roborock_dashboard.const import DOMAIN
from custom_components.roborock_dashboard.manager import VacuumManager

from .test_setup import _announce, _coordinator, _setup_ours

__all__ = [
    "announce",
    "coordinator",
    "entity_id",
    "manager_of",
    "send_manager_added",
    "setup_ours",
]

coordinator = _coordinator
announce = _announce
setup_ours = _setup_ours


def entity_id(hass: HomeAssistant, domain: str, duid: str, key: str) -> str | None:
    """Return the entity id registered for the vacuum's entity, if any."""
    return er.async_get(hass).async_get_entity_id(
        domain, DOMAIN, f"{DOMAIN}_{duid}_{key}"
    )


def manager_of(entry: MockConfigEntry, duid: str) -> VacuumManager:
    return next(m for m in entry.runtime_data if m.duid == duid)


def send_manager_added(
    hass: HomeAssistant, entry: MockConfigEntry, manager: VacuumManager
) -> None:
    async_dispatcher_send(hass, f"{DOMAIN}_manager_added_{entry.entry_id}", manager)
