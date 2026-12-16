#!/usr/bin/env python3
"""Snowman on His First Beach Job: The Melting Ice Cream Seller.

Pure-stdlib deterministic renderer: draws one original 1024x1024 picture
and writes it to $MAKEFUN_OUTPUT_DIR/entry.png (default ./output).

Three original candidates drafted for this brief:
1. CHOSEN - A proud snowman behind his ice-cream cart in full sun, paper
   cap sliding, carrot nose drooping, one stick arm waving at customers,
   the other holding out a cone whose white scoop matches the fresh
   scoop-shaped crater in the side of his head: he is both vendor and
   inventory. Melt drips fall, a puddle spreads under the cart, yet his
   brave grin says he is absolutely not melting. Reads in one glance:
   snowman + beach + ice-cream cart + melting, with the crater twist.
2. REJECTED - Snowman lifeguard on a tall chair blowing a whistle while
   his lower half puddles. Funny, but it drops the ice-cream-seller half
   of the title and the joke needs a second look to land.
3. REJECTED - Snowman hiding inside his own freezer cart with only his
   head and a serving arm poking out. Cute, but the face and pose (the
   charm the judge weighs) would be mostly hidden by the box.

No text, no logos, no known characters. Rendered at 2x and box-averaged
down for smooth edges; identical bytes on every run.
"""

import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S           # internal canvas
OUT = 1024                 # final picture size

# ---------------------------------------------------------------- canvas
px = bytearray(W * H * 3)


def _span(y, x0, x1, rgb, alpha=255):
    """Fill one horizontal span (internal coords), optionally blended."""
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        px[i:i + n * 3] = bytes(rgb) * n
    else:
        r, g, b = rgb
        a = alpha
        ia = 255 - a
        for k in range(i, i + n * 3, 3):
            px[k] = (r * a + px[k] * ia) // 255
            px[k + 1] = (g * a + px[k + 1] * ia) // 255
            px[k + 2] = (b * a + px[k + 2] * ia) // 255


def rect(x0, y0, x1, y1, rgb, alpha=255):
    for y in range(int(y0 * S), int(y1 * S)):
        _span(y, x0 * S, x1 * S, rgb, alpha)


def vgrad(x0, y0, x1, y1, top, bottom):
    """Vertical gradient rectangle (picture coords)."""
    ya, yb = int(y0 * S), int(y1 * S)
    for y in range(ya, yb):
        t = (y - ya) / max(1, yb - ya - 1)
        rgb = tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3))
        _span(y, x0 * S, x1 * S, rgb)


def ellipse(cx, cy, rx, ry, rgb, alpha=255):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(y, cx - dx, cx + dx, rgb, alpha)


def circle(cx, cy, r, rgb, alpha=255):
    ellipse(cx, cy, r, r, rgb, alpha)


def ring_ellipse(cx, cy, rx, ry, width, rgb, alpha=255):
    """Ellipse outline: filled outer shape minus a smaller inner one is
    faked by drawing the outline colour, then caller redraws interior;
    here we stamp the boundary band directly."""
    steps = max(64, int(2 * math.pi * max(rx, ry) * S / 2))
    for i in range(steps + 1):
        a = 2 * math.pi * i / steps
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), width / 2,
               rgb, alpha)


def poly(points, rgb, alpha=255):
    """Scanline polygon fill (picture coords)."""
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(y, nodes[i], nodes[i + 1], rgb, alpha)


def line(x1, y1, x2, y2, width, rgb, alpha=255):
    """Thick round-capped line: circles stamped along the segment."""
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist * S / 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, rgb, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, rgb, alpha=255):
    """Elliptical arc, angles in degrees (0 = right, 90 = down)."""
    steps = max(16, int(abs(a1 - a0) * max(rx, ry) * S / 60))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), width / 2,
               rgb, alpha)


def rrect(x0, y0, x1, y1, r, rgb, alpha=255):
    rect(x0 + r, y0, x1 - r, y1, rgb, alpha)
    rect(x0, y0 + r, x1, y1 - r, rgb, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, rgb, alpha)


