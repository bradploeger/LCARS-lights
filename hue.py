# ============================================================
#  LCARS LIGHTS - Amazon Alexa support (local Philips Hue bridge emulation)
#
#  The Echo finds Hue bridges on the local network with SSDP (UPnP)
#  multicast, then talks to them over plain HTTP on port 80. This module
#  answers that discovery and implements the small part of the Hue v1 API
#  that Alexa uses. Nothing goes through the cloud.
#
#  Devices exposed to Alexa:
#    light 1      ALEXA_NAME   colour light: on/off, brightness, colour, white temp
#    lights 2..n  ALEXA_PATTERNS  each one switches the strip to a pattern
# ============================================================
import json
import math
import socket
import time
import asyncio
import patterns
from colors import hsv_spectrum, to_hex

SSDP_ADDR = "239.255.255.250"
SSDP_PORT = 1900
USERNAME = "lcarslights0000000000000000000000000001"

_e = None
_cfg = None
_mac = b"\x00\x00\x00\x00\x00\x00"
_devices = []           # [(name, pattern_id or None)]
_light = {"hue": 0, "sat": 0, "ct": 370, "xy": [0.3127, 0.329], "mode": "hs"}
_recent = []            # last few Alexa commands, newest first: [ticks, device, text]
_burst = [None, None, set()]   # [ticks of last "on", pattern before the burst, devices]
last_search = None      # ticks of the last discovery request from an Echo
last_api = None         # ticks of the last Hue API call
searches = 0


def init(engine, cfg, mac):
    global _e, _cfg, _mac, _devices
    _e = engine
    _cfg = cfg
    if mac and len(mac) == 6:
        _mac = bytes(mac)
    _devices = [(cfg.ALEXA_NAME, None)]
    for name, pid in getattr(cfg, "ALEXA_PATTERNS", [])[:14]:
        if patterns.get(pid):
            _devices.append((name, pid))
        else:
            print("Alexa: unknown pattern id", pid, "- skipped")


def enabled():
    return _e is not None


def status():
    now = time.ticks_ms()

    def ago(t):
        return -1 if t is None else time.ticks_diff(now, t) // 1000
    return {"devices": len(_devices), "names": [d[0] for d in _devices],
            "last_search": ago(last_search), "last_api": ago(last_api),
            "searches": searches,
            "recent": [{"ago": ago(r[0]), "device": r[1], "cmd": r[2]} for r in _recent]}


