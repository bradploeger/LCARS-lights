# Wi-Fi: join the home network, fall back to an access point, keep the link alive
import asyncio
import network
from machine import Pin

try:
    import rp2
except ImportError:
    rp2 = None

_wlan = None


async def connect(cfg, engine):
    global _wlan
    led = Pin("LED", Pin.OUT)
    try:
        if rp2:
            rp2.country(cfg.WIFI_COUNTRY)
        network.hostname(cfg.HOSTNAME)
    except Exception:
        pass

    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    try:
        wlan.config(pm=0xA11140)   # turn off Wi-Fi power saving -> snappier web UI
    except Exception:
        pass
    _wlan = wlan

    if cfg.WIFI_SSID and cfg.WIFI_SSID != "YourNetworkName":
        print("Joining", cfg.WIFI_SSID)
        wlan.connect(cfg.WIFI_SSID, cfg.WIFI_PASSWORD)
        for _ in range(cfg.WIFI_TIMEOUT * 4):
            if wlan.isconnected():
                break
            led.toggle()
            await asyncio.sleep_ms(250)

    if wlan.isconnected():
        led.on()
        ip = wlan.ifconfig()[0]
        engine.mode = "station"
        try:
            engine.rssi = wlan.status("rssi")
        except Exception:
            pass
    else:
        print("Wi-Fi join failed, starting access point", cfg.AP_SSID)
        wlan.active(False)
        ap = network.WLAN(network.AP_IF)
        ap.config(essid=cfg.AP_SSID, password=cfg.AP_PASSWORD)
        ap.active(True)
        _wlan = ap
        ip = ap.ifconfig()[0]
        engine.mode = "access point"
        led.off()
    engine.ip = ip
    print("LCARS LIGHTS ready at http://%s/" % ip)
    return ip


async def keepalive(cfg, engine):
    """reconnect if the router drops us"""
    while True:
        await asyncio.sleep(15)
        w = _wlan
        if w is None or engine.mode != "station":
            continue
        try:
            if w.isconnected():
                engine.rssi = w.status("rssi")
                continue
            print("Wi-Fi lost, reconnecting")
            w.disconnect()
            w.connect(cfg.WIFI_SSID, cfg.WIFI_PASSWORD)
            for _ in range(40):
                if w.isconnected():
                    engine.ip = w.ifconfig()[0]
                    break
                await asyncio.sleep_ms(250)
        except Exception as ex:
            print("keepalive error", ex)


def mac():
    try:
        return network.WLAN(network.STA_IF).config("mac")
    except Exception:
        return b"\x02\x00\x00\x00\x00\x01"