def drip(cx, cy, w, h, rgb, alpha=255):
    """A falling melt drop: round bottom, pointed top."""
    ellipse(cx, cy + h * 0.18, w / 2, h * 0.34, rgb, alpha)
    poly([(cx - w * 0.42, cy + h * 0.18), (cx + w * 0.42, cy + h * 0.18),
          (cx, cy - h * 0.5)], rgb, alpha)


# ---------------------------------------------------------------- palette
SKY_TOP = (38, 154, 216)
SKY_LOW = (178, 233, 248)
SEA_TOP = (24, 158, 180)
SEA_LOW = (64, 196, 198)
SAND_TOP = (250, 226, 158)
SAND_LOW = (238, 192, 106)
SUN = (255, 205, 44)
SUN_EDGE = (255, 166, 32)
WHITE = (255, 255, 255)
SNOW_SHADE = (196, 224, 242)
SNOW_LINE = (120, 168, 205)
INK = (38, 48, 74)
CARROT = (246, 124, 32)
CARROT_DK = (214, 92, 18)
STICK = (122, 78, 44)
RED = (232, 64, 72)
RED_DK = (196, 40, 56)
TEAL = (18, 168, 168)
CREAM = (255, 246, 226)
PINK = (255, 150, 178)
MINT = (140, 230, 190)
CHOCO = (122, 72, 44)
CONE = (222, 158, 84)
CONE_DK = (184, 118, 54)
CHEEK = (255, 150, 150)
PUDDLE = (150, 214, 240)


# ---------------------------------------------------------------- scene
def background():
    vgrad(0, 0, 1024, 520, SKY_TOP, SKY_LOW)
    # sun with rays, top right: the villain of the piece
    for i in range(12):
        a = math.radians(i * 30 + 8)
        x1, y1 = 858 + 96 * math.cos(a), 150 + 96 * math.sin(a)
        x2, y2 = 858 + 138 * math.cos(a), 150 + 138 * math.sin(a)
        line(x1, y1, x2, y2, 17, SUN_EDGE)
    circle(858, 150, 104, SUN, alpha=70)
    circle(858, 150, 84, SUN)
    circle(858, 150, 84, SUN_EDGE, alpha=0)
    ring_ellipse(858, 150, 84, 84, 7, SUN_EDGE)
    ellipse(830, 122, 30, 20, (255, 232, 140))
    # clouds
    for cx, cy, s in ((185, 128, 1.0), (600, 88, 0.72), (96, 268, 0.6)):
        for dx, dy, r in ((-62, 10, 40), (0, -14, 54), (64, 12, 42),
                          (0, 16, 48)):
            circle(cx + dx * s, cy + dy * s, r * s, WHITE, alpha=235)
    # seagulls
    for cx, cy, s in ((330, 150, 1.0), (430, 105, 0.7), (700, 215, 0.8)):
        arc(cx - 17 * s, cy, 18 * s, 12 * s, 200, 335, 5, INK, alpha=170)
        arc(cx + 17 * s, cy, 18 * s, 12 * s, 205, 340, 5, INK, alpha=170)
    # sea and sand
    vgrad(0, 492, 1024, 648, SEA_TOP, SEA_LOW)
    for i, (wx, wy, wl) in enumerate(((60, 540, 120), (300, 575, 150),
                                      (700, 545, 130), (880, 590, 110),
                                      (150, 605, 130), (560, 612, 120))):
        arc(wx + wl / 2, wy, wl / 2, 13, 15, 165, 6, WHITE, alpha=190)
    vgrad(0, 640, 1024, 1024, SAND_TOP, SAND_LOW)
    ellipse(512, 648, 560, 26, (255, 244, 200))
    # deterministic sand speckles
    seed = 1234567
    for _ in range(420):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = 668 + seed % 344
        circle(x, y, 2.2, (222, 176, 96), alpha=160)


