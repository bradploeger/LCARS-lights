# Momentary switch handling, debounced.
# Default: short press = next pattern (or on, if the lights are off), long press = on/off.
# LONG_PRESS_POWER = False restores the old layout: short press = on/off, long press = next pattern.
import time
import asyncio
from machine import Pin


async def run(engine, cfg):
    pull = Pin.PULL_UP if cfg.BUTTON_ACTIVE_LOW else Pin.PULL_DOWN
    pin = Pin(cfg.BUTTON_PIN, Pin.IN, pull)
    active = 0 if cfg.BUTTON_ACTIVE_LOW else 1
    long_enabled = cfg.LONG_PRESS_NEXT_PATTERN
    long_ms = cfg.LONG_PRESS_MS
    long_power = getattr(cfg, "LONG_PRESS_POWER", True)

    def short_press():
        if long_power and engine.on:
            engine.step_pattern(1)
        else:
            engine.toggle()

    def long_press():
        if long_power:
            engine.toggle()
        else:
            engine.step_pattern(1)

    stable = pin.value()
    count = 0
    pressed_at = None
    long_fired = False

    while True:
        v = pin.value()
        if v != stable:
            count += 1
            if count >= 3:              # 30 ms of steady signal = real change
                stable = v
                count = 0
                if stable == active:    # pressed
                    pressed_at = time.ticks_ms()
                    long_fired = False
                    if not long_enabled:
                        engine.toggle()
                else:                   # released
                    if long_enabled and pressed_at is not None and not long_fired:
                        short_press()
                    pressed_at = None
        else:
            count = 0

        if (long_enabled and pressed_at is not None and not long_fired
                and time.ticks_diff(time.ticks_ms(), pressed_at) >= long_ms):
            long_press()
            long_fired = True

        await asyncio.sleep_ms(10)
