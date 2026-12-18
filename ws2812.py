# WS2812B driver for the RP2040.
# The PIO block generates the exact bit timing. When available (MicroPython
# 1.21+), DMA streams each frame into the PIO without the CPU, so Wi-Fi
# interrupts can't pause the data mid-frame. A pause longer than ~50 us makes
# the strip latch early, which shows up as flicker toward the far end.
import array
import rp2
from machine import Pin


# Byte-fed program (used with DMA): each FIFO entry carries one colour byte.
# An 8-bit DMA write is copied into all four byte lanes of the FIFO word, so
# shifting out the top 8 bits sends exactly that byte.
@rp2.asm_pio(sideset_init=rp2.PIO.OUT_LOW, out_shiftdir=rp2.PIO.SHIFT_LEFT,
             autopull=True, pull_thresh=8, fifo_join=rp2.PIO.JOIN_TX)
def _ws2812_bytes():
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


# Word-fed program (CPU fallback): one 24-bit LED per FIFO entry.
@rp2.asm_pio(sideset_init=rp2.PIO.OUT_LOW, out_shiftdir=rp2.PIO.SHIFT_LEFT,
             autopull=True, pull_thresh=24, fifo_join=rp2.PIO.JOIN_TX)
def _ws2812_words():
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
    def __init__(self, pin, n, order="GRB", sm_id=0, use_dma=True):
        self.n = n
        order = order.upper()
        self.ri = order.index("R")
        self.gi = order.index("G")
        self.bi = order.index("B")
        self.dma = None
        if use_dma:
            try:
                d = rp2.DMA()
                dreq = ((sm_id >> 2) << 3) + (sm_id & 3)      # PIO TX request line
                self.ctrl = d.pack_ctrl(size=0, inc_write=False, treq_sel=dreq)
                self.dma = d
            except Exception as ex:          # older firmware: fall back to the CPU
                print("WS2812: DMA unavailable, using CPU output:", ex)
                self.dma = None
        prog = _ws2812_bytes if self.dma is not None else _ws2812_words
        self.sm = rp2.StateMachine(sm_id, prog, freq=8_000_000, sideset_base=Pin(pin))
        self.sm.active(1)
        if self.dma is not None:
            self.buf = bytearray(3 * n)
        else:
            self.buf = array.array("I", [0] * n)
            self.rs = 16 - 8 * self.ri
            self.gs = 16 - 8 * self.gi
            self.bs = 16 - 8 * self.bi

    def _wait(self):
        if self.dma is not None:
            while self.dma.active():
                pass

    def _send(self):
        if self.dma is not None:
            self.dma.config(read=self.buf, write=self.sm, count=3 * self.n,
                            ctrl=self.ctrl, trigger=True)
        else:
            self.sm.put(self.buf, 8)

    def show(self, px, bri):
        """Send px (list of 0xRRGGBB ints) at brightness bri (0-256).
        Returns the sum of all *unscaled* channel values (for the current limiter)."""
        self._wait()                          # previous frame still streaming?
        buf = self.buf
        raw = 0
        if self.dma is not None:
            ri = self.ri
            gi = self.gi
            bi = self.bi
            j = 0
            for i in range(self.n):
                c = px[i]
                r = (c >> 16) & 255
                g = (c >> 8) & 255
                b = c & 255
                raw += r + g + b
                buf[j + ri] = (r * bri) >> 8
                buf[j + gi] = (g * bri) >> 8
                buf[j + bi] = (b * bri) >> 8
                j += 3
        else:
            rs = self.rs
            gs = self.gs
            bs = self.bs
            for i in range(self.n):
                c = px[i]
                r = (c >> 16) & 255
                g = (c >> 8) & 255
                b = c & 255
                raw += r + g + b
                buf[i] = (((r * bri) >> 8) << rs) | (((g * bri) >> 8) << gs) | (((b * bri) >> 8) << bs)
        self._send()
        return raw

    def clear(self):
        self._wait()
        for i in range(len(self.buf)):
            self.buf[i] = 0
        self._send()