def umbrella():
    # tilted beach umbrella behind the seller, left side
    line(212, 792, 268, 322, 13, (150, 96, 58))
    cx, cy, rx, ry = 268, 330, 252, 108
    # canopy: striped half-dome built from wedge polygons
    for i in range(8):
        a0 = math.pi + i * math.pi / 8
        a1 = math.pi + (i + 1) * math.pi / 8
        pts = [(cx, cy)]
        for k in range(9):
            a = a0 + (a1 - a0) * k / 8
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        poly(pts, RED if i % 2 == 0 else WHITE)
    # scalloped rim hanging along the canopy's lower edge
    for i in range(8):
        x = cx - rx + (i + 0.5) * (2 * rx / 8)
        circle(x, cy + 2, 16, RED_DK if i % 2 == 0 else (226, 238, 248))
    line(cx, cy - ry, cx, cy - ry - 34, 9, RED_DK)
    circle(cx, cy - ry - 40, 11, RED)


def snowman():
    cx = 500
    # soft ground shadow (mostly hidden by the cart, edges show)
    ellipse(cx, 952, 300, 40, (214, 164, 84), alpha=150)
    # stick arms behind the body
    line(348, 612, 228, 470, 19, STICK)          # waving arm
    line(228, 470, 196, 414, 13, STICK)
    line(228, 470, 240, 404, 13, STICK)
    line(228, 470, 282, 428, 13, STICK)
    line(656, 612, 782, 516, 19, STICK)          # serving arm
    line(782, 516, 812, 478, 13, STICK)
    line(782, 516, 830, 506, 13, STICK)
    # body: outline pass, fill, cool shading on the sun side
    ellipse(cx, 668, 212, 218, SNOW_LINE)
    ellipse(cx, 668, 203, 209, WHITE)
    ellipse(cx + 96, 712, 118, 168, SNOW_SHADE, alpha=110)
    ellipse(cx - 78, 596, 84, 110, WHITE, alpha=160)
    # melting slump blobs at the body's sides
    ellipse(cx - 196, 742, 44, 62, WHITE)
    ellipse(cx + 198, 726, 40, 72, WHITE)
    ring_ellipse(cx - 196, 742, 44, 62, 5, SNOW_LINE, alpha=140)
    ring_ellipse(cx + 198, 726, 40, 72, 5, SNOW_LINE, alpha=140)
    # striped apron
    poly([(cx - 118, 566), (cx + 118, 566), (cx + 142, 770),
          (cx - 142, 770)], TEAL)
    for i in range(-2, 3):
        x = cx + i * 52
        poly([(x - 13, 566), (x + 13, 566), (x + 17, 770), (x - 17, 770)],
             WHITE, alpha=235)
    line(cx - 118, 566, cx - 142, 770, 6, (12, 128, 132))
    line(cx + 118, 566, cx + 142, 770, 6, (12, 128, 132))
    # bow tie at the neck
    poly([(cx, 540), (cx - 56, 514), (cx - 56, 566)], RED)
    poly([(cx, 540), (cx + 56, 514), (cx + 56, 566)], RED)
    circle(cx, 540, 15, RED_DK)
    # head, slightly squashed by the heat
    ellipse(cx, 388, 152, 142, SNOW_LINE)
    ellipse(cx, 388, 143, 133, WHITE)
    ellipse(cx + 78, 440, 62, 82, SNOW_SHADE, alpha=70)
    ellipse(cx - 56, 330, 58, 66, WHITE, alpha=170)
    # the scoop crater: where today's special came from, fully inside
    # the head's silhouette so it reads as a hollow, not an ear
    ellipse(cx - 76, 308, 44, 30, (198, 226, 244))
    arc(cx - 76, 308, 44, 30, 80, 310, 8, SNOW_LINE)
    arc(cx - 76, 312, 31, 20, 110, 330, 6, (160, 198, 230))
    drip(cx - 104, 348, 15, 28, PUDDLE)
    # paper soda-jerk cap, sliding sideways as he melts; it overlaps
    # the head so it sits on him rather than floating
    poly([(cx - 34, 300), (cx + 104, 262), (cx + 118, 196), (cx - 6, 224)],
         WHITE)
    poly([(cx - 34, 300), (cx + 104, 262), (cx + 110, 232), (cx - 20, 266)],
         TEAL)
    line(cx - 6, 224, cx + 118, 196, 7, SNOW_LINE)
    line(cx - 34, 300, cx + 104, 262, 6, (12, 128, 132))
    # brave face: eyes glancing up at the sun, grin held firm
    for ex in (cx - 50, cx + 50):
        ellipse(ex, 382, 27, 33, WHITE)
        ring_ellipse(ex, 382, 27, 33, 5, SNOW_LINE)
        circle(ex + 10, 370, 13, INK)
        circle(ex + 15, 364, 5, WHITE)
    arc(cx - 52, 332, 34, 20, 195, 330, 9, INK)   # raised brows
    arc(cx + 52, 332, 34, 20, 210, 345, 9, INK)
    # drooping carrot nose, thick at the base and wilting at the tip
    poly([(cx - 20, 386), (cx + 22, 442), (cx + 110, 472)], CARROT)
    circle(cx, 414, 17, CARROT)
    poly([(cx - 20, 386), (cx + 22, 442), (cx + 44, 446)], CARROT_DK,
         alpha=110)
    line(cx + 34, 422, cx + 46, 444, 7, CARROT_DK)
    line(cx + 62, 438, cx + 72, 456, 7, CARROT_DK)
    # brave grin, held firm
    arc(cx - 10, 450, 58, 42, 15, 160, 12, INK)
    drip(cx + 34, 512, 16, 30, PUDDLE)
    ellipse(cx - 96, 448, 30, 19, CHEEK, alpha=150)
    ellipse(cx + 98, 448, 30, 19, CHEEK, alpha=150)
    # melt drops on the forehead and flying off the wave
    drip(cx + 104, 330, 20, 34, PUDDLE)
    drip(cx - 128, 372, 17, 30, PUDDLE)
    drip(176, 392, 16, 28, PUDDLE)
    drip(300, 420, 14, 24, PUDDLE)


