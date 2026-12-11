# Small, fast colour helpers. Colours are ints: 0xRRGGBB
import math
import random

# 256-entry sine table: sin8(0..255) -> 0..255
SIN = bytearray(256)
for _i in range(256):
    SIN[_i] = int(127.5 + 127.5 * math.sin(_i * 6.283185307 / 256))


def sin8(x):
    return SIN[int(x) & 255]


def cos8(x):
    return SIN[(int(x) + 64) & 255]


def tri8(x):
    x = int(x) & 255
    return x * 2 if x < 128 else 511 - x * 2


def rgb(r, g, b):
    return (r << 16) | (g << 8) | b


def hsv(h, s=255, v=255):
    """h, s, v all 0-255"""
    h = int(h) & 255
    if s <= 0:
        return v * 0x010101
    region = h // 43
    rem = (h - region * 43) * 6
    p = (v * (255 - s)) >> 8
    q = (v * (255 - ((s * rem) >> 8))) >> 8
    t = (v * (255 - ((s * (255 - rem)) >> 8))) >> 8
    if region == 0:
        return (v << 16) | (t << 8) | p
    if region == 1:
        return (q << 16) | (v << 8) | p
    if region == 2:
        return (p << 16) | (v << 8) | t
    if region == 3:
        return (p << 16) | (q << 8) | v
    if region == 4:
        return (t << 16) | (p << 8) | v
    return (v << 16) | (p << 8) | q


def wheel(pos):
    return hsv(pos)


def scale(c, a):
    """scale colour c by a/256 (a = 0..256)"""
    if a >= 256:
        return c
    if a <= 0:
        return 0
    return ((((c >> 16) & 255) * a >> 8) << 16) | ((((c >> 8) & 255) * a >> 8) << 8) | ((c & 255) * a >> 8)


def blend(c1, c2, amt):
    """mix from c1 (amt=0) to c2 (amt=255)"""
    if amt <= 0:
        return c1
    if amt >= 255:
        return c2
    r1 = (c1 >> 16) & 255
    g1 = (c1 >> 8) & 255
    b1 = c1 & 255
    r = r1 + ((((c2 >> 16) & 255) - r1) * amt >> 8)
    g = g1 + ((((c2 >> 8) & 255) - g1) * amt >> 8)
    b = b1 + (((c2 & 255) - b1) * amt >> 8)
    return (r << 16) | (g << 8) | b


def add(c1, c2):
    r = ((c1 >> 16) & 255) + ((c2 >> 16) & 255)
    g = ((c1 >> 8) & 255) + ((c2 >> 8) & 255)
    b = (c1 & 255) + (c2 & 255)
    return ((r if r < 255 else 255) << 16) | ((g if g < 255 else 255) << 8) | (b if b < 255 else 255)


def palette(cols, pos):
    """smooth lookup into a looping list of colours, pos 0-255"""
    n = len(cols)
    p = (int(pos) & 255) * n
    i = p >> 8
    return blend(cols[i], cols[(i + 1) % n], p & 255)


def fade_all(px, amt):
    """fade every pixel toward black by amt/256"""
    k = 256 - amt
    for i in range(len(px)):
        c = px[i]
        if c:
            px[i] = scale(c, k)


def fill(px, c):
    for i in range(len(px)):
        px[i] = c


def r8():
    return random.getrandbits(8)


def rnd(n):
    """random int 0..n-1"""
    if n <= 1:
        return 0
    return random.getrandbits(16) % n


def to_hex(c):
    return "#%06x" % (c & 0xFFFFFF)


def from_hex(s):
    s = s.strip().lstrip("#")
    if len(s) == 3:
        s = s[0] * 2 + s[1] * 2 + s[2] * 2
    return int(s, 16) & 0xFFFFFF


# LCARS-inspired colours used by a few themed patterns
LCARS = (0xFF9900, 0xFFCC99, 0xCC99CC, 0x9999FF, 0xCC6666, 0xFF9966, 0xFFAA00, 0x6688CC)
