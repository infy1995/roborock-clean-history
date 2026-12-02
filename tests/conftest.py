from types import SimpleNamespace
from typing import Any

import homeassistant.components.roborock  # noqa: F401  (starts the rate-limiter thread early)
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Allow Home Assistant to load the integration under test."""


DEPENDENCIES = ("roborock", "http", "frontend", "lovelace", "websocket_api")


@pytest.fixture(autouse=True)
def mock_dependencies(hass: HomeAssistant) -> None:
    """Mark the manifest dependencies as already set up.

    The real components need packages the test plugin lacks (for example
    ``hass_frontend``) or a real Roborock account, so tests treat them as loaded.
    Tests that need a real component can set it up themselves.
    """
    hass.config.components.update(DEPENDENCIES)


@pytest.fixture
def make_roborock_entry(hass: HomeAssistant):
    """Build a loaded core Roborock entry exposing the given v1 coordinators."""

    def _make(coordinators: list[Any]) -> MockConfigEntry:
        entry = MockConfigEntry(domain="roborock", state=ConfigEntryState.LOADED)
        entry.add_to_hass(hass)
        entry.runtime_data = SimpleNamespace(v1=list(coordinators), a01=[], b01=[])
        return entry

    return _make