def cone_in_hand():
    # the cone he is proudly serving: white scoop = himself, pink on top
    cx, cy = 838, 452
    poly([(cx - 52, cy + 38), (cx + 52, cy + 38), (cx, cy + 168)], CONE)
    for i in range(-2, 3):
        line(cx + i * 20, cy + 44, cx + i * 7, cy + 150, 5, CONE_DK,
             alpha=170)
        line(cx - 44 + abs(i) * 4, cy + 62 + i * 0, cx + 44 - abs(i) * 4,
             cy + 62, 4, CONE_DK, alpha=120)
    ring_ellipse(cx, cy + 38, 52, 13, 6, CONE_DK)
    ellipse(cx, cy + 38, 50, 12, (240, 190, 120))
    # white scoop with a melt drip running down the cone
    circle(cx, cy - 6, 56, SNOW_LINE)
    circle(cx, cy - 6, 49, WHITE)
    ellipse(cx - 18, cy - 28, 20, 15, WHITE)
    drip(cx + 34, cy + 62, 20, 44, WHITE)
    drip(cx - 40, cy + 52, 16, 34, WHITE)
    # pink scoop on top, already sliding
    circle(cx + 8, cy - 74, 42, (226, 110, 142))
    circle(cx + 8, cy - 74, 36, PINK)
    ellipse(cx - 6, cy - 92, 15, 11, (255, 196, 214))
    drip(cx + 40, cy - 38, 17, 36, PINK)
    circle(cx + 8, cy - 122, 13, RED)            # cherry
    arc(cx + 8, cy - 138, 12, 14, 250, 360, 5, STICK)


