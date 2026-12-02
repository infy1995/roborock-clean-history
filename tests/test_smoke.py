from homeassistant.core import CoreState, HomeAssistant


async def test_hass_fixture_available(hass: HomeAssistant) -> None:
    assert hass.state is CoreState.running
