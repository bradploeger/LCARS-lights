"""Shared base entity."""
from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import LcarsCoordinator


class LcarsEntity(CoordinatorEntity[LcarsCoordinator]):
    """Ties every entity to the one physical controller."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: LcarsCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        uid = entry.unique_id or entry.entry_id
        info = (coordinator.data or {}).get("info", {})
        self._attr_unique_id = f"{uid}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, uid)},
            connections={(CONNECTION_NETWORK_MAC, uid)} if entry.unique_id else set(),
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=f"Pico W strip ({info.get('leds', '?')} LEDs)",
            sw_version=info.get("version"),
            configuration_url=coordinator.api.base_url + "/",
        )