def cart():
    # counter across the front: this is his shop
    rrect(148, 738, 876, 928, 26, RED_DK)
    rrect(158, 748, 866, 918, 20, CREAM)
    # striped valance along the top edge
    for i in range(12):
        x = 158 + i * 59
        rect(x, 748, x + 59, 792, RED if i % 2 == 0 else WHITE)
        circle(x + 29, 792, 29, RED if i % 2 == 0 else WHITE)
    rect(158, 748, 866, 758, RED_DK)
    # flavour tubs on the counter
    for i, (tx, flavour) in enumerate(((268, PINK), (402, MINT),
                                       (622, CHOCO), (756, (255, 214, 120)))):
        rrect(tx - 56, 706, tx + 56, 752, 10, (176, 196, 210))
        ellipse(tx, 708, 56, 17, flavour)
        ellipse(tx - 18, 702, 20, 8, WHITE, alpha=130)
        circle(tx + 26, 700, 13, flavour)
    # big cone emblem on the front (no text needed)
    cx, cy = 512, 838
    circle(cx, cy, 66, TEAL)
    ring_ellipse(cx, cy, 66, 66, 7, (12, 128, 132))
    poly([(cx - 26, cy + 2), (cx + 26, cy + 2), (cx, cy + 52)], CONE)
    circle(cx, cy - 18, 30, WHITE)
    circle(cx, cy - 44, 20, PINK)
    # side panels and wheels
    for px_ in (212, 812):
        rrect(px_ - 34, 812, px_ + 34, 884, 12, (255, 236, 198))
        ring_ellipse(px_, 848, 34, 36, 5, (226, 196, 150))
    for wx in (252, 772):
        circle(wx, 936, 40, INK)
        circle(wx, 936, 26, (120, 134, 156))
        circle(wx, 936, 11, CREAM)
    # melt dripping off the counter edge into the puddle
    drip(330, 944, 22, 40, WHITE)
    drip(690, 950, 18, 34, WHITE)


def foreground():
    # the puddle he is becoming, spreading under the cart
    ellipse(512, 972, 348, 42, PUDDLE, alpha=215)
    ellipse(300, 958, 130, 26, PUDDLE, alpha=200)
    ellipse(730, 960, 150, 28, PUDDLE, alpha=200)
    arc(512, 972, 200, 26, 10, 170, 6, WHITE, alpha=200)
    arc(400, 966, 90, 16, 10, 170, 5, WHITE, alpha=180)
    # beach ball and starfish for the sand corners
    circle(936, 876, 46, WHITE)
    arc(936, 876, 46, 46, 200, 320, 26, RED)
    arc(936, 876, 46, 46, 20, 140, 26, TEAL)
    ring_ellipse(936, 876, 46, 46, 5, SNOW_LINE)
    for i in range(5):
        a = math.radians(-90 + i * 72)
        line(84, 930, 84 + 42 * math.cos(a), 930 + 42 * math.sin(a), 21,
             (255, 150, 80))
    circle(84, 930, 17, (255, 170, 100))
    # fallen melt drops mid-air
    drip(196, 640, 18, 32, PUDDLE)
    drip(884, 668, 16, 28, PUDDLE)


# ---------------------------------------------------------------- output
def downsample():
    """Box-average the 2x canvas down to 1024x1024 rows of RGB bytes."""
    rows = []
    for y in range(OUT):
        row = bytearray(OUT * 3)
        top = (2 * y) * W * 3
        bot = (2 * y + 1) * W * 3
        for x in range(OUT):
            i = top + 6 * x
            j = bot + 6 * x
            o = 3 * x
            row[o] = (px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2
            row[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4]) >> 2
            row[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    background()
    umbrella()
    snowman()
    cone_in_hand()
    cart()
    foreground()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "output"
    os.makedirs(out_dir, exist_ok=True)
    data = png_bytes(downsample())
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)
    os.chmod(path, 0o644)
    print(f"wrote {path} ({len(data)} bytes, {OUT}x{OUT})")


if __name__ == "__main__":
    main()
