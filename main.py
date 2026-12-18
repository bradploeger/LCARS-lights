# ============================================================
#  LCARS LIGHTS - WS2812B controller for Raspberry Pi Pico W
#  Runs automatically at power-up. Settings live in config.py
#
#  STAR TREK ® and related marks are trademarks of CBS Studios Inc. All rights reserved.
#  LCARS-lights is in no way affiliated with CBS Studios Inc.
#  LCARS was designed by graphic artist Michael Okuda.
# ============================================================
import gc
import time
import asyncio
import machine
try:
    import config
except ImportError:
    print("LCARS LIGHTS: config.py is missing. Copy config.py.example to config.py,")
    print("edit your Wi-Fi details and LED count, and copy it to the Pico.")
    raise SystemExit
from ws2812 import Strip
from engine import Engine
import button
import net
import web
import hue


async def main():
    strip = Strip(config.LED_PIN, config.NUM_LEDS, config.COLOR_ORDER,
                  use_dma=getattr(config, "LED_DMA", True))
    eng = Engine(strip, config)
    asyncio.create_task(eng.run())                 # lights come back immediately
    asyncio.create_task(button.run(eng, config))   # switch works even without Wi-Fi

    await net.connect(config, eng)
    try:
        eng.mac = ":".join("%02x" % b for b in net.mac())
    except Exception:
        pass
    web.init(eng)
    await asyncio.start_server(web.handle, "0.0.0.0", config.HTTP_PORT, backlog=4)
    asyncio.create_task(net.keepalive(config, eng))

    # Alexa: pretend to be a Philips Hue bridge on the home network
    if getattr(config, "ALEXA_ENABLED", False):
        if eng.mode == "station":
            hue.init(eng, config, net.mac())
            asyncio.create_task(hue.ssdp_task())
            if config.HTTP_PORT != 80:
                print("Alexa: WARNING - HTTP_PORT must be 80 for Echo devices to find the lights")
        else:
            print("Alexa: disabled in access-point mode (needs your home Wi-Fi)")

    while True:
        await asyncio.sleep(30)
        gc.collect()


try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("stopped")
except Exception as ex:
    import sys
    sys.print_exception(ex)
    time.sleep(5)
    machine.reset()                                # recover from any crash
