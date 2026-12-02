"""Websocket commands that serve the live clean to the dashboard card."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import ROBOROCK_DOMAIN, SIGNAL_MANAGER_ADDED
from .manager import LiveClean, VacuumManager, async_get_managers

_LOGGER = logging.getLogger(__name__)

COMMAND_LIVE = "roborock_dashboard/live"
COMMAND_SUBSCRIBE_LIVE = "roborock_dashboard/subscribe_live"


def live_payload(live: LiveClean) -> dict[str, Any]:
    """Return the live clean as plain JSON: no device ids, no raw device dicts."""
    return {
        "supports_live": live.supports_live,
        "active": live.active,
        "state": live.state,
        "battery": live.battery,
        "area_m2": live.area_m2,
        "duration_s": live.duration_s,
        "begin": live.timeline.begin,
        "room_id": live.room_id,
        "events": [
            {
                "time": event.time,
                "type": event.event_type.name,
                "raw_type": event.raw_type,
                "values": {str(int(key)): value for key, value in event.values.items()},
            }
            for event in live.timeline.events
        ],
    }


@callback
def _find_manager(hass: HomeAssistant, entity_id: str) -> VacuumManager | None:
    """Return the manager of the vacuum the entity belongs to.

    The entity may be core's vacuum entity or one of ours: both sit on the
    vacuum's device, whose Roborock identifier is the device id of the vacuum.
    """
    entity = er.async_get(hass).async_get(entity_id)
    if entity is None or entity.device_id is None:
        return None
    device = dr.async_get(hass).async_get(entity.device_id)
    if device is None:
        return None
    duids = {
        identifier[1]
        for identifier in device.identifiers
        if identifier[0] == ROBOROCK_DOMAIN
    }
    return next((m for m in async_get_managers(hass) if m.duid in duids), None)


def _require_manager(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> VacuumManager | None:
    manager = _find_manager(hass, msg["entity_id"])
    if manager is None:
        _LOGGER.debug("No vacuum found for %s", msg["entity_id"])
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_FOUND, "Vacuum not found"
        )
    return manager


@websocket_api.websocket_command(
    {vol.Required("type"): COMMAND_LIVE, vol.Required("entity_id"): cv.entity_id}
)
@websocket_api.async_response
async def ws_live(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send the live clean of a vacuum once."""
    manager = _require_manager(hass, connection, msg)
    if manager is not None:
        connection.send_result(msg["id"], live_payload(manager.live))


@websocket_api.websocket_command(
    {
        vol.Required("type"): COMMAND_SUBSCRIBE_LIVE,
        vol.Required("entity_id"): cv.entity_id,
    }
)
@websocket_api.async_response
async def ws_subscribe_live(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send the live clean now and again on every update, until cancelled."""
    manager = _require_manager(hass, connection, msg)
    if manager is None:
        return
    msg_id = msg["id"]
    # The listener moves to the manager that replaces this one after a reload
    # (options change, core entry reload): the same config entry announces it.
    # Limitation: a manager that stops and is not replaced does not tell its
    # listeners, so a subscriber then keeps its last payload until the card
    # resubscribes; the card should resubscribe when the connection drops.
    current = manager
    remove_listener = manager.add_live_listener(lambda live, _events: push(live))

    @callback
    def push(live: LiveClean) -> None:
        connection.send_message(websocket_api.event_message(msg_id, live_payload(live)))

    @callback
    def manager_added(added: VacuumManager) -> None:
        nonlocal current, remove_listener
        if added.duid != manager.duid or added is current:
            return
        remove_listener()
        current = added
        remove_listener = added.add_live_listener(lambda live, _events: push(live))
        push(added.live)

    remove_dispatcher = async_dispatcher_connect(
        hass, SIGNAL_MANAGER_ADDED.format(manager.entry.entry_id), manager_added
    )

    @callback
    def unsubscribe() -> None:
        remove_dispatcher()
        remove_listener()

    connection.subscriptions[msg_id] = unsubscribe
    connection.send_result(msg_id)
    push(manager.live)


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the commands (once per Home Assistant start)."""
    websocket_api.async_register_command(hass, ws_live)
    websocket_api.async_register_command(hass, ws_subscribe_live)
