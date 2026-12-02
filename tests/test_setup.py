from types import SimpleNamespace

from homeassistant.core import HomeAssistant

from custom_components.roborock_clean_history.manager import CleanHistoryManager


def _coordinator(duid: str, device_info: dict | None = None) -> SimpleNamespace:
    return SimpleNamespace(duid=duid, device_info=device_info or {}, config_entry=None)


async def test_manager_name_falls_back_to_duid(hass: HomeAssistant) -> None:
    named = CleanHistoryManager(hass, None, _coordinator("duid1", {"name": "Robo"}))
    unnamed = CleanHistoryManager(hass, None, _coordinator("duid2", {}))
    assert named.device_name == "Robo"
    assert unnamed.device_name == "duid2"
    assert unnamed.duid == "duid2"
