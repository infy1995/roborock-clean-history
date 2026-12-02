"""Early warning when the core Roborock integration changes its internals."""

import importlib
import inspect

import pytest

coordinator_module = pytest.importorskip(
    "homeassistant.components.roborock.coordinator"
)


def test_core_coordinator_exposes_expected_attributes() -> None:
    source = inspect.getsource(coordinator_module.RoborockDataUpdateCoordinator)
    for attribute in ("duid", "device_info", "properties_api"):
        assert attribute in source, f"core coordinator no longer provides {attribute}"
    # The v1 list lives on the runtime_data container, a property in current core.
    assert isinstance(coordinator_module.RoborockCoordinators.v1, property)


def test_core_still_announces_new_coordinators_by_dispatcher_signal() -> None:
    # Core adds coordinators after the entry is loaded and announces each one on
    # this signal; the integration attaches to vacuums through it.
    package = importlib.import_module("homeassistant.components.roborock")
    assert "roborock_coordinator_added_" in inspect.getsource(package)
