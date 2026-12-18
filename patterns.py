# ============================================================
#  LCARS LIGHTS - pattern library
#
#  Each pattern is a class with frame(e) that writes colours into e.px.
#  Engine fields available to patterns:
#    e.n    number of LEDs        e.px  list of 0xRRGGBB ints (output)
#    e.c    [c1, c2, c3] colours  e.I   intensity 0-255 (size/density/etc.)
#    e.t    animation time in ms (already scaled by the speed slider)
#    e.dt   ms since the previous frame (scaled by speed)
#    e.k    strip length / 60. Patterns were designed on 60 LEDs; anything
#           sized or moving in LEDs multiplies by k so it looks the same
#           on a 300-LED strip as on a 60-LED one.
#
#  To add your own: copy any class below, give it a unique id, done.
#  'uses' tells the web page how many of the three colours it uses.
# ============================================================
import math
from colors import (sin8, cos8, tri8, hsv, scale, blend, add, palette,
                    fade_all, fill, r8, rnd, LCARS)

REGISTRY = []


def pattern(pid, name, cat, uses=1):
    def deco(cls):
        cls.pid = pid
        cls.name = name
        cls.cat = cat
        cls.uses = uses
        REGISTRY.append(cls)
        return cls
    return deco


def get(pid):
    for cls in REGISTRY:
        if cls.pid == pid:
            return cls
    return None


def kn(e, x):
    """x LEDs on a 60-LED strip -> LEDs on this strip (at least 1)"""
    v = int(x * e.k + 0.5)
    return v if v > 0 else 1


def kcount(e, x):
    """per-frame event count scaled to strip length (random rounding)"""
    v = x * e.k
    i = int(v)
    if r8() < int((v - i) * 256):
        i += 1
    return i


class Pattern:
    def __init__(self, e):
        self.setup(e)

    def setup(self, e):
        pass

    def frame(self, e):
        pass


# ------------------------------------------------------------------ BASIC
@pattern("solid", "Solid", "Basic", 1)
class Solid(Pattern):
    def frame(self, e):
        fill(e.px, e.c[0])


