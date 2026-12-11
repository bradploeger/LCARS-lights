"""Polling coordinator for LCARS Lights."""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import LcarsApi, LcarsConnectionError
from .const import DOMAIN, SCAN_INTERVAL_SECONDS

_LOGGER = logging.getLogger(__name__)


class LcarsCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Keeps one strip's state fresh (the physical switch can change it)."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: LcarsApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
        )
        self.api = api
        self.patterns: list[dict[str, Any]] = []

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            if not self.patterns:
                self.patterns = await self.api.get_patterns()
            return await self.api.get_state()
        except LcarsConnectionError as err:
            raise UpdateFailed(f"Cannot reach LCARS Lights at {self.api.host}: {err}") from err

    def pattern_by_id(self, pid: str | None) -> dict[str, Any] | None:
        return next((p for p in self.patterns if p["id"] == pid), None)

    def pattern_by_name(self, name: str) -> dict[str, Any] | None:
        return next((p for p in self.patterns if p["name"] == name), None)

    async def async_send(self, changes: dict[str, Any]) -> None:
        """Send changes and publish the device's reply immediately."""
        try:
            new_state = await self.api.set_state(changes)
        except LcarsConnectionError as err:
            raise UpdateFailed(f"Cannot reach LCARS Lights: {err}") from err
        data = dict(self.data or {})
        data.update(new_state)
        self.async_set_updated_data(data)
