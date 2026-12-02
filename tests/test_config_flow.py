import pytest
import voluptuous as vol
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.roborock_clean_history.const import (
    CONF_LIVE_INTERVAL,
    CONF_RETENTION,
    DOMAIN,
)


async def _start_user_flow(hass: HomeAssistant):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )


async def test_user_flow_creates_entry(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    make_roborock_entry([])
    result = await _start_user_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Roborock Clean History"
    assert result["data"] == {}


async def test_flow_aborts_without_roborock(hass: HomeAssistant) -> None:
    result = await _start_user_flow(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_roborock"


async def test_flow_aborts_when_already_configured_single_instance(
    hass: HomeAssistant, make_roborock_entry
) -> None:
    make_roborock_entry([])
    MockConfigEntry(domain=DOMAIN).add_to_hass(hass)
    result = await _start_user_flow(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def _options_entry(hass: HomeAssistant, options: dict | None = None):
    entry = MockConfigEntry(domain=DOMAIN, options=options or {})
    entry.add_to_hass(hass)
    return entry


async def test_options_flow_saves_values(hass: HomeAssistant) -> None:
    entry = await _options_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    values = {CONF_RETENTION: 50, CONF_LIVE_INTERVAL: 30}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], values
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == values
    assert entry.options == values


async def test_options_flow_defaults(hass: HomeAssistant) -> None:
    entry = await _options_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    defaults = {str(key): key.default() for key in result["data_schema"].schema}
    assert defaults == {CONF_RETENTION: 100, CONF_LIVE_INTERVAL: 15}


async def test_options_flow_defaults_follow_saved_options(hass: HomeAssistant) -> None:
    entry = await _options_entry(hass, {CONF_RETENTION: 40, CONF_LIVE_INTERVAL: 60})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    defaults = {str(key): key.default() for key in result["data_schema"].schema}
    assert defaults == {CONF_RETENTION: 40, CONF_LIVE_INTERVAL: 60}


@pytest.mark.parametrize(
    "values",
    [
        {CONF_RETENTION: 5, CONF_LIVE_INTERVAL: 15},
        {CONF_RETENTION: 1001, CONF_LIVE_INTERVAL: 15},
        {CONF_RETENTION: 100, CONF_LIVE_INTERVAL: 4},
        {CONF_RETENTION: 100, CONF_LIVE_INTERVAL: 121},
    ],
)
async def test_options_flow_rejects_out_of_range(
    hass: HomeAssistant, values: dict
) -> None:
    entry = await _options_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    with pytest.raises(vol.Invalid):
        await hass.config_entries.options.async_configure(result["flow_id"], values)
