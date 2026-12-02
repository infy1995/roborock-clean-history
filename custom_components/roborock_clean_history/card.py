"""Serve the dashboard card bundle and register it as a Lovelace resource."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import CARD_URL, DOMAIN

BUNDLE_PATH = Path(__file__).parent / "frontend" / "roborock-clean-history-card.js"


async def async_register_card(hass: HomeAssistant) -> None:
    """Serve the bundle and make dashboards load it.

    The resource URL carries the integration version so browsers fetch the new
    bundle after an update. Storage-mode resources are created or updated in
    place; YAML-mode resources cannot be edited, so the module is added to the
    frontend's extra JS URLs instead.
    """
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(BUNDLE_PATH), cache_headers=False)]
    )
    integration = await async_get_integration(hass, DOMAIN)
    url = f"{CARD_URL}?v={integration.version}"

    resources = hass.data[LOVELACE_DATA].resources
    if not isinstance(resources, ResourceStorageCollection):
        add_extra_js_url(hass, url)
        return

    if not resources.loaded:
        await resources.async_load()
        resources.loaded = True

    for item in resources.async_items():
        if item["url"].split("?", 1)[0] != CARD_URL:
            continue
        if item["url"] != url:
            await resources.async_update_item(item["id"], {"url": url})
        return
    await resources.async_create_item({"res_type": "module", "url": url})
