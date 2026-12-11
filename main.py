#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Draws ONE image (1024x1024 PNG) with pure stdlib: the inside of a fridge
at 3 a.m. where the food is living its secret night life.

The joke, readable in two seconds at thumbnail size: the leftovers are
holding a meeting. Five leftover containers sit in a circle around a small
plate; one stands on a stack of books at the back, arm raised, addressing
the rest. Supporting beats, kept small so they never compete with the
meeting: a cake with a slice missing glances sideways (guilty), a milk
carton stands guard at the door edge holding a spoon like a spear, and a
little wall clock shows 3:00. No words anywhere -- the joke is told by the
food, not by a label.

Deterministic: no randomness, no clock, no network. Two runs write
byte-identical PNGs. Output: /output/entry.png, mode 0644.
"""
import os
import struct
import zlib

W, H = 1024, 1024


def rgb(r, g, b):
    return (r, g, b)


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i], self.buf[i + 1], self.buf[i + 2] = c

    def blend(self, x, y, c, a):
        """Blend colour c over pixel (x, y) with alpha a (0..1)."""
        if 0 <= x < self.w and 0 <= y < self.h and a > 0:
            i = (y * self.w + x) * 3
            if a >= 1:
                self.buf[i], self.buf[i + 1], self.buf[i + 2] = c
            else:
                for k in range(3):
                    self.buf[i + k] = int(self.buf[i + k] * (1 - a) + c[k] * a)

    def rect(self, x0, y0, x1, y1, c):
        x0 = max(0, x0); y0 = max(0, y0)
        x1 = min(self.w, x1); y1 = min(self.h, y1)
        for y in range(y0, y1):
            base = (y * self.w + x0) * 3
            for x in range(x0, x1):
                self.buf[base], self.buf[base + 1], self.buf[base + 2] = c
                base += 3

    def vgrad(self, x0, y0, x1, y1, top, bot):
        """Vertical gradient rect."""
        for y in range(y0, y1):
            t = (y - y0) / max(1, (y1 - y0 - 1))
            c = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
            self.rect(x0, y, x1, y + 1, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for y in range(cy - ry, cy + ry + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = int(rx * (1 - dy * dy) ** 0.5)
            self.rect(cx - dx, y, cx + dx + 1, y + 1, c)

    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def rrect(self, x0, y0, x1, y1, r, c):
        self.rect(x0 + r, y0, x1 - r, y1, c)
        self.rect(x0, y0 + r, x1, y1 - r, c)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, c)

    def line(self, x0, y0, x1, y1, c, wdt=1):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        x, y = x0, y0
        while True:
            for ox in range(-wdt // 2, wdt // 2 + 1):
                for oy in range(-wdt // 2, wdt // 2 + 1):
                    self.px(x + ox, y + oy, c)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy; x += sx
            if e2 < dx:
                err += dx; y += sy

    def poly(self, pts, c):
        """Scanline polygon fill."""
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(int(x0 + (y - y0) * (x1 - x0) / (y1 - y0)))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.rect(xs[i], y, xs[i + 1] + 1, y + 1, c)

    def glow(self, cx, cy, radius, c, peak):
        """Warm radial glow, alpha fading with distance squared."""
        for y in range(max(0, cy - radius), min(self.h, cy + radius)):
            dy = (y - cy) / radius
            for x in range(max(0, cx - radius), min(self.w, cx + radius)):
                dx = (x - cx) / radius
                d2 = dx * dx + dy * dy
                if d2 < 1:
                    self.blend(x, y, c, peak * (1 - d2) * (1 - d2))

    def shade(self, cx, cy, rx, ry, a):
        """Darken an ellipse region (vignette helper)."""
        for y in range(max(0, cy - ry), min(self.h, cy + ry)):
            dy = (y - cy) / ry
            for x in range(max(0, cx - rx), min(self.w, cx + rx)):
                dx = (x - cx) / rx
                d2 = dx * dx + dy * dy
                if d2 < 1:
                    self.blend(x, y, (0, 0, 0), a * d2)


def eyes(cv, cx, cy, gap, r, look=(0, 0)):
    """Two dot eyes looking in direction `look` (dx, dy in px)."""
    for ex in (cx - gap, cx + gap):
        cv.circle(ex, cy, r, (245, 245, 240))
        cv.circle(ex + look[0], cy + look[1], max(2, r // 2), (20, 20, 24))


def container(cv, x, y, w, h, body, lid, look=(0, 0), lid_tilt=0):
    """A leftover container: rounded body, lid, two eyes."""
    cv.rrect(x, y, x + w, y + h, 12, body)
    cv.rrect(x - 3 + lid_tilt, y - 10, x + w + 3 + lid_tilt, y + 8, 8, lid)
    # rim shadow under lid
    cv.rect(x, y + 6, x + w, y + 12, tuple(max(0, v - 25) for v in body))
    eyes(cv, x + w // 2, y + h // 2 + 4, w // 6, 9, look)
    # tiny mouth
    cv.ellipse(x + w // 2, y + h - 12, 6, 3, (30, 20, 20))


def draw():
    cv = Canvas(W, H)
    # --- fridge shell: dark outside, lighter interior ---
    cv.rect(0, 0, W, H, (10, 14, 20))
    cv.vgrad(64, 44, 960, 980, (49, 64, 90), (26, 34, 48))
    # side shading inside the fridge
    for x in range(64, 130):
        a = 0.45 * (1 - (x - 64) / 66)
        for y in range(44, 980):
            cv.blend(x, y, (0, 0, 0), a)
    for x in range(894, 960):
        a = 0.45 * ((x - 894) / 66)
        for y in range(44, 980):
            cv.blend(x, y, (0, 0, 0), a)
    # bulb glow first (under the bulb, over the walls)
    cv.glow(512, 96, 330, (255, 214, 130), 0.55)
    # bulb socket + bulb
    cv.rect(496, 52, 528, 78, (40, 44, 52))
    cv.circle(512, 96, 26, (255, 233, 168))
    cv.circle(512, 96, 16, (255, 246, 210))
    # wall clock, 3:00 (hour hand to 3, minute hand to 12)
    cv.circle(858, 118, 38, (32, 36, 44))
    cv.circle(858, 118, 32, (242, 237, 224))
    cv.line(858, 118, 880, 118, (30, 30, 34), 4)   # hour hand -> 3
    cv.line(858, 118, 858, 94, (30, 30, 34), 4)    # minute hand -> 12
    cv.circle(858, 118, 4, (30, 30, 34))
    # shelves
    for sy in (300, 566, 800):
        cv.rect(84, sy, 940, sy + 16, (70, 88, 110))
        cv.rect(84, sy + 16, 940, sy + 22, (40, 52, 70))
        cv.rect(84, sy, 940, sy + 3, (110, 130, 155))

    # --- top shelf: the cake that pretends it was never touched ---
    # cake body + frosting
    cv.rrect(250, 210, 410, 292, 18, (196, 142, 96))
    cv.ellipse(330, 212, 80, 22, (250, 240, 225))
    cv.rrect(250, 210, 410, 232, 18, (250, 240, 225))
    # the missing slice: diagonal wedge bitten out of the right side,
    # plus the slice itself on a plate beside the cake
    cv.poly([(368, 206), (410, 244), (410, 292), (392, 292)], (26, 34, 48))
    cv.ellipse(472, 286, 42, 9, (200, 205, 215))
    cv.poly([(448, 284), (472, 240), (496, 284)], (196, 142, 96))
    cv.poly([(458, 268), (472, 240), (486, 268)], (250, 240, 225))
    cv.poly([(464, 276), (472, 240), (480, 276)], (196, 142, 96))
    # fork stuck in the cake
    cv.line(356, 198, 374, 166, (210, 214, 220), 5)
    cv.line(364, 168, 372, 152, (210, 214, 220), 4)
    cv.line(371, 170, 379, 154, (210, 214, 220), 4)
    cv.line(378, 172, 386, 156, (210, 214, 220), 4)
    # guilty eyes, glancing sideways at the missing slice
    eyes(cv, 320, 258, 22, 10, look=(5, 0))
    # jam jar
    cv.rrect(620, 226, 700, 292, 12, (150, 40, 44))
    cv.rrect(624, 218, 696, 234, 8, (210, 190, 170))
    cv.circle(660, 262, 12, (190, 70, 70))

    # --- middle shelf: the leftovers' meeting ---
    # speaker's stack of books (wider than the speaker, so they read)
    cv.rect(450, 426, 574, 444, (122, 74, 58))
    cv.rect(454, 444, 570, 462, (58, 90, 122))
    # table (small plate) the circle gathers around -- kept visible
    # between the front listeners
    cv.ellipse(512, 500, 106, 24, (200, 180, 144))
    cv.ellipse(512, 496, 106, 22, (214, 196, 160))
    # speaker container, standing on the books, arm raised
    container(cv, 472, 348, 82, 78, (63, 143, 122), (140, 200, 185), look=(0, 2))
    cv.line(554, 386, 594, 350, (63, 143, 122), 9)
    cv.circle(596, 348, 8, (63, 143, 122))
    # open mouth, mid-speech
    cv.ellipse(513, 408, 8, 6, (30, 20, 20))
    # four listeners in a circle, all facing the speaker
    container(cv, 344, 450, 86, 66, (199, 123, 58), (230, 170, 110), look=(6, -3), lid_tilt=4)
    container(cv, 594, 450, 86, 66, (106, 154, 74), (160, 200, 130), look=(-6, -3), lid_tilt=-4)
    container(cv, 388, 514, 78, 58, (122, 90, 154), (170, 140, 200), look=(4, -5))
    container(cv, 558, 514, 78, 58, (168, 74, 74), (210, 120, 120), look=(-4, -5))

    # --- bottom shelf: the milk standing guard ---
    # pickle jar, peeking
    cv.rrect(170, 660, 250, 760, 12, (90, 130, 70))
    cv.rrect(174, 650, 246, 668, 8, (200, 190, 160))
    cv.circle(200, 700, 14, (120, 160, 90))
    cv.circle(222, 722, 12, (120, 160, 90))
    eyes(cv, 210, 686, 16, 8, look=(6, 0))
    # eggs
    cv.ellipse(430, 758, 40, 14, (200, 205, 215))
    cv.ellipse(418, 742, 16, 20, (240, 235, 220))
    cv.ellipse(446, 742, 16, 20, (240, 235, 220))
    # milk carton, standing at attention by the door
    cv.rrect(720, 660, 802, 792, 8, (232, 228, 216))
    cv.poly([(720, 660), (761, 622), (802, 660)], (210, 224, 238))
    cv.rect(720, 700, 802, 716, (70, 110, 170))
    cv.rect(720, 742, 802, 748, (70, 110, 170))
    eyes(cv, 761, 690, 16, 9, look=(0, 0))
    # the spoon it holds like a spear
    cv.line(806, 700, 812, 636, (210, 214, 220), 4)
    cv.ellipse(813, 628, 7, 11, (210, 214, 220))

    # --- crisper drawer ---
    cv.rrect(100, 840, 924, 952, 14, (58, 74, 94))
    cv.rrect(112, 852, 912, 940, 10, (74, 94, 116))
    cv.ellipse(300, 900, 60, 26, (90, 140, 80))
    cv.poly([(520, 912), (560, 872), (600, 912)], (200, 120, 50))
    cv.poly([(640, 912), (672, 878), (704, 912)], (200, 120, 50))
    cv.rect(420, 888, 500, 900, (40, 52, 66))  # drawer handle
    return cv


def png_bytes(cv):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)
        raw += cv.buf[y * cv.w * 3:(y + 1) * cv.w * 3]

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    cv = draw()
    data = png_bytes(cv)
    assert len(data) <= 1048576, len(data)
    assert cv.w <= 1024 and cv.h <= 1024
    os.makedirs("/output", exist_ok=True)
    path = "/output/entry.png"
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
