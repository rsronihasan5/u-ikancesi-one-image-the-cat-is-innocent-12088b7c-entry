#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A single-frame visual gag drawn procedurally with the Python standard
library only: a cat sits serenely in the goldfish bowl, halo overhead,
eyes closed in perfect innocence -- while the displaced goldfish stares
at it from a drinking glass beside the bowl, wet pawprints trailing
between the two.  No caption; the clue carries the joke.

Writes /output/entry.png (1024x1024, well under 1 MiB).
"""

import math
import os
import struct
import zlib

W = H = 1024          # final image size
SS = 2                # supersampling factor for anti-aliasing
BW, BH = W * SS, H * SS

# Palette: warm cream room, teal table, charcoal cat, vivid orange fish.
CREAM = (255, 243, 214)
CREAM_D = (250, 231, 193)
TEAL = (23, 140, 140)
TEAL_D = (16, 108, 112)
TEAL_L = (120, 205, 200)
WATER = (150, 222, 232)
WATER_D = (94, 190, 212)
GLASS = (205, 240, 246)
CAT = (74, 74, 92)          # charcoal blue-grey
CAT_D = (56, 56, 74)
CAT_L = (240, 236, 228)     # cream muzzle / paws / belly
PINK = (244, 150, 160)
PINK_D = (232, 110, 128)
ORANGE = (250, 140, 40)
ORANGE_D = (226, 105, 22)
GOLD = (252, 196, 60)
INK = (38, 38, 52)
WHITE = (255, 255, 255)

buf = [bytearray(BW * 3) for _ in range(BH)]


def _span(y, x0, x1, color, alpha=255):
    """Fill one supersampled scanline span."""
    if y < 0 or y >= BH:
        return
    x0 = max(0, int(x0))
    x1 = min(BW - 1, int(x1))
    if x1 < x0:
        return
    row = buf[y]
    r, g, b = color
    if alpha == 255:
        row[x0 * 3:(x1 + 1) * 3] = bytes((r, g, b)) * (x1 - x0 + 1)
    else:
        ia = 255 - alpha
        for x in range(x0, x1 + 1):
            i = x * 3
            row[i] = (r * alpha + row[i] * ia) // 255
            row[i + 1] = (g * alpha + row[i + 1] * ia) // 255
            row[i + 2] = (b * alpha + row[i + 2] * ia) // 255


def rect(x0, y0, x1, y1, color, alpha=255):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        _span(y, x0 * SS, x1 * SS, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255, y_min=None):
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    if y_min is not None:
        y0 = max(y0, int(y_min * SS))
    for y in range(y0, y1 + 1):
        dy = ((y / SS) - cy) / ry
        if abs(dy) >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - dy * dy)
        _span(y, (cx - dx) * SS, (cx + dx) * SS, color, alpha)


def ellipse_ring(cx, cy, rx, ry, thick, color, alpha=255,
                 a0=0.0, a1=360.0):
    """Ellipse outline (optionally an arc, degrees, 0 = +x, clockwise)."""
    steps = max(24, int(abs(a1 - a0) * 2))
    pts = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, thick, color, alpha)


def polygon(points, color, alpha=255):
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(points)
    for y in range(y0, y1 + 1):
        fy = y / SS
        xs = []
        for i in range(n):
            x1, yy1 = points[i]
            x2, yy2 = points[(i + 1) % n]
            if (yy1 <= fy < yy2) or (yy2 <= fy < yy1):
                xs.append(x1 + (fy - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, xs[i] * SS, xs[i + 1] * SS, color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def thick_line(p1, p2, width, color, alpha=255):
    (x1, y1), (x2, y2) = p1, p2
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
             (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color, alpha)
    circle(x1, y1, width / 2, color, alpha)
    circle(x2, y2, width / 2, color, alpha)


def polyline(points, width, color, alpha=255):
    for a, b in zip(points, points[1:]):
        thick_line(a, b, width, color, alpha)


def bezier(p0, p1, p2, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return pts


def pawprint(cx, cy, scale, color, alpha=255, flip=1):
    ellipse(cx, cy, 17 * scale, 13 * scale, color, alpha)
    for dx, dy in ((-19, -14), (-7, -20), (7, -20), (19, -14)):
        ellipse(cx + dx * scale * flip, cy + dy * scale,
                6.5 * scale, 8 * scale, color, alpha)


def draw():
    # ---- room ------------------------------------------------------
    rect(0, 0, W, H, CREAM)
    circle(430, 470, 400, CREAM_D)                 # soft backdrop disc
    rect(0, 848, W, H, TEAL)                       # table
    rect(0, 848, W, 864, TEAL_D)
    ellipse(430, 868, 350, 30, TEAL_D)             # bowl shadow
    ellipse(812, 864, 118, 20, TEAL_D)             # glass shadow

    # ---- cat body behind the bowl glass ----------------------------
    ellipse(430, 640, 215, 230, CAT)               # body in the bowl
    ellipse(430, 700, 130, 150, CAT_L)             # cream belly

    # tail curling out over the right rim, tip flicked up
    tail = (bezier((596, 656), (738, 648), (752, 540), 24) +
            bezier((752, 540), (758, 452), (682, 428), 24))
    polyline(tail, 46, CAT)
    for tx, ty in ((748, 512), (744, 476)):
        thick_line((tx - 21, ty + 6), (tx + 21, ty - 6), 13, CAT_D)
    circle(678, 428, 24, CAT)

    # ---- head ------------------------------------------------------
    # ears
    polygon([(300, 292), (282, 128), (408, 214)], CAT)
    polygon([(560, 292), (578, 128), (452, 214)], CAT)
    polygon([(312, 268), (300, 168), (378, 224)], PINK)
    polygon([(548, 268), (560, 168), (482, 224)], PINK)
    # skull
    ellipse(430, 352, 178, 162, CAT)
    # forehead stripes
    for dx in (-56, 0, 56):
        polyline(bezier((430 + dx, 202), (430 + dx, 234),
                        (430 + dx * 0.8, 258), 12), 15, CAT_D)
    # cream muzzle
    ellipse(430, 434, 104, 72, CAT_L)
    # closed, serene eyes (downward arcs = blissful innocence)
    ellipse_ring(356, 360, 40, 30, 13, INK, a0=15, a1=165)
    # right eye: one guilty side-glance at the fish, lid half lowered
    ellipse(504, 368, 38, 34, WHITE)
    circle(522, 376, 17, INK)
    circle(528, 369, 6, WHITE)
    ellipse_ring(504, 360, 40, 30, 13, INK, a0=185, a1=355)
    # nose + tiny contented mouth
    polygon([(412, 414), (448, 414), (430, 434)], PINK_D)
    polyline(bezier((430, 434), (424, 452), (402, 454), 14), 8, INK)
    polyline(bezier((430, 434), (436, 452), (458, 454), 14), 8, INK)
    # blush
    ellipse(306, 424, 34, 20, PINK, alpha=150)
    ellipse(554, 424, 34, 20, PINK, alpha=150)
    # whiskers
    for s in (-1, 1):
        for dy, tilt in ((-16, -26), (2, 0), (20, 26)):
            thick_line((430 + s * 78, 428 + dy),
                       (430 + s * 188, 428 + dy + tilt), 6, INK)

    # halo, floating a little too proudly
    ellipse_ring(430, 108, 92, 26, 17, GOLD)
    ellipse_ring(430, 108, 92, 26, 6, (255, 226, 140))

    # ---- fishbowl (glass over body, cat head above the rim) --------
    # water + glass body: big round bowl, flat-ish base
    ellipse(430, 618, 322, 252, WATER, alpha=120, y_min=500)
    ellipse(430, 660, 322, 212, WATER_D, alpha=70, y_min=540)
    # rim
    ellipse(430, 522, 252, 50, GLASS, alpha=120)
    ellipse_ring(430, 522, 252, 50, 10, TEAL_L)
    # bubbles rising around the bather
    for cx, cy, r in ((252, 612, 20), (286, 556, 13), (606, 600, 17),
                      (576, 544, 11), (330, 668, 12), (540, 676, 14)):
        circle(cx, cy, r, WHITE, alpha=110)
        circle(cx - r * 0.35, cy - r * 0.35, r * 0.32, WHITE, alpha=170)
    # glass highlight sweep
    polyline(bezier((196, 560), (176, 660), (238, 762), 30), 26,
             WHITE, alpha=90)
    # bowl outline + base
    ellipse_ring(430, 618, 322, 252, 9, TEAL_L, a0=8, a1=172)
    ellipse(430, 856, 150, 20, TEAL_L)

    # front paws draped primly over the rim, together
    for cx in (372, 488):
        ellipse(cx, 556, 44, 62, CAT)
        ellipse(cx, 588, 40, 38, CAT_L)
        for dx in (-18, 0, 18):                    # toe beans lines
            thick_line((cx + dx, 572), (cx + dx, 600), 6, PINK_D)

    # ---- the displaced goldfish in a drinking glass ----------------
    gx, gy = 812, 848                              # glass base centre
    # glass walls (trapezoid, wider at top)
    polygon([(gx - 96, 548), (gx + 96, 548), (gx + 76, gy),
             (gx - 76, gy)], GLASS, alpha=150)
    polygon([(gx - 88, 592), (gx + 88, 592), (gx + 76, gy),
             (gx - 76, gy)], WATER, alpha=170)     # water in the glass
    # fish, facing the cat, mouth in a small shocked O
    ellipse(gx - 4, 700, 54, 40, ORANGE)           # body
    polygon([(gx + 40, 700), (gx + 80, 662), (gx + 80, 738)], ORANGE_D)
    ellipse(gx - 8, 676, 28, 15, ORANGE_D)         # top fin
    circle(gx - 40, 688, 13, WHITE)                # eye
    circle(gx - 45, 688, 7, INK)                   # pupil, on the cat
    ellipse_ring(gx - 62, 712, 10, 13, 6, ORANGE_D)
    thick_line((gx - 58, 666), (gx - 28, 676), 8, ORANGE_D)  # witness brow  # O mouth
    ellipse_ring(gx + 8, 700, 32, 38, 7, ORANGE_D, a0=100, a1=260)
    for cx, cy, r in ((gx - 52, 626, 8), (gx - 36, 606, 6),
                      (gx + 44, 620, 7)):          # bubbles
        circle(cx, cy, r, WHITE, alpha=180)
    # glass outline + rim + highlight
    polyline([(gx - 96, 548), (gx - 76, gy), (gx + 76, gy),
              (gx + 96, 548)], 9, TEAL_L)
    ellipse_ring(gx, 548, 96, 17, 8, TEAL_L)
    thick_line((gx - 82, 580), (gx - 72, 760), 11, WHITE, alpha=110)

    # ---- evidence: wet pawprints from bowl to glass ----------------
    pawprint(630, 902, 1.3, TEAL_L, alpha=210, flip=1)
    pawprint(724, 952, 1.15, TEAL_L, alpha=180, flip=-1)
    pawprint(806, 900, 1.0, TEAL_L, alpha=150, flip=1)
    # splashed droplets on the table
    for cx, cy, r in ((150, 896, 10), (196, 926, 7), (676, 884, 8),
                      (120, 946, 6), (924, 912, 8)):
        ellipse(cx, cy, r * 1.5, r * 0.7, TEAL_L)


def downscale():
    rows = []
    for y in range(H):
        top, bot = buf[2 * y], buf[2 * y + 1]
        row = bytearray(W * 3)
        for x in range(W):
            i, j = 6 * x, 3 * x
            row[j] = (top[i] + top[i + 3] + bot[i] + bot[i + 3]) >> 2
            row[j + 1] = (top[i + 1] + top[i + 4] +
                          bot[i + 1] + bot[i + 4]) >> 2
            row[j + 2] = (top[i + 2] + top[i + 5] +
                          bot[i + 2] + bot[i + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = bytearray()
    prev = bytes(W * 3)
    for row in rows:
        # Paeth filter: flat art compresses far better than filter 0.
        out = bytearray(W * 3)
        for i, val in enumerate(row):
            a = row[i - 3] if i >= 3 else 0
            b = prev[i]
            c = prev[i - 3] if i >= 3 else 0
            p = a + b - c
            pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
            pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
            out[i] = (val - pred) & 0xFF
        raw.append(4)
        raw.extend(out)
        prev = row

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    draw()
    rows = downscale()
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    size = write_png(os.path.join(out_dir, "entry.png"), rows)
    print(f"wrote entry.png {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
