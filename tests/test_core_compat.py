"""Early warning when the core Roborock integration changes its internals."""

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
