# Animation engine: owns the pixel buffer, current state, persistence
import json
import time
import asyncio
import patterns
from colors import to_hex, from_hex

VERSION = "1.2.3"
STATE_FILE = "state.json"
PRESET_FILE = "presets.json"
PRESET_SLOTS = 8

DEFAULT_STATE = {
    "on": True,
    "pattern": "rainbow_cycle",
    "colors": [0xFF9900, 0x9999FF, 0xCC6666],
    "brightness": 128,
    "speed": 50,
    "intensity": 128,
}


def _load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path, data):
    try:
        with open(path, "w") as f:
            json.dump(data, f)
    except Exception as ex:
        print("save failed", path, ex)


def _clamp(v, lo, hi):
    v = int(v)
    return lo if v < lo else hi if v > hi else v


class Engine:
    def __init__(self, strip, cfg):
        self.strip = strip
        self.cfg = cfg
        self.n = cfg.NUM_LEDS
        # size factor: patterns were designed on 60 LEDs; k scales them to this strip
        self.k = self.n / 60.0
        self.px = [0] * self.n
        self.c = list(DEFAULT_STATE["colors"])
        self.on = True
        self.brightness = 128
        self.speed = 50
        self.I = 128
        self.t = 0
        self.dt = 0
        self.level = 0.0          # fade level 0..1
        self.limit = 1.0          # current limiter factor
        self.milliamps = 0
        self.fps = 0
        self.ip = "0.0.0.0"
        self.mac = ""
        self.mode = "starting"
        self.rssi = 0
        self.boot = time.ticks_ms()
        self._dirty_at = None
        self._blank = False
        self.pat = None
        self.pid = None

        st = _load_json(STATE_FILE, {})
        merged = dict(DEFAULT_STATE)
        merged.update(st)
        self.apply(merged, save=False)
        self.presets = _load_json(PRESET_FILE, [None] * PRESET_SLOTS)
        while len(self.presets) < PRESET_SLOTS:
            self.presets.append(None)

    # ---------------------------------------------------------------- state
    def set_pattern(self, pid):
        cls = patterns.get(pid)
        if cls is None:
            return False
        self.pid = pid
        self.px = [0] * self.n
        try:
            self.pat = cls(self)
        except Exception as ex:
            print("pattern setup error", pid, ex)
            self.pid = "solid"
            self.pat = patterns.get("solid")(self)
        return True

    def apply(self, d, save=True):
        """apply a dict of changes (from web UI, presets or saved state)"""
        if "on" in d:
            v = d["on"]
            if isinstance(v, str):
                v = v.lower() in ("1", "true", "on", "yes")
            self.on = bool(v)
        if "toggle" in d:
            self.on = not self.on
        if "colors" in d:
            cols = d["colors"]
            for i in range(min(3, len(cols))):
                c = cols[i]
                self.c[i] = from_hex(c) if isinstance(c, str) else int(c) & 0xFFFFFF
        for i, key in enumerate(("color1", "color2", "color3")):
            if key in d:
                self.c[i] = from_hex(str(d[key]))
        if "color" in d:
            self.c[0] = from_hex(str(d["color"]))
        if "brightness" in d:
            self.brightness = _clamp(d["brightness"], 1, 255)
        if "speed" in d:
            self.speed = _clamp(d["speed"], 1, 100)
        if "intensity" in d:
            self.I = _clamp(d["intensity"], 0, 255)
        if "pattern" in d and d["pattern"] != self.pid:
            self.set_pattern(str(d["pattern"]))
        if "step" in d:
            self.step_pattern(int(d["step"]))
        if self.pat is None:
            self.set_pattern("rainbow_cycle")
        if save:
            self._dirty_at = time.ticks_ms()

    def toggle(self):
        self.apply({"toggle": 1})

    def step_pattern(self, k=1):
        ids = [p.pid for p in patterns.REGISTRY]
        i = ids.index(self.pid) if self.pid in ids else 0
        self.set_pattern(ids[(i + k) % len(ids)])
        if not self.on:
            self.on = True
        self._dirty_at = time.ticks_ms()

    def state(self):
        return {
            "on": self.on,
            "pattern": self.pid,
            "colors": [to_hex(c) for c in self.c],
            "brightness": self.brightness,
            "speed": self.speed,
            "intensity": self.I,
        }

    def info(self):
        import gc
        return {
            "ip": self.ip,
            "mode": self.mode,
            "rssi": self.rssi,
            "hostname": self.cfg.HOSTNAME,
            "mac": self.mac,
            "version": VERSION,
            "leds": self.n,
            "fps": self.fps,
            "milliamps": self.milliamps,
            "limit_ma": self.cfg.MAX_MILLIAMPS,
            "uptime": time.ticks_diff(time.ticks_ms(), self.boot) // 1000,
            "mem_free": gc.mem_free(),
            "patterns": len(patterns.REGISTRY),
        }

    # -------------------------------------------------------------- presets
    def preset(self, slot, action, name=None):
        slot = int(slot)
        if not 0 <= slot < PRESET_SLOTS:
            return False
        if action == "save":
            p = self.state()
            p.pop("on")
            p["name"] = (name or "PRESET %d" % (slot + 1))[:20]
            self.presets[slot] = p
        elif action == "delete":
            self.presets[slot] = None
        elif action == "load":
            p = self.presets[slot]
            if not p:
                return False
            d = dict(p)
            d["on"] = True
            self.apply(d)
            return True
        else:
            return False
        _save_json(PRESET_FILE, self.presets)
        return True

    # ----------------------------------------------------------------- loop
    async def run(self):
        cfg = self.cfg
        frame_ms = 1000 // cfg.FPS
        fade_step = 1.0 / max(1, cfg.FADE_MS)
        max_ma = cfg.MAX_MILLIAMPS
        last = time.ticks_ms()
        frames = 0
        fps_at = last
        while True:
            now = time.ticks_ms()
            real_dt = time.ticks_diff(now, last)
            last = now

            # fade in / out
            if self.on and self.level < 1.0:
                self.level = min(1.0, self.level + real_dt * fade_step)
            elif not self.on and self.level > 0.0:
                self.level = max(0.0, self.level - real_dt * fade_step)

            if self.level > 0.0:
                # speed slider: 1..100 -> about 0.18x .. 5.6x, 50 = 1x
                sf = 2 ** ((self.speed - 50) / 20)
                vdt = int(real_dt * sf) or 1
                self.dt = vdt
                self.t = (self.t + vdt) & 0x3FFFFFFF
                try:
                    self.pat.frame(self)
                except Exception as ex:
                    print("pattern error", self.pid, ex)
                    self.set_pattern("solid")
                lv = self.level
                want = self.brightness * lv * lv        # brightness before limiting
                bri = max(1, int(want * self.limit))
                raw = self.strip.show(self.px, bri)
                per_bri = raw * 20 / 255 / 256          # mA per brightness step
                self.milliamps = int(per_bri * bri) + self.n
                if max_ma > 0:
                    # Limit from the frame's own content (not from the last
                    # limited frame), so it never pumps up and down: drop at
                    # once when needed, recover smoothly.
                    budget = max_ma - self.n
                    target = 1.0 if per_bri * want <= budget else max(0.05, budget / (per_bri * want))
                    if target < self.limit:
                        self.limit = target
                    else:
                        self.limit += (target - self.limit) * 0.05
                self._blank = False
            elif not self._blank:
                self.strip.clear()
                self.milliamps = 0
                self._blank = True

            # persist settings a few seconds after the last change (saves flash wear)
            if self._dirty_at is not None and time.ticks_diff(now, self._dirty_at) > 3000:
                self._dirty_at = None
                _save_json(STATE_FILE, self.state())

            frames += 1
            if time.ticks_diff(now, fps_at) >= 1000:
                self.fps = frames
                frames = 0
                fps_at = now

            spent = time.ticks_diff(time.ticks_ms(), now)
            await asyncio.sleep_ms(max(1, frame_ms - spent))
