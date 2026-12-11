"""Diagnostic sensors: estimated current draw and Wi-Fi signal."""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfElectricCurrent,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import LcarsConfigEntry
from .entity import LcarsEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: LcarsConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    c = entry.runtime_data
    async_add_entities([CurrentSensor(c), SignalSensor(c)])


class CurrentSensor(LcarsEntity, SensorEntity):
    _attr_translation_key = "current"
    _attr_device_class = SensorDeviceClass.CURRENT
    _attr_native_unit_of_measurement = UnitOfElectricCurrent.MILLIAMPERE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "current")

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.get("info", {}).get("milliamps")


class SignalSensor(LcarsEntity, SensorEntity):
    _attr_translation_key = "signal"
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "signal")

    @property
    def native_value(self) -> int | None:
        info = self.coordinator.data.get("info", {})
        return info.get("rssi") if info.get("mode") == "station" else None
