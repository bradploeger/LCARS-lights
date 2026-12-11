# WS2812B driver using the RP2040 PIO (precise timing, no interrupts disabled)
import array
import rp2
from machine import Pin


@rp2.asm_pio(sideset_init=rp2.PIO.OUT_LOW, out_shiftdir=rp2.PIO.SHIFT_LEFT,
             autopull=True, pull_thresh=24)
def _ws2812():
    T1 = 2
    T2 = 5
    T3 = 3
    wrap_target()
    label("bitloop")
    out(x, 1)               .side(0)    [T3 - 1]
    jmp(not_x, "do_zero")   .side(1)    [T1 - 1]
    jmp("bitloop")          .side(1)    [T2 - 1]
    label("do_zero")
    nop()                   .side(0)    [T2 - 1]
    wrap()


class Strip:
    def __init__(self, pin, n, order="GRB", sm_id=0):
        self.n = n
        self.buf = array.array("I", [0] * n)
        order = order.upper()
        # bit shift for each colour channel inside the 24-bit word
        self.rs = 16 - 8 * order.index("R")
        self.gs = 16 - 8 * order.index("G")
        self.bs = 16 - 8 * order.index("B")
        self.sm = rp2.StateMachine(sm_id, _ws2812, freq=8_000_000,
                                   sideset_base=Pin(pin))
        self.sm.active(1)

    def show(self, px, bri):
        """Send px (list of 0xRRGGBB ints) at brightness bri (0-256).
        Returns the sum of all channel values sent (for current estimation)."""
        buf = self.buf
        rs = self.rs
        gs = self.gs
        bs = self.bs
        total = 0
        for i in range(self.n):
            c = px[i]
            r = (((c >> 16) & 255) * bri) >> 8
            g = (((c >> 8) & 255) * bri) >> 8
            b = ((c & 255) * bri) >> 8
            total += r + g + b
            buf[i] = (r << rs) | (g << gs) | (b << bs)
        self.sm.put(buf, 8)
        return total

    def clear(self):
        for i in range(self.n):
            self.buf[i] = 0
        self.sm.put(self.buf, 8)