def _describe(body):
    parts = []
    if "on" in body:
        parts.append("on" if body["on"] else "off")
    if "bri" in body:
        parts.append("%d%%" % (int(body["bri"]) * 100 // 254))
    if "hue" in body or "xy" in body:
        parts.append("color")
    if "ct" in body:
        parts.append("white")
    return " ".join(parts) or "?"


def _log(name, body):
    _recent.insert(0, [time.ticks_ms(), name, _describe(body)])
    del _recent[8:]


# ------------------------------------------------------------ identifiers
def _mac_hex(sep=""):
    return sep.join("%02x" % b for b in _mac)


def _bridge_id():
    m = _mac_hex().upper()
    return m[:6] + "FFFE" + m[6:]


def _light_id(idx):
    # unique across emulators on the same network (same scheme as Espalexa)
    m = _mac
    return (m[3] << 20) | (m[4] << 12) | (m[5] << 4) | (idx & 0xF)


def _decode_id(s):
    try:
        v = int(s)
    except ValueError:
        return None
    idx = v & 0xF
    if v >> 4 == _light_id(0) >> 4 and 1 <= idx <= len(_devices):
        return idx - 1
    if 1 <= v <= len(_devices):          # plain 1..n also accepted
        return v - 1
    return None


def _unique_id(idx):
    return "%s:00:11-%02x" % (_mac_hex(":"), idx)


# ------------------------------------------------------------ colour maths
def _clamp8(v):
    v = int(v)
    return 0 if v < 0 else 255 if v > 255 else v


def _kelvin_rgb(k):
    t = k / 100.0
    if t <= 66:
        r = 255
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    else:
        r = 329.698727446 * ((t - 60) ** -0.1332047592)
        g = 288.1221695283 * ((t - 60) ** -0.0755148492)
        b = 255
    return (_clamp8(r) << 16) | (_clamp8(g) << 8) | _clamp8(b)


def _xy_rgb(x, y):
    if y <= 0:
        return 0xFFFFFF
    z = 1.0 - x - y
    X = x / y
    Z = z / y
    r = X * 1.656492 - 0.354851 - Z * 0.255038
    g = -X * 0.707196 + 1.655397 + Z * 0.036152
    b = X * 0.051713 - 0.121364 + Z * 1.011530
    m = max(r, g, b, 1e-6)
    out = []
    for v in (r / m, g / m, b / m):    # LEDs are linear, so no gamma curve
        out.append(_clamp8(max(0.0, v) * 255))
    return (out[0] << 16) | (out[1] << 8) | out[2]


# ------------------------------------------------------------ Hue JSON
def _bri():
    return min(254, max(1, _e.brightness))


def _light_json(idx):
    name, pid = _devices[idx]
    on = _e.on if pid is None else (_e.on and _e.pid == pid)
    d = {
        "state": {"on": on, "bri": _bri(), "alert": "none", "mode": "homeautomation",
                  "reachable": True},
        "name": name,
        "manufacturername": "Philips",
        "uniqueid": _unique_id(idx + 1),
        "swversion": "lcars-1.0",
    }
    if pid is None:
        d["state"].update({"hue": _light["hue"], "sat": _light["sat"], "effect": "none",
                           "xy": _light["xy"], "ct": _light["ct"], "colormode": _light["mode"]})
        d.update({"type": "Extended color light", "modelid": "LCT015", "productname": "E4"})
    else:
        d.update({"type": "Dimmable light", "modelid": "LWB010", "productname": "E1"})
    return d


def _all_lights():
    return {str(_light_id(i + 1)): _light_json(i) for i in range(len(_devices))}


def _set_state(idx, body):
    name, pid = _devices[idx]
    lid = _light_id(idx + 1)
    changes = {}
    ok = []
    _log(name, body)

    # Alexa groups: "turn on <group>" switches every device in the group on
    # within a second or two. Without this, whichever pattern device happens
    # to be processed last would win. If two or more pattern devices are
    # switched on in one burst, keep the pattern that was running before.
    now = time.ticks_ms()
    if body.get("on") is True:
        if _burst[0] is None or time.ticks_diff(now, _burst[0]) > 2000:
            _burst[1] = _e.pid
            _burst[2] = set()
        _burst[0] = now
        _burst[2].add(idx)

    if "bri" in body:
        changes["brightness"] = max(1, min(255, int(body["bri"])))
    color = None
    if pid is None:
        if "hue" in body or "sat" in body:
            _light["hue"] = int(body.get("hue", _light["hue"]))
            _light["sat"] = int(body.get("sat", _light["sat"]))
            _light["mode"] = "hs"
            color = hsv_spectrum(_light["hue"] * 255 // 65535, min(255, _light["sat"]), 255)
        elif "xy" in body:
            _light["xy"] = [float(body["xy"][0]), float(body["xy"][1])]
            _light["mode"] = "xy"
            color = _xy_rgb(*_light["xy"])
        elif "ct" in body:
            _light["ct"] = max(153, min(500, int(body["ct"])))
            _light["mode"] = "ct"
            color = _kelvin_rgb(1000000 // _light["ct"])
    if color is not None:
        changes["color"] = to_hex(color)
        cur = patterns.get(_e.pid)
        if cur is None or cur.uses == 0:       # pattern ignores colours -> show it solid
            changes["pattern"] = "solid"
        changes["on"] = True

    if "on" in body:
        want = bool(body["on"])
        if pid is None:
            changes["on"] = want
        elif want:
            changes["pattern"] = pid
            changes["on"] = True
        elif _e.pid == pid:                    # "turn off red alert" only if it's running
            changes["on"] = False
    elif pid is not None and "bri" in body:
        changes["pattern"] = pid
        changes["on"] = True

    if changes:
        _e.apply(changes)
    # Only a burst with two or more *pattern* devices is a group. "Strip Lights"
    # plus one pattern device (Alexa sometimes sends both for one request)
    # still switches to that pattern.
    if body.get("on") is True and _burst[1] and _e.pid != _burst[1]:
        if sum(1 for i in _burst[2] if _devices[i][1]) >= 2:
            _e.apply({"pattern": _burst[1]})
    for k in body:
        v = body[k]
        if k == "bri":
            v = _bri()
        ok.append({"success": {"/lights/%d/state/%s" % (lid, k): v}})
    return ok


def description_xml(ip, port):
    return ("<?xml version=\"1.0\" ?>"
            "<root xmlns=\"urn:schemas-upnp-org:device-1-0\">"
            "<specVersion><major>1</major><minor>0</minor></specVersion>"
            "<URLBase>http://%s:%d/</URLBase>"
            "<device><deviceType>urn:schemas-upnp-org:device:Basic:1</deviceType>"
            "<friendlyName>LCARS Lights (%s)</friendlyName>"
            "<manufacturer>Royal Philips Electronics</manufacturer>"
            "<manufacturerURL>http://www.philips.com</manufacturerURL>"
            "<modelDescription>Philips hue Personal Wireless Lighting</modelDescription>"
            "<modelName>Philips hue bridge 2012</modelName>"
            "<modelNumber>929000226503</modelNumber>"
            "<modelURL>http://www.meethue.com</modelURL>"
            "<serialNumber>%s</serialNumber>"
            "<UDN>uuid:2f402f80-da50-11e1-9b23-%s</UDN>"
            "<presentationURL>index.html</presentationURL>"
            "</device></root>") % (ip, port, ip, _mac_hex(), _mac_hex())


def handle_api(method, path, body):
    """Hue API. Returns a JSON-able object, or None if the path isn't ours."""
    global last_api
    last_api = time.ticks_ms()
    parts = [p for p in path.split("/") if p]      # ["api", user, "lights", id, "state"]
    if parts == ["api"]:
        return [{"success": {"username": USERNAME}}]
    if len(parts) < 2 or parts[0] != "api":
        return None
    rest = parts[2:]
    data = {}
    if body:
        try:
            data = json.loads(body)
        except ValueError:
            data = {}
    if not rest:
        return {"lights": _all_lights(), "groups": {}, "scenes": {},
                "config": _config_json()}
    if rest[0] == "config":
        return _config_json()
    if rest[0] != "lights":
        return {}
    if len(rest) == 1:
        return _all_lights()
    idx = _decode_id(rest[1])
    if idx is None:
        return [{"error": {"type": 3, "address": "/lights/" + rest[1],
                           "description": "resource not available"}}]
    if len(rest) >= 3 and rest[2] == "state" and method in ("PUT", "POST"):
        return _set_state(idx, data)
    return _light_json(idx)


def _config_json():
    return {"name": "LCARS Lights", "bridgeid": _bridge_id(), "mac": _mac_hex(":"),
            "modelid": "BSB002", "swversion": "1941132080", "apiversion": "1.41.0",
            "ipaddress": _e.ip, "linkbutton": True}


# ------------------------------------------------------------ SSDP discovery
def _reply(ip):
    return ("HTTP/1.1 200 OK\r\n"
            "EXT:\r\n"
            "CACHE-CONTROL: max-age=100\r\n"
            "LOCATION: http://%s:%d/description.xml\r\n"
            "SERVER: FreeRTOS/6.0.5, UPnP/1.0, IpBridge/1.17.0\r\n"
            "hue-bridgeid: %s\r\n"
            "ST: urn:schemas-upnp-org:device:basic:1\r\n"
            "USN: uuid:2f402f80-da50-11e1-9b23-%s::upnp:rootdevice\r\n"
            "\r\n") % (ip, _cfg.HTTP_PORT, _bridge_id(), _mac_hex())


def _open_socket(ip):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    except Exception:
        pass
    s.bind(("0.0.0.0", SSDP_PORT))
    group = bytes([239, 255, 255, 250])
    local = bytes([int(x) for x in ip.split(".")])
    s.setsockopt(getattr(socket, "IPPROTO_IP", 0),
                 getattr(socket, "IP_ADD_MEMBERSHIP", 3), group + local)
    s.setblocking(False)
    return s


async def ssdp_task():
    global last_search, searches
    while True:
        ip = _e.ip
        try:
            s = _open_socket(ip)
        except Exception as ex:
            print("Alexa: SSDP socket error", ex)
            await asyncio.sleep(10)
            continue
        print("Alexa: Hue bridge emulation listening, %d devices" % len(_devices))
        while _e.ip == ip:
            try:
                data, addr = s.recvfrom(1024)
            except OSError:
                await asyncio.sleep_ms(40)
                continue
            if not data.startswith(b"M-SEARCH"):
                continue
            low = data.lower()
            if (b"ssdp:all" in low or b"upnp:rootdevice" in low
                    or b"device:basic:1" in low or b"hue" in low):
                last_search = time.ticks_ms()
                searches += 1
                try:
                    msg = _reply(_e.ip).encode()
                    s.sendto(msg, addr)
                    await asyncio.sleep_ms(60)        # Echo sometimes misses the first
                    s.sendto(msg, addr)
                except OSError as ex:
                    print("Alexa: SSDP reply failed", ex)
        s.close()                                      # IP changed -> rebind
