import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.lovelace import LovelaceData
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.resources import (
    ResourceStorageCollection,
    ResourceYAMLCollection,
)
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.roborock_clean_history.card import async_register_card
from custom_components.roborock_clean_history.const import CARD_URL, DOMAIN

MANIFEST = Path(__file__).parents[1] / "custom_components" / DOMAIN / "manifest.json"
VERSION = json.loads(MANIFEST.read_text())["version"]
VERSIONED_URL = f"{CARD_URL}?v={VERSION}"


@pytest.fixture
def static_paths(hass: HomeAssistant):
    """Stand in for static path registration, which cannot be repeated per route."""
    with patch.object(
        hass.http, "async_register_static_paths", AsyncMock()
    ) as register:
        yield register


async def test_registers_resource_once(
    hass: HomeAssistant, lovelace_storage: ResourceStorageCollection, static_paths
) -> None:
    await async_register_card(hass)
    await async_register_card(hass)

    items = lovelace_storage.async_items()
    assert static_paths.await_count == 2
    assert len(items) == 1
    assert items[0]["type"] == "module"
    assert items[0]["url"].startswith(CARD_URL)
    assert items[0]["url"].endswith(VERSION)
    assert items[0]["url"] == VERSIONED_URL


async def test_updates_resource_on_version_change(
    hass: HomeAssistant, lovelace_storage: ResourceStorageCollection, static_paths
) -> None:
    await lovelace_storage.async_load()
    lovelace_storage.loaded = True
    existing = await lovelace_storage.async_create_item(
        {"res_type": "module", "url": f"{CARD_URL}?v=0.0.1"}
    )

    await async_register_card(hass)

    items = lovelace_storage.async_items()
    assert len(items) == 1
    assert items[0]["id"] == existing["id"]
    assert items[0]["url"] == VERSIONED_URL


async def test_keeps_unrelated_resources(
    hass: HomeAssistant, lovelace_storage: ResourceStorageCollection, static_paths
) -> None:
    await lovelace_storage.async_load()
    lovelace_storage.loaded = True
    other = await lovelace_storage.async_create_item(
        {"res_type": "module", "url": "/local/other-card.js"}
    )

    await async_register_card(hass)

    urls = {item["id"]: item["url"] for item in lovelace_storage.async_items()}
    assert urls[other["id"]] == "/local/other-card.js"
    assert VERSIONED_URL in urls.values()
    assert len(urls) == 2


async def test_yaml_resources_fall_back_to_extra_js_url(
    hass: HomeAssistant, static_paths
) -> None:
    hass.data[LOVELACE_DATA] = LovelaceData(
        resource_mode="yaml",
        dashboards={},
        resources=ResourceYAMLCollection([]),
        yaml_dashboards={},
    )
    with patch(
        "custom_components.roborock_clean_history.card.add_extra_js_url"
    ) as add_url:
        await async_register_card(hass)

    add_url.assert_called_once_with(hass, VERSIONED_URL)


async def test_static_path_serves_bundle(
    hass: HomeAssistant, hass_client, tmp_path: Path
) -> None:
    stub = tmp_path / "card.js"
    stub.write_text("// stub roborock-clean-history-card bundle")
    with patch("custom_components.roborock_clean_history.card.BUNDLE_PATH", stub):
        assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client()

    response = await client.get(CARD_URL)

    assert response.status == 200
    assert await response.text() == stub.read_text()
