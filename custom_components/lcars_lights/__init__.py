"""LCARS Lights: Raspberry Pi Pico W WS2812B controller.

STAR TREK (R) and related marks are trademarks of CBS Studios Inc. All rights reserved.
LCARS-lights is in no way affiliated with CBS Studios Inc.
LCARS was designed by graphic artist Michael Okuda.
"""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import LcarsApi
from .coordinator import LcarsCoordinator

PLATFORMS = [Platform.LIGHT, Platform.NUMBER, Platform.SENSOR]

type LcarsConfigEntry = ConfigEntry[LcarsCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: LcarsConfigEntry) -> bool:
    """Set up one LCARS Lights controller."""
    api = LcarsApi(async_get_clientsession(hass), entry.data[CONF_HOST])
    coordinator = LcarsCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LcarsConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
