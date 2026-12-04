"""Config flow for Roborock Dashboard."""

from __future__ import annotations

import logging
from typing import Any

import probatio
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)

from .const import (
    CONF_LIVE_INTERVAL,
    CONF_RETENTION,
    DEFAULT_LIVE_INTERVAL,
    DEFAULT_RETENTION,
    DOMAIN,
    MAX_RETENTION,
    MIN_RETENTION,
    ROBOROCK_DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


def _number(minimum: int, maximum: int, unit: str) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=1,
            mode=NumberSelectorMode.BOX,
            unit_of_measurement=unit,
        )
    )


class DashboardConfigFlow(ConfigFlow, domain=DOMAIN):
    """Confirm-only flow; settings live in the options.

    ``single_config_entry`` in the manifest makes core reject a second entry
    with ``single_instance_allowed`` before this step runs.
    """

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if not self.hass.config_entries.async_entries(ROBOROCK_DOMAIN):
            return self.async_abort(reason="no_roborock")
        if user_input is not None:
            _LOGGER.debug("Creating the Roborock Dashboard entry")
            return self.async_create_entry(title="Roborock Dashboard", data={})
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return DashboardOptionsFlow()


class DashboardOptionsFlow(OptionsFlow):
    """Retention and live refresh interval."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        schema = probatio.Schema(
            {
                probatio.Required(
                    CONF_RETENTION,
                    default=options.get(CONF_RETENTION, DEFAULT_RETENTION),
                ): _number(MIN_RETENTION, MAX_RETENTION, "cleans"),
                probatio.Required(
                    CONF_LIVE_INTERVAL,
                    default=options.get(CONF_LIVE_INTERVAL, DEFAULT_LIVE_INTERVAL),
                ): _number(5, 120, "s"),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
