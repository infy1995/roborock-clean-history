from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Allow Home Assistant to load the integration under test."""


@pytest.fixture
def make_roborock_entry(hass: HomeAssistant):
    """Build a loaded core Roborock entry exposing the given v1 coordinators."""

    def _make(coordinators: list[Any]) -> MockConfigEntry:
        entry = MockConfigEntry(domain="roborock", state=ConfigEntryState.LOADED)
        entry.add_to_hass(hass)
        entry.runtime_data = SimpleNamespace(v1=list(coordinators), a01=[], b01=[])
        return entry

    return _make