@pattern("two_tone", "Two-Tone", "Basic", 2)
class TwoTone(Pattern):
    def frame(self, e):
        seg = 1 + e.I * e.n // 512
        c1, c2 = e.c[0], e.c[1]
        px = e.px
        for i in range(e.n):
            px[i] = c1 if (i // seg) & 1 == 0 else c2


@pattern("tri_color", "Tri-Color", "Basic", 3)
class TriColor(Pattern):
    def frame(self, e):
        seg = 1 + e.I * e.n // 768
        c = e.c
        px = e.px
        for i in range(e.n):
            px[i] = c[(i // seg) % 3]


@pattern("gradient", "Gradient", "Basic", 2)
class Gradient(Pattern):
    def frame(self, e):
        n = e.n
        d = max(1, n - 1)
        for i in range(n):
            e.px[i] = blend(e.c[0], e.c[1], i * 255 // d)


@pattern("gradient_flow", "Gradient Flow", "Basic", 3)
class GradientFlow(Pattern):
    def frame(self, e):
        n = e.n
        off = e.t // 20
        rep = 1 + e.I // 64
        cols = e.c
        for i in range(n):
            e.px[i] = palette(cols, i * 256 * rep // n + off)


@pattern("breathe", "Breathe", "Basic", 1)
class Breathe(Pattern):
    def frame(self, e):
        lo = e.I // 3
        v = sin8(e.t // 12)
        v = lo + ((v * v) >> 8) * (256 - lo) // 256
        fill(e.px, scale(e.c[0], v + 1))


@pattern("blink", "Blink", "Basic", 2)
class Blink(Pattern):
    def frame(self, e):
        fill(e.px, e.c[0] if (e.t // 600) & 1 == 0 else e.c[1])


@pattern("strobe", "Strobe", "Basic", 1)
class Strobe(Pattern):
    def frame(self, e):
        period = 60 + (255 - e.I) * 3
        fill(e.px, e.c[0] if (e.t % period) < 30 else 0)


@pattern("color_fade", "Color Fade", "Basic", 3)
class ColorFade(Pattern):
    def frame(self, e):
        fill(e.px, palette(e.c, e.t // 30))


@pattern("heartbeat", "Heartbeat", "Basic", 1)
class Heartbeat(Pattern):
    def frame(self, e):
        p = e.t % 1200
        if p < 120:
            v = sin8(p * 128 // 120)
        elif 200 <= p < 380:
            v = sin8((p - 200) * 128 // 180) * 3 // 4
        else:
            v = 0
        fill(e.px, scale(e.c[0], 12 + v * 244 // 255))


# ------------------------------------------------------------------ MOTION
@pattern("color_wipe", "Color Wipe", "Motion", 2)
class ColorWipe(Pattern):
    def frame(self, e):
        n = e.n
        step = int(e.t * e.k / 25) % (2 * n)
        a, b = (e.c[0], e.c[1]) if step < n else (e.c[1], e.c[0])
        k = step % n
        for i in range(n):
            e.px[i] = a if i <= k else b


@pattern("theater_chase", "Theater Chase", "Motion", 2)
class TheaterChase(Pattern):
    def frame(self, e):
        q = (e.t // 90) % 3
        c1, c2 = e.c[0], e.c[1]
        for i in range(e.n):
            e.px[i] = c1 if (i + q) % 3 == 0 else c2


@pattern("running_lights", "Running Lights", "Motion", 1)
class RunningLights(Pattern):
    def frame(self, e):
        wl = 4 + e.I // 8
        off = e.t // 8
        c = e.c[0]
        for i in range(e.n):
            e.px[i] = scale(c, sin8(i * 256 // wl - off) + 1)


@pattern("larson", "Larson Scanner", "Motion", 1)
class Larson(Pattern):
    def frame(self, e):
        n = e.n
        fade_all(e.px, 40)
        span = max(1, n - 1)
        p = int(e.t * e.k / 12) % (2 * span)
        pos = min(n - 1, p if p < span else 2 * span - p)
        w = kn(e, 1 + e.I // 64)
        for k in range(w):
            j = pos - w // 2 + k
            if 0 <= j < n:
                e.px[j] = e.c[0]


@pattern("dual_scan", "Dual Scanner", "Motion", 2)
class DualScan(Pattern):
    def frame(self, e):
        n = e.n
        fade_all(e.px, 45)
        span = max(1, n - 1)
        p = int(e.t * e.k / 14) % (2 * span)
        pos = min(n - 1, p if p < span else 2 * span - p)
        for j in range(max(0, pos - kn(e, 1) + 1), pos + 1):
            e.px[j] = add(e.px[j], e.c[0])
            q = n - 1 - j
            e.px[q] = add(e.px[q], e.c[1])


@pattern("comet", "Comet", "Motion", 1)
class Comet(Pattern):
    def frame(self, e):
        n = e.n
        fade_all(e.px, 18 + (255 - e.I) // 6)
        head = int(e.t * e.k / 15) % n
        for j in range(kn(e, 1)):
            e.px[(head - j) % n] = e.c[0]


@pattern("meteor", "Meteor Rain", "Motion", 1)
class Meteor(Pattern):
    def setup(self, e):
        self.last = -1

    def frame(self, e):
        n = e.n
        size = kn(e, 2 + e.I // 40)
        pos = int(e.t * e.k / 18) % (n + n // 2)
        if pos == self.last:
            return
        self.last = pos
        keep = 180
        for i in range(n):
            if r8() > 110:
                e.px[i] = scale(e.px[i], keep)
        for k in range(size):
            j = pos - k
            if 0 <= j < n:
                e.px[j] = e.c[0]


@pattern("bouncing_balls", "Bouncing Balls", "Motion", 3)
class Bouncing(Pattern):
    def setup(self, e):
        self.h = [0.0, 0.0, 0.0]
        self.v = [4.2, 3.6, 3.0]

    def frame(self, e):
        dt = e.dt / 1000.0
        n = e.n
        fill(e.px, 0)
        for b in range(3):
            self.v[b] -= 9.8 * dt
            self.h[b] += self.v[b] * dt
            if self.h[b] < 0:
                self.h[b] = 0.0
                self.v[b] = -self.v[b] * 0.9
                if self.v[b] < 1.5:
                    self.v[b] = 4.4 - b * 0.4
            pos = int(self.h[b] / 1.0 * (n - 1))
            if pos > n - 1:
                pos = n - 1
            for j in range(pos, min(n, pos + kn(e, 1))):
                e.px[j] = add(e.px[j], e.c[b])


@pattern("marquee", "Marquee", "Motion", 3)
class Marquee(Pattern):
    def frame(self, e):
        seg = kn(e, 2 + e.I // 32)
        off = int(e.t * e.k / 60)
        c = e.c
        for i in range(e.n):
            k = (i + off) // seg
            e.px[i] = c[k % 3] if (i + off) % seg >= kn(e, 1) else 0


@pattern("sinelon", "Sinelon", "Motion", 1)
class Sinelon(Pattern):
    def frame(self, e):
        fade_all(e.px, 20)
        pos = sin8(e.t // 16) * (e.n - 1) // 255
        for j in range(pos, min(e.n, pos + kn(e, 1))):
            e.px[j] = add(e.px[j], e.c[0])


@pattern("juggle", "Juggle", "Motion", 0)
class Juggle(Pattern):
    def frame(self, e):
        fade_all(e.px, 24)
        hue = 0
        w = kn(e, 1)
        for k in range(8):
            pos = sin8(e.t * (k + 7) // 400) * (e.n - 1) // 255
            for j in range(pos, min(e.n, pos + w)):
                e.px[j] = add(e.px[j], hsv(hue, 220))
            hue += 32


@pattern("pingpong", "Ping Pong", "Motion", 2)
class PingPong(Pattern):
    def frame(self, e):
        n = e.n
        fill(e.px, 0)
        w = min(n, kn(e, 1 + e.I // 50))
        span = max(1, n - w)
        p = int(e.t * e.k / 14) % (2 * span)
        pos = p if p < span else 2 * span - p
        c = e.c[0] if p < span else e.c[1]
        for k in range(w):
            if pos + k < n:
                e.px[pos + k] = c


# ------------------------------------------------------------------ RAINBOW
@pattern("rainbow", "Rainbow", "Rainbow", 0)
class Rainbow(Pattern):
    def frame(self, e):
        fill(e.px, hsv(e.t // 30))


@pattern("rainbow_cycle", "Rainbow Cycle", "Rainbow", 0)
class RainbowCycle(Pattern):
    def frame(self, e):
        n = e.n
        dens = 64 + e.I * 3
        off = e.t // 12
        for i in range(n):
            e.px[i] = hsv(i * dens // n + off)


@pattern("rainbow_chase", "Rainbow Chase", "Rainbow", 0)
class RainbowChase(Pattern):
    def frame(self, e):
        q = (e.t // 90) % 3
        off = e.t // 20
        for i in range(e.n):
            e.px[i] = hsv(i * 240 // e.n + off) if (i + q) % 3 == 0 else 0


@pattern("plasma", "Plasma", "Rainbow", 0)
class Plasma(Pattern):
    def frame(self, e):
        t = e.t // 10
        k = 3 + e.I // 32
        sc = 1.0 / e.k if e.k > 1 else 1.0     # same waves per strip on any length
        for i in range(e.n):
            x = i * sc
            v = sin8(x * k + t) + sin8(x * 2 - t * 2 // 3) + cos8(x * k / 2 + t / 2)
            e.px[i] = hsv(v // 3 + t // 4)


@pattern("rainbow_glitter", "Rainbow Glitter", "Rainbow", 0)
class RainbowGlitter(Pattern):
    def frame(self, e):
        n = e.n
        off = e.t // 12
        for i in range(n):
            e.px[i] = hsv(i * 255 // n + off)
        for _ in range(kcount(e, (40 + e.I // 2) / 256)):
            e.px[rnd(n)] = 0xFFFFFF


@pattern("hue_breathe", "Rainbow Breathe", "Rainbow", 0)
class HueBreathe(Pattern):
    def frame(self, e):
        v = sin8(e.t // 10)
        fill(e.px, hsv(e.t // 80, 255, 20 + v * 235 // 255))


# ------------------------------------------------------------------ SPARKLE
@pattern("twinkle", "Twinkle", "Sparkle", 3)
class Twinkle(Pattern):
    def setup(self, e):
        self.lvl = bytearray(e.n)
        self.dir = bytearray(e.n)
        self.col = bytearray(e.n)

    def frame(self, e):
        n = e.n
        lvl, d = self.lvl, self.dir
        step = max(1, e.dt // 3)
        for _ in range(kcount(e, (20 + e.I // 2) / 256)):
            i = rnd(n)
            if lvl[i] == 0:
                d[i] = 1
                self.col[i] = rnd(3)
        for i in range(n):
            if d[i] == 1:
                v = lvl[i] + step
                if v >= 255:
                    v = 255
                    d[i] = 2
                lvl[i] = v
            elif d[i] == 2:
                v = lvl[i] - step
                if v <= 0:
                    v = 0
                    d[i] = 0
                lvl[i] = v
            e.px[i] = scale(e.c[self.col[i]], lvl[i]) if lvl[i] else 0


@pattern("sparkle", "Sparkle", "Sparkle", 2)
class Sparkle(Pattern):
    def frame(self, e):
        fill(e.px, e.c[1])
        for _ in range(kcount(e, (1 + e.I // 64) * 0.625)):
            e.px[rnd(e.n)] = e.c[0]


@pattern("confetti", "Confetti", "Sparkle", 0)
class Confetti(Pattern):
    def frame(self, e):
        fade_all(e.px, 12)
        for _ in range(kcount(e, 1 + e.I // 96)):
            e.px[rnd(e.n)] = hsv(e.t // 40 + rnd(64), 200)


@pattern("starfield", "Starfield", "Sparkle", 1)
class Starfield(Pattern):
    def setup(self, e):
        self.lvl = bytearray(e.n)
        self.ph = bytearray(e.n)
        for i in range(e.n):
            self.ph[i] = r8()

    def frame(self, e):
        thr = 255 - e.I // 2
        for i in range(e.n):
            v = sin8(self.ph[i] + e.t * (1 + (self.ph[i] & 3)) // 40)
            v = (v - thr) * 255 // (256 - thr) if v > thr else 0
            e.px[i] = scale(e.c[0], v)


@pattern("lightning", "Lightning", "Sparkle", 1)
class Lightning(Pattern):
    def setup(self, e):
        self.wait = 0
        self.flashes = 0

    def frame(self, e):
        fill(e.px, 0)
        self.wait -= e.dt
        if self.wait > 0:
            return
        if self.flashes <= 0:
            self.flashes = 2 + rnd(4)
            self.start = rnd(e.n)
            self.len = 3 + rnd(max(1, e.n // 2))
        self.flashes -= 1
        v = 255 if self.flashes == 0 else 60 + rnd(150)
        c = scale(e.c[0], v)
        for i in range(self.start, min(e.n, self.start + self.len)):
            e.px[i] = c
        self.wait = (40 + rnd(120)) if self.flashes else (600 + rnd(3000 - e.I * 10))


@pattern("dissolve", "Dissolve", "Sparkle", 2)
class Dissolve(Pattern):
    def setup(self, e):
        self.state = bytearray(e.n)
        self.target = 1
        self.count = 0

    def frame(self, e):
        n = e.n
        for _ in range(kcount(e, 1 + e.I // 50)):
            i = rnd(n)
            if self.state[i] != self.target:
                self.state[i] = self.target
                self.count += 1
        if self.count >= n * 9 // 10:
            for i in range(n):
                self.state[i] = self.target
            self.target ^= 1
            self.count = 0
        for i in range(n):
            e.px[i] = e.c[1] if self.state[i] else e.c[0]


# ------------------------------------------------------------------ NATURE
@pattern("fire", "Fire", "Nature", 0)
class Fire(Pattern):
    # The flame is simulated on at most 60 cells (what it was tuned for) and
    # stretched over the strip, so a 300-LED strip burns along its whole length.
    def setup(self, e):
        self.m = min(e.n, 60)
        self.heat = bytearray(self.m)

    def frame(self, e):
        m = self.m
        h = self.heat
        cooling = 30 + (255 - e.I) // 4
        cmax = cooling * 10 // m + 2
        for i in range(m):
            c = rnd(cmax)
            h[i] = h[i] - c if h[i] > c else 0
        for k in range(m - 1, 1, -1):
            h[k] = (h[k - 1] + h[k - 2] + h[k - 2]) // 3
        if r8() < 120:
            y = rnd(min(7, m))
            v = h[y] + 160 + rnd(95)
            h[y] = v if v < 255 else 255
        n = e.n
        step = (m - 1) / (n - 1) if n > 1 else 0
        for i in range(n):
            p = i * step
            j = int(p)
            hv = h[j]
            if j + 1 < m:
                hv += int((h[j + 1] - hv) * (p - j))
            t = hv * 191 // 255
            ramp = (t & 63) << 2
            if t > 128:
                e.px[i] = (255 << 16) | (255 << 8) | ramp
            elif t > 64:
                e.px[i] = (255 << 16) | (ramp << 8)
            else:
                e.px[i] = ramp << 16


@pattern("candle", "Candle", "Nature", 1)
class Candle(Pattern):
    def setup(self, e):
        self.v = 200

    def frame(self, e):
        target = 140 + rnd(116) if r8() < 90 else self.v
        self.v += (target - self.v) // 3
        for i in range(e.n):
            jitter = rnd(30) if (i & 3) == 0 else 0
            e.px[i] = scale(e.c[0], max(10, self.v - jitter))


@pattern("ocean", "Ocean", "Nature", 0)
class Ocean(Pattern):
    def frame(self, e):
        t = e.t // 12
        for i in range(e.n):
            a = sin8(i * 7 + t)
            b = sin8(i * 3 - t * 2 // 3)
            v = (a + b) // 2
            e.px[i] = blend(0x001040, 0x00C0B0, v) if v < 200 else blend(0x00C0B0, 0xA0FFFF, (v - 200) * 4)


@pattern("aurora", "Aurora", "Nature", 0)
class Aurora(Pattern):
    def frame(self, e):
        t = e.t // 14
        cols = (0x00FF60, 0x00A0A0, 0x8000FF, 0x00FF30)
        for i in range(e.n):
            v = sin8(i * 5 + t) * sin8(i * 3 - t // 2 + 80) >> 8
            e.px[i] = scale(palette(cols, i * 2 + t // 3), v + 8)


@pattern("lava", "Lava", "Nature", 0)
class Lava(Pattern):
    def frame(self, e):
        t = e.t // 20
        cols = (0x200000, 0xC00000, 0xFF4000, 0xFF9000, 0xC00000)
        for i in range(e.n):
            v = (sin8(i * 4 + t) + sin8(i * 9 - t // 2)) // 2
            e.px[i] = palette(cols, v)


@pattern("sunrise", "Sunrise", "Nature", 0)
class Sunrise(Pattern):
    # 2-minute sunrise at speed 50, then holds daylight
    def frame(self, e):
        p = min(255, e.t // 470)
        cols = (0x000000, 0x200008, 0x900010, 0xFF5000, 0xFFA040, 0xFFE0B0)
        c = palette(cols, p * 5 // 6) if p < 255 else 0xFFE0B0
        n = e.n
        for i in range(n):
            # brighter toward the middle of the strip, like a horizon
            d = abs(i * 2 - n) * 128 // n
            e.px[i] = scale(c, 256 - d * (255 - p) // 255)


@pattern("rain", "Rain", "Nature", 1)
class Rain(Pattern):
    # Drops fall from the far end toward LED 0, each with a short fading trail.
    # Speed and trail length are in "strip lengths", so any strip looks the same.
    def setup(self, e):
        self.drops = []

    def frame(self, e):
        n = e.n
        fill(e.px, 0)
        k = e.k if e.k > 1 else 1.0
        if r8() < 6 + e.I // 10 and len(self.drops) < 20:
            self.drops.append([float(n - 1), (0.8 + rnd(50) / 100) * k])
        trail = kn(e, 6)
        alive = []
        for d in self.drops:
            d[0] -= d[1] * e.dt / 25
            head = int(d[0])
            if head + trail < 0:
                continue
            alive.append(d)
            for j in range(trail):
                p = head + j
                if 0 <= p < n:
                    e.px[p] = add(e.px[p], scale(e.c[0], 256 - j * 240 // trail))
        self.drops = alive


# ------------------------------------------------------------------ HOLIDAY
@pattern("christmas", "Christmas", "Holiday", 0)
class Christmas(Pattern):
    def frame(self, e):
        off = (e.t // 1000) & 1
        for i in range(e.n):
            base = 0xFF0000 if ((i // 2) + off) & 1 else 0x00B020
            e.px[i] = base
        for _ in range(kcount(e, 80 / 256)):
            e.px[rnd(e.n)] = 0xFFFFC0


@pattern("candy_cane", "Candy Cane", "Holiday", 0)
class CandyCane(Pattern):
    def frame(self, e):
        w = 2 + e.I // 40
        off = e.t // 70
        for i in range(e.n):
            e.px[i] = 0xFF0000 if ((i + off) // w) & 1 else 0xFFFFFF


@pattern("halloween", "Halloween", "Holiday", 0)
class Halloween(Pattern):
    def frame(self, e):
        t = e.t // 10
        for i in range(e.n):
            v = sin8(i * 11 + t)
            e.px[i] = blend(0xFF4000, 0x6000A0, v)
        for _ in range(kcount(e, 25 / 256)):
            e.px[rnd(e.n)] = 0x40FF00


@pattern("patriot", "Red White Blue", "Holiday", 0)
class Patriot(Pattern):
    def frame(self, e):
        n = e.n
        t = e.t // 15
        for i in range(n):
            k = (i * 3 // max(1, n // 3) + t // 40) % 3
            c = (0xFF0000, 0xFFFFFF, 0x0030FF)[k]
            e.px[i] = scale(c, 120 + sin8(i * 8 - t * 2) * 136 // 255)


@pattern("valentine", "Valentine", "Holiday", 0)
class Valentine(Pattern):
    def frame(self, e):
        t = e.t // 12
        for i in range(e.n):
            e.px[i] = blend(0xFF0030, 0xFF60A0, sin8(i * 9 + t))


# ------------------------------------------------------------------ STARFLEET
@pattern("red_alert", "Red Alert", "Starfleet", 0)
class RedAlert(Pattern):
    color = 0xFF0000

    def frame(self, e):
        n = e.n
        mid = (n - 1) / 2
        p = e.t % 1500
        band = 4 * e.k if e.k > 1 else 4.0
        front = p * (mid + band) / 900.0
        for i in range(n):
            d = abs(i - mid)
            dist = front - d
            if 0 <= dist < band and p < 1100:
                v = 255 - int(dist * 240 / band)
            else:
                v = 18
            e.px[i] = scale(self.color, v)


@pattern("yellow_alert", "Yellow Alert", "Starfleet", 0)
class YellowAlert(RedAlert):
    color = 0xFFB000


@pattern("blue_alert", "Blue Alert", "Starfleet", 0)
class BlueAlert(RedAlert):
    color = 0x2060FF


@pattern("warp_core", "Warp Core", "Starfleet", 1)
class WarpCore(Pattern):
    def frame(self, e):
        n = e.n
        mid = (n - 1) / 2
        t = e.t
        wl = (6 + e.I // 20) * (e.k if e.k > 1 else 1)
        base = scale(e.c[0], 40)
        for i in range(n):
            d = abs(i - mid)
            ph = int(d * 256 / wl + t // 3)
            v = sin8(ph)
            v = (v * v) >> 8
            c = add(base, scale(e.c[0], v))
            if d < 1.5 * (e.k if e.k > 1 else 1):
                c = add(c, scale(0xFFFFFF, sin8(t // 4) // 2))
            e.px[i] = c


@pattern("transporter", "Transporter", "Starfleet", 1)
class Transporter(Pattern):
    def frame(self, e):
        cyc = e.t % 6000
        if cyc < 2500:
            env = cyc * 255 // 2500
        elif cyc < 4000:
            env = 255
        elif cyc < 5200:
            env = (5200 - cyc) * 255 // 1200
        else:
            env = 0
        for i in range(e.n):
            if r8() < env:
                v = 80 + rnd(176)
                e.px[i] = add(scale(e.c[0], v * env // 255), scale(0xFFFFFF, rnd(60) * env // 255))
            else:
                e.px[i] = scale(e.c[0], env // 6)


@pattern("phaser", "Phaser", "Starfleet", 1)
class Phaser(Pattern):
    def frame(self, e):
        n = e.n
        cyc = e.t % 4000
        fill(e.px, 0)
        if cyc < 1000:  # charge at emitter
            v = cyc * 255 // 1000
            for k in range(min(kn(e, 3), n)):
                e.px[k] = scale(e.c[0], v)
        elif cyc < 1500:  # beam travels
            reach = (cyc - 1000) * n // 500
            for k in range(min(n, reach + 1)):
                e.px[k] = add(e.c[0], 0x404040) if rnd(4) else 0xFFFFFF
        elif cyc < 2600:  # sustained beam with shimmer
            for k in range(n):
                e.px[k] = scale(e.c[0], 180 + rnd(76))
            e.px[n - 1] = 0xFFFFFF
        elif cyc < 3200:
            v = (3200 - cyc) * 255 // 600
            for k in range(n):
                e.px[k] = scale(e.c[0], v)


@pattern("lcars_panel", "LCARS Panel", "Starfleet", 0)
class LcarsPanel(Pattern):
    def setup(self, e):
        self.seg = []
        i = 0
        while i < e.n:
            ln = kn(e, 2 + rnd(6))
            self.seg.append([i, ln, LCARS[rnd(len(LCARS))], 255])
            i += ln + kn(e, 1)
        self.wait = 0

    def frame(self, e):
        self.wait -= e.dt
        if self.wait <= 0:
            s = self.seg[rnd(len(self.seg))]
            s[2] = LCARS[rnd(len(LCARS))]
            s[3] = 60 if r8() < 70 else 255
            self.wait = int((80 + rnd(400 - e.I)) / max(1.0, e.k / 2))
        fill(e.px, 0)
        for s in self.seg:
            c = scale(s[2], s[3])
            for k in range(s[0], min(e.n, s[0] + s[1])):
                e.px[k] = c


@pattern("tricorder", "Tricorder", "Starfleet", 1)
class Tricorder(Pattern):
    def frame(self, e):
        n = e.n
        fade_all(e.px, 30)
        pos = int(e.t * e.k / 20) % n
        for j in range(kn(e, 1)):
            e.px[(pos - j) % n] = e.c[0]
        if (e.t // 50) % 7 == 0:
            e.px[rnd(n)] = LCARS[rnd(len(LCARS))]


@pattern("cloak", "Cloaking Device", "Starfleet", 1)
class Cloak(Pattern):
    def frame(self, e):
        n = e.n
        cyc = e.t % 8000
        if cyc < 3000:
            vis = 255
        elif cyc < 4500:
            vis = (4500 - cyc) * 255 // 1500
        elif cyc < 6000:
            vis = 0
        elif cyc < 7500:
            vis = (cyc - 6000) * 255 // 1500
        else:
            vis = 255
        for i in range(n):
            shimmer = sin8(i * 20 + e.t // 3) // 4 if 0 < vis < 255 else 0
            v = vis - shimmer if vis > shimmer else 0
            e.px[i] = scale(e.c[0], v)


# ------------------------------------------------------------------ PARTY
@pattern("police", "Police", "Party", 2)
class Police(Pattern):
    def frame(self, e):
        n = e.n
        p = e.t % 800
        half = n // 2
        on_a = (p < 80) or (160 <= p < 240)
        on_b = (400 <= p < 480) or (560 <= p < 640)
        for i in range(n):
            if i < half:
                e.px[i] = e.c[0] if on_a else 0
            else:
                e.px[i] = e.c[1] if on_b else 0


@pattern("ripple", "Ripple", "Party", 0)
class Ripple(Pattern):
    def setup(self, e):
        self.center = 0
        self.step = -1
        self.hue = 0

    def frame(self, e):
        n = e.n
        fade_all(e.px, 30)
        if self.step < 0:
            self.center = rnd(n)
            self.hue = r8()
            self.step = 0
        maxs = 8 + e.I // 16
        if self.step < maxs:
            v = 255 - self.step * 255 // maxs
            c = hsv(self.hue, 255, v)
            w = kn(e, 1)
            for j0 in (self.center + self.step * w, self.center - self.step * w):
                for j in range(j0, j0 + w):
                    if 0 <= j < n:
                        e.px[j] = add(e.px[j], c)
            self.step += 1
        else:
            self.step = -1


@pattern("fireworks", "Fireworks", "Party", 0)
class Fireworks(Pattern):
    def setup(self, e):
        self.sparks = []
        self.wait = 0

    def frame(self, e):
        n = e.n
        fade_all(e.px, 50)
        self.wait -= e.dt
        if self.wait <= 0 and len(self.sparks) < 24:
            c = rnd(n)
            col = hsv(r8(), 200)
            for _ in range(6):
                v = (rnd(200) - 100) / 1000.0 * n / 30
                self.sparks.append([float(c), v, 255, col])
            if 0 <= c < n:
                e.px[c] = 0xFFFFFF
            self.wait = 300 + rnd(1500 - e.I * 4)
        alive = []
        for s in self.sparks:
            s[0] += s[1] * e.dt / 16
            s[1] *= 0.96
            s[2] -= e.dt // 6 + 1
            j = int(s[0])
            if s[2] > 0 and 0 <= j < n:
                c = scale(s[3], s[2])
                for jj in range(j, min(n, j + kn(e, 1))):
                    e.px[jj] = add(e.px[jj], c)
                alive.append(s)
        self.sparks = alive


@pattern("disco", "Disco", "Party", 0)
class Disco(Pattern):
    def frame(self, e):
        seg = 3 + e.I // 32
        beat = e.t // 250
        for i in range(e.n):
            k = i // seg
            e.px[i] = hsv(((k * 97 + beat * 53) * 31) & 255) if (k + beat) % 3 else 0


@pattern("rainbow_strobe", "Rainbow Strobe", "Party", 0)
class RainbowStrobe(Pattern):
    def frame(self, e):
        period = 70 + (255 - e.I) * 2
        fill(e.px, hsv((e.t // period) * 37) if (e.t % period) < 35 else 0)


@pattern("noise", "Color Noise", "Party", 3)
class Noise(Pattern):
    def frame(self, e):
        t = e.t // 16
        for i in range(e.n):
            v = (sin8(i * 13 + t) + sin8(i * 7 - t * 3 // 2) + sin8(i * 3 + t // 3)) // 3
            e.px[i] = palette(e.c, v)
