"""Config flow for Roborock Clean History."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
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


class CleanHistoryConfigFlow(ConfigFlow, domain=DOMAIN):
    """Confirm-only flow; settings live in the options.

    ``single_config_entry`` in the manifest makes core reject a second entry
    with ``single_instance_allowed`` before this step runs.
    """

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if not self.hass.config_entries.async_entries(ROBOROCK_DOMAIN):
            _LOGGER.warning(
                "Cannot set up: the core Roborock integration has no entries"
            )
            return self.async_abort(reason="no_roborock")
        if user_input is not None:
            _LOGGER.debug("Creating the Roborock Clean History entry")
            return self.async_create_entry(title="Roborock Clean History", data={})
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return CleanHistoryOptionsFlow()


class CleanHistoryOptionsFlow(OptionsFlow):
    """Retention and live refresh interval."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            _LOGGER.debug("Options saved: %s", user_input)
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_RETENTION,
                    default=options.get(CONF_RETENTION, DEFAULT_RETENTION),
                ): _number(10, 1000, "cleans"),
                vol.Required(
                    CONF_LIVE_INTERVAL,
                    default=options.get(CONF_LIVE_INTERVAL, DEFAULT_LIVE_INTERVAL),
                ): _number(5, 120, "s"),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
