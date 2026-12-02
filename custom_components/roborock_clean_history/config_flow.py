"""Config flow for Roborock Clean History."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class CleanHistoryConfigFlow(ConfigFlow, domain=DOMAIN):
    """Single-step flow: the integration has nothing to configure yet."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="Roborock Clean History", data={})
        return self.async_show_form(step_id="user")
