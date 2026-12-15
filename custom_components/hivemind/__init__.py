"""Muse Hivemind: a two-way message link between Home Assistant and Atlas."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, intent
from homeassistant.helpers.typing import ConfigType

from .const import CONF_URL, DOMAIN, INTENT_ASK, INTENT_READ
from .hub import Hub
from .intents import AskAtlasIntent, ReadAtlasIntent

PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
SERVICE_SCHEMA = vol.Schema({vol.Required("message"): cv.string})

type HivemindConfigEntry = ConfigEntry[Hub]


def _hub(hass: HomeAssistant) -> Hub:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise ServiceValidationError("Muse Hivemind is not set up")
    return entries[0].runtime_data


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the two actions."""

    async def send_to_atlas(call: ServiceCall) -> None:
        await _hub(hass).async_send(call.data["message"])

    async def post_to_claude(call: ServiceCall) -> None:
        await _hub(hass).async_receive(call.data["message"])

    hass.services.async_register(DOMAIN, "send_to_atlas", send_to_atlas, SERVICE_SCHEMA)
    hass.services.async_register(DOMAIN, "post_to_claude", post_to_claude, SERVICE_SCHEMA)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: HivemindConfigEntry) -> bool:
    hub = Hub(hass, entry.data[CONF_URL])
    await hub.async_load()
    entry.runtime_data = hub
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    intent.async_register(hass, AskAtlasIntent(hub))
    intent.async_register(hass, ReadAtlasIntent(hub))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HivemindConfigEntry) -> bool:
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        intent.async_remove(hass, INTENT_ASK)
        intent.async_remove(hass, INTENT_READ)
    return unloaded
