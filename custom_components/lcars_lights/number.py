"""Speed and intensity sliders."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import LcarsConfigEntry
from .entity import LcarsEntity

NUMBERS = (
    # key, api field, min, max, icon
    ("speed", "speed", 1, 100, "mdi:speedometer"),
    ("intensity", "intensity", 0, 255, "mdi:tune-variant"),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LcarsConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(LcarsNumber(entry.runtime_data, *n) for n in NUMBERS)


class LcarsNumber(LcarsEntity, NumberEntity):
    _attr_mode = NumberMode.SLIDER
    _attr_native_step = 1
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, key, field, lo, hi, icon) -> None:
        super().__init__(coordinator, key)
        self._field = field
        self._attr_translation_key = key
        self._attr_native_min_value = lo
        self._attr_native_max_value = hi
        self._attr_icon = icon

    @property
    def native_value(self) -> float | None:
        return self.coordinator.data.get(self._field)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_send({self._field: int(value)})
