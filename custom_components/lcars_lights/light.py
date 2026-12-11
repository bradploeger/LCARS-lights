"""The LED strip as a Home Assistant light, with every pattern as an effect."""
from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import LcarsConfigEntry
from .entity import LcarsEntity


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c))) for c in rgb)


async def async_setup_entry(
    hass: HomeAssistant, entry: LcarsConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([LcarsLight(entry.runtime_data)])


class LcarsLight(LcarsEntity, LightEntity):
    """The strip itself."""

    _attr_name = None  # use the device name
    _attr_color_mode = ColorMode.RGB
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_supported_features = LightEntityFeature.EFFECT

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "light")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data.get("on"))

    @property
    def brightness(self) -> int:
        return int(self.coordinator.data.get("brightness", 128))

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        colors = self.coordinator.data.get("colors") or []
        return _hex_to_rgb(colors[0]) if colors else None

    @property
    def effect_list(self) -> list[str]:
        return [p["name"] for p in self.coordinator.patterns]

    @property
    def effect(self) -> str | None:
        pat = self.coordinator.pattern_by_id(self.coordinator.data.get("pattern"))
        return pat["name"] if pat else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data
        pat = self.coordinator.pattern_by_id(d.get("pattern")) or {}
        colors = d.get("colors") or []
        return {
            "pattern_id": d.get("pattern"),
            "pattern_category": pat.get("cat"),
            "colors_used_by_pattern": pat.get("uses"),
            "secondary_color": colors[1] if len(colors) > 1 else None,
            "tertiary_color": colors[2] if len(colors) > 2 else None,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        changes: dict[str, Any] = {"on": True}
        if ATTR_BRIGHTNESS in kwargs:
            changes["brightness"] = max(1, int(kwargs[ATTR_BRIGHTNESS]))
        if ATTR_EFFECT in kwargs:
            pat = self.coordinator.pattern_by_name(kwargs[ATTR_EFFECT])
            if pat:
                changes["pattern"] = pat["id"]
        if ATTR_RGB_COLOR in kwargs:
            colors = list(self.coordinator.data.get("colors") or ["#ffffff"] * 3)
            colors[0] = _rgb_to_hex(kwargs[ATTR_RGB_COLOR])
            changes["colors"] = colors
            # a colour pick while a self-coloured pattern (rainbow, fire...) runs -> show it solid
            if "pattern" not in changes:
                cur = self.coordinator.pattern_by_id(self.coordinator.data.get("pattern"))
                if cur is None or cur.get("uses", 1) == 0:
                    changes["pattern"] = "solid"
        await self.coordinator.async_send(changes)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_send({"on": False})
