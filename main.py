#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

A stdlib-only program that draws one deterministic 1024x1024 PNG:
the leftovers hold a secret meeting around a tiny table, the milk
carton stands guard, and the cake -- under a DO NOT EAT note -- is
quietly missing a slice, with a trail of crumbs leading away.
No faces, no limbs, no living beings: objects only.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def put(x, y, c, a=1.0):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if a >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = c
        else:
            buf[i] = clamp(buf[i] * (1 - a) + c[0] * a)
            buf[i + 1] = clamp(buf[i + 1] * (1 - a) + c[1] * a)
            buf[i + 2] = clamp(buf[i + 2] * (1 - a) + c[2] * a)


def rect(x0, y0, x1, y1, c, a=1.0):
    x0, y0 = max(0, int(x0)), max(0, int(y0))
    x1, y1 = min(W - 1, int(x1)), min(H - 1, int(y1))
    if a >= 1.0:
        row = bytes(c) * (x1 - x0 + 1)
        for y in range(y0, y1 + 1):
            i = (y * W + x0) * 3
            buf[i:i + len(row)] = row
    else:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                put(x, y, c, a)


def rrect(x0, y0, x1, y1, r, c, a=1.0):
    for y in range(int(y0), int(y1) + 1):
        for x in range(int(x0), int(x1) + 1):
            dx = max(x0 + r - x, 0, x - (x1 - r))
            dy = max(y0 + r - y, 0, y - (y1 - r))
            if dx * dx + dy * dy <= r * r:
                put(x, y, c, a)


def ellipse(cx, cy, rx, ry, c, a=1.0):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        for x in range(int(cx - dx), int(cx + dx) + 1):
            put(x, y, c, a)


def circle(cx, cy, r, c, a=1.0):
    ellipse(cx, cy, r, r, c, a)


def ring(cx, cy, r, wdt, c, a=1.0):
    for y in range(int(cy - r - wdt), int(cy + r + wdt) + 1):
        for x in range(int(cx - r - wdt), int(cx + r + wdt) + 1):
            d = math.hypot(x - cx, y - cy)
            if r - wdt / 2 <= d <= r + wdt / 2:
                put(x, y, c, a)


def poly(pts, c, a=1.0):
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            for x in range(int(xs[i]), int(xs[i + 1]) + 1):
                put(x, y, c, a)


def line(x0, y0, x1, y1, wdt, c, a=1.0):
    steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for s in range(steps + 1):
        t = s / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, wdt / 2, c, a)


def shadow(cx, cy, rx, ry, a=0.28):
    ellipse(cx, cy, rx, ry, (18, 38, 58), a)


# tiny 5x7 bitmap font, only the letters this scene needs
FONT = {
    'D': ["1110", "1001", "1001", "1001", "1001", "1001", "1110"],
    'O': ["0110", "1001", "1001", "1001", "1001", "1001", "0110"],
    'N': ["1001", "1101", "1011", "1001", "1001", "1001", "1001"],
    'T': ["1111", "0110", "0110", "0110", "0110", "0110", "0110"],
    'E': ["1111", "1000", "1110", "1000", "1000", "1000", "1111"],
    'A': ["0110", "1001", "1001", "1111", "1001", "1001", "1001"],
    'M': ["1001", "1111", "1111", "1001", "1001", "1001", "1001"],
    'I': ["111", "010", "010", "010", "010", "010", "111"],
    'L': ["1000", "1000", "1000", "1000", "1000", "1000", "1111"],
    'K': ["1001", "1010", "1100", "1000", "1100", "1010", "1001"],
    '3': ["1110", "0001", "0010", "0110", "0001", "1001", "0110"],
    ':': ["0", "1", "0", "0", "0", "1", "0"],
    ' ': ["00"] * 7,
}


def text(x, y, s, scale, c):
    cx = x
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    rect(cx + gx * scale, y + gy * scale,
                         cx + (gx + 1) * scale - 1, y + (gy + 1) * scale - 1, c)
        cx += (len(glyph[0]) + 1) * scale
    return cx


def text_w(s, scale):
    return sum((len(FONT[ch][0]) + 1) * scale for ch in s) - scale


# ---------------- palette ----------------
NIGHT = (10, 18, 38)
WALL_TOP = (196, 228, 238)
WALL_BOT = (140, 186, 205)
SIDE = (112, 160, 182)
SHELF = (214, 240, 246)
SHELF_EDGE = (120, 172, 194)
INK = (30, 48, 66)
CREAM = (255, 248, 230)
WARM = (255, 214, 120)


def lerp(c1, c2, t):
    return tuple(clamp(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def background():
    rect(0, 0, W - 1, H - 1, NIGHT)
    # faint stars / kitchen darkness outside the fridge
    for i in range(90):
        x = (i * 173 + 41) % W
        y = (i * 271 + 17) % H
        if 60 < x < 964 and 40 < y < 984:
            continue
        circle(x, y, 1.6, (150, 180, 220), 0.5)
    # fridge body
    rrect(52, 30, 972, 994, 34, (88, 116, 140))
    rrect(66, 44, 958, 980, 26, (150, 190, 208))
    # interior gradient
    for y in range(70, 955):
        t = (y - 70) / 885
        rect(92, y, 932, y, lerp(WALL_TOP, WALL_BOT, t))
    # side walls (perspective)
    poly([(92, 70), (150, 128), (150, 896), (92, 954)], SIDE)
    poly([(932, 70), (874, 128), (874, 896), (932, 954)], SIDE)
    poly([(92, 70), (932, 70), (874, 128), (150, 128)], (226, 244, 250))
    poly([(92, 954), (932, 954), (874, 896), (150, 896)], (96, 140, 162))
    # back-wall panel lines
    for x in (300, 512, 724):
        rect(x, 128, x + 3, 896, (160, 200, 216), 0.55)
    # fridge light + glow
    for r in range(300, 40, -20):
        ellipse(512, 150, r * 1.5, r * 0.72, (255, 246, 205), 0.045)
    rrect(452, 84, 572, 122, 18, (255, 252, 224))
    rrect(452, 84, 572, 122, 18, WARM, 0.25)
    ellipse(512, 103, 44, 13, (255, 255, 240))
    # warm crack of light at the door edge (right)
    poly([(932, 120), (958, 160), (958, 900), (932, 940)], WARM, 0.85)
    poly([(932, 120), (944, 150), (944, 910), (932, 940)], (255, 236, 180), 0.9)


def shelf(y):
    poly([(150, y), (874, y), (932, y + 34), (92, y + 34)], SHELF)
    rect(92, y + 34, 932, y + 46, SHELF_EDGE)
    rect(92, y + 34, 932, y + 38, (235, 250, 252))


def jar(cx, base, w, h, lid, body, fill, label=None):
    shadow(cx, base + 6, w * 0.58, 12)
    rrect(cx - w / 2, base - h, cx + w / 2, base, 14, body)
    rrect(cx - w / 2 + 8, base - h + 26, cx + w / 2 - 8, base - 10, 10, fill)
    rrect(cx - w / 2 - 4, base - h - 22, cx + w / 2 + 4, base - h + 6, 8, lid)
    rect(cx - w / 2 + 12, base - h + 34, cx - w / 2 + 24, base - 26, (255, 255, 255), 0.35)
    if label:
        rrect(cx - w / 2 + 10, base - h * 0.52, cx + w / 2 - 10, base - h * 0.52 + 34, 6, CREAM)
        ellipse(cx, base - h * 0.52 + 17, 16, 10, label)


def container(cx, base, w, h, lid, body, lid_tilt=0):
    shadow(cx, base + 6, w * 0.6, 12)
    poly([(cx - w / 2, base - h), (cx + w / 2, base - h),
          (cx + w / 2 - 12, base), (cx - w / 2 + 12, base)], body)
    rect(cx - w / 2 + 14, base - h + 16, cx - w / 2 + 26, base - 18, (255, 255, 255), 0.3)
    if lid_tilt:
        poly([(cx - w / 2 - 6, base - h - 16 + lid_tilt), (cx + w / 2 + 6, base - h - 16 - lid_tilt),
              (cx + w / 2 + 6, base - h + 2 - lid_tilt), (cx - w / 2 - 6, base - h + 2 + lid_tilt)], lid)
    else:
        rrect(cx - w / 2 - 6, base - h - 18, cx + w / 2 + 6, base - h + 4, 8, lid)


def bottle(cx, base, w, h, c, cap):
    shadow(cx, base + 6, w * 0.6, 11)
    rrect(cx - w / 2, base - h * 0.72, cx + w / 2, base, 16, c)
    poly([(cx - w / 2, base - h * 0.70), (cx - w * 0.18, base - h * 0.92),
          (cx + w * 0.18, base - h * 0.92), (cx + w / 2, base - h * 0.70)], c)
    rect(cx - w * 0.18, base - h * 0.98, cx + w * 0.18, base - h * 0.90, cap)
    rrect(cx - w / 2 + 8, base - h * 0.52, cx + w / 2 - 8, base - h * 0.52 + 44, 6, CREAM)
    rect(cx - w / 2 + 12, base - h * 0.66, cx - w / 2 + 22, base - 24, (255, 255, 255), 0.35)


def clock(cx, cy, r):
    shadow(cx, cy + r + 8, r * 0.9, 10, 0.2)
    circle(cx, cy, r, (70, 96, 120))
    circle(cx, cy, r - 9, CREAM)
    for k in range(12):
        a = k * math.pi / 6
        x1, y1 = cx + (r - 22) * math.sin(a), cy - (r - 22) * math.cos(a)
        x2, y2 = cx + (r - 15) * math.sin(a), cy - (r - 15) * math.cos(a)
        line(x1, y1, x2, y2, 5 if k % 3 == 0 else 3, INK)
    # 3:00 exactly -- hour hand right, minute hand up
    line(cx, cy, cx + r * 0.52, cy, 10, INK)
    line(cx, cy, cx, cy - r * 0.72, 7, INK)
    circle(cx, cy, 8, (200, 70, 60))


def milk_carton(cx, base, w, h):
    shadow(cx, base + 8, w * 0.66, 14)
    # gable top
    poly([(cx - w / 2, base - h * 0.80), (cx, base - h), (cx + w / 2, base - h * 0.80)], (240, 248, 252))
    poly([(cx, base - h), (cx + w / 2, base - h * 0.80), (cx + w * 0.28, base - h * 0.80),
          (cx + w * 0.28, base - h * 0.92)], (205, 226, 238))
    rect(cx - w / 2, base - h * 0.80, cx + w / 2, base, (248, 252, 253))
    rect(cx + w * 0.28, base - h * 0.80, cx + w / 2, base, (214, 232, 242))
    # blue band + label
    rect(cx - w / 2, base - h * 0.62, cx + w / 2, base - h * 0.40, (66, 130, 200))
    s = "MILK"
    text(cx - text_w(s, 5) / 2, base - h * 0.585, s, 5, (255, 255, 255))
    circle(cx, base - h * 0.24, 26, (66, 130, 200), 0.9)
    circle(cx - 8, base - h * 0.24 - 6, 9, (255, 255, 255), 0.85)
    # guard's flashlight beam toward the cake (a torch taped to its side)
    rrect(cx + w / 2 - 6, base - h * 0.52, cx + w / 2 + 34, base - h * 0.52 + 26, 8, (52, 64, 80))
    ellipse(cx + w / 2 + 34, base - h * 0.52 + 13, 8, 13, WARM)


def cake(cx, base, w, h):
    shadow(cx, base + 10, w * 0.62, 16)
    # plate
    ellipse(cx, base, w * 0.62, 26, (226, 238, 244))
    ellipse(cx, base - 4, w * 0.55, 20, (248, 252, 253))
    top = base - h
    # body
    rrect(cx - w / 2, top + 14, cx + w / 2, base - 8, 12, (250, 226, 196))
    rect(cx - w / 2, top + 62, cx + w / 2, top + 76, (214, 92, 110))
    rect(cx - w / 2, top + 108, cx + w / 2, top + 122, (214, 92, 110))
    # frosting top
    ellipse(cx, top + 16, w / 2, 30, (255, 244, 238))
    ellipse(cx, top + 10, w / 2 - 14, 22, (255, 250, 244))
    # THE MISSING SLICE: a wedge cut out of the front, layers exposed,
    # drawn in shadowed sponge so the gap reads at thumbnail size
    apex = (cx + 6, top + 6)
    bl = (cx - w * 0.30, base - 8)
    br = (cx + w * 0.34, base - 8)
    poly([apex, br, bl], (232, 196, 152))
    for yy in (top + 62, top + 108):
        t1 = (yy - apex[1]) / (base - 8 - apex[1])
        lx = apex[0] + (bl[0] - apex[0]) * t1
        rx = apex[0] + (br[0] - apex[0]) * t1
        poly([(lx, yy), (rx, yy), (rx + 4, yy + 14), (lx - 4, yy + 14)], (198, 74, 96))
    line(apex[0], apex[1], bl[0], bl[1], 6, (255, 244, 238))
    line(apex[0], apex[1], br[0], br[1], 6, (255, 244, 238))
    # drips + cherries (fruit, not faces)
    for dx in (-0.44, -0.38, 0.40, 0.46):
        ellipse(cx + dx * w, top + 30, 12, 18, (255, 244, 238))
    for dx, dy in ((-0.38, -8), (-0.22, -16), (0.30, -14), (0.42, -4)):
        circle(cx + dx * w, top + dy, 15, (196, 44, 62))
        circle(cx + dx * w - 5, top + dy - 5, 5, (255, 200, 200), 0.9)
        line(cx + dx * w, top + dy - 14, cx + dx * w + 8, top + dy - 28, 4, (90, 60, 40))


def cheese(cx, base, w, h):
    shadow(cx, base + 6, w * 0.6, 11)
    poly([(cx - w / 2, base), (cx + w / 2, base - h), (cx + w / 2, base)], (250, 196, 64))
    poly([(cx - w / 2, base), (cx + w / 2, base - h), (cx + w / 2 - 26, base - h + 18),
          (cx - w / 2 + 6, base - 16)], (252, 214, 104))
    for dx, dy, r in ((0.28, -0.30, 15), (0.05, -0.16, 11), (0.38, -0.62, 10), (-0.18, -0.08, 8)):
        ellipse(cx + dx * w, base + dy * h, r, r * 0.75, (226, 160, 40))


def egg_carton(cx, base, w):
    shadow(cx, base + 6, w * 0.6, 12)
    rrect(cx - w / 2, base - 52, cx + w / 2, base, 12, (196, 168, 132))
    for i in range(4):
        ex = cx - w / 2 + 34 + i * (w - 68) / 3
        ellipse(ex, base - 58, 27, 34, (252, 246, 232))
        ellipse(ex - 8, base - 72, 9, 13, (255, 255, 255), 0.8)
    rect(cx - w / 2, base - 30, cx + w / 2, base - 22, (170, 142, 106))


def scene():
    background()

    # ---- top shelf: sleepy background groceries ----
    shelf(330)
    jar(238, 330, 104, 150, (196, 60, 54), (238, 246, 240), (206, 84, 66), (196, 60, 54))
    jar(368, 330, 92, 128, (70, 140, 84), (238, 246, 240), (112, 176, 96), (70, 140, 84))
    bottle(486, 330, 84, 190, (206, 62, 52), (250, 220, 90))
    egg_carton(650, 330, 196)
    clock(812, 228, 66)

    # ---- main shelf: the secret meeting ----
    shelf(852)

    # flashlight beam from the milk guard across the meeting to the cake
    poly([(292, 678), (790, 700), (790, 830), (292, 712)], (255, 240, 180), 0.16)

    # tiny round table (a board on a mug) raised in the middle
    shadow(512, 812, 170, 22, 0.3)
    rrect(482, 668, 542, 804, 12, (96, 150, 190))          # mug pedestal
    rect(482, 668, 542, 690, (70, 118, 158))
    ellipse(512, 656, 168, 46, (120, 84, 52))              # table rim
    ellipse(512, 646, 168, 46, (168, 118, 74))             # table top
    ellipse(512, 642, 142, 37, (186, 134, 86))
    # the agenda on the table: the missing slice, on a small plate
    ellipse(512, 638, 92, 25, (240, 248, 250))
    poly([(456, 632), (556, 596), (556, 632)], (250, 226, 196))
    poly([(456, 632), (556, 596), (556, 610), (482, 632)], (255, 244, 238))
    poly([(482, 632), (556, 610), (556, 621), (502, 632)], (214, 92, 110))
    circle(548, 588, 15, (196, 44, 62))
    circle(543, 583, 5, (255, 200, 200), 0.9)
    # a spoon laid beside the plate, ready
    line(590, 652, 648, 632, 9, (196, 210, 220))
    ellipse(656, 630, 17, 11, (214, 228, 236))
    # tiny paper notes around the slice
    for dx, dy, ang in ((-122, -2, -14), (112, 16, 12)):
        poly([(512 + dx - 30, 640 + dy), (512 + dx + 30, 640 + dy + ang // 3),
              (512 + dx + 26, 640 + dy + 24), (512 + dx - 34, 640 + dy + 24 - ang // 3)], CREAM)
        for ln in range(3):
            line(512 + dx - 20, 640 + dy + 7 + ln * 6, 512 + dx + 16, 640 + dy + 7 + ln * 6 + ang // 4,
                 3, (150, 160, 170))

    # the milk carton stands guard at the left, torch on
    milk_carton(192, 852, 138, 318)

    # attendees in FRONT of the table, gathered round it
    # (objects only, lids ajar, bottle-cap stools)
    for sx in (322, 452, 596, 696):
        ellipse(sx, 856, 62, 13, (84, 110, 134))
        ellipse(sx, 850, 62, 13, (110, 142, 168))
    container(322, 848, 156, 128, (66, 130, 200), (206, 232, 244), lid_tilt=16)   # leftovers
    jar(452, 848, 92, 156, (250, 176, 60), (240, 248, 244), (150, 196, 110), (90, 160, 80))
    cheese(596, 848, 138, 98)
    container(696, 848, 118, 98, (214, 92, 110), (248, 226, 232), lid_tilt=-14)
    # steam curls from the open leftovers
    for dx in (-30, 6, 38):
        for s in range(26):
            t = s / 25
            x = 322 + dx + 16 * math.sin(t * 5.2 + dx)
            y = 706 - t * 70
            circle(x, y, 5.5 - t * 2.5, (255, 255, 255), 0.35)

    # the cake on the right, pretending nothing happened
    cake(818, 852, 200, 164)
    # DO NOT EAT note pinned above it
    poly([(726, 472), (902, 458), (908, 596), (732, 610)], (70, 96, 120), 0.35)
    poly([(720, 464), (896, 450), (902, 588), (726, 602)], (255, 252, 238))
    circle(808, 466, 11, (206, 62, 52))
    circle(804, 462, 4, (255, 210, 200))
    s1, s2 = "DO NOT", "EAT"
    text(811 - text_w(s1, 6) / 2, 490, s1, 6, (190, 50, 46))
    text(811 - text_w(s2, 8) / 2, 534, s2, 8, (190, 50, 46))

    # crumb trail: from the cake, past the table, toward the door light
    crumbs = [(716, 866), (676, 884), (628, 872), (586, 892), (540, 880),
              (760, 888), (806, 876), (852, 892), (892, 880), (916, 896)]
    for i, (x, y) in enumerate(crumbs):
        r = 7 - (i % 3)
        circle(x, y, r, (226, 178, 110))
        circle(x - 2, y - 2, r * 0.45, (250, 226, 170))

    # cold mist along the shelf floor
    for i in range(26):
        x = 150 + i * 29 + (i * 37) % 17
        ellipse(x, 838 + (i * 13) % 22, 44, 12, (240, 250, 252), 0.16)

    # vignette
    for i in range(46):
        a = 0.012 * (46 - i) / 46
        rect(i, i, W - 1 - i, i, (4, 8, 20), a * 3)
        rect(i, H - 1 - i, W - 1 - i, H - 1 - i, (4, 8, 20), a * 3)
        rect(i, i, i, H - 1 - i, (4, 8, 20), a * 3)
        rect(W - 1 - i, i, W - 1 - i, H - 1 - i, (4, 8, 20), a * 3)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    assert len(png) <= 1024 * 1024, "PNG exceeds the 1 MiB gate"
    with open(path, "wb") as f:
        f.write(png)


def main():
    # Coordinator revision: the gate caps the artifact at 1024x1024 and
    # 1 MiB, so fail loudly here rather than ship an invalid entry.
    assert W <= 1024 and H <= 1024, "image exceeds the 1024x1024 gate"
    out = os.environ.get("OUTPUT") or (sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png")
    scene()
    write_png(out)


if __name__ == "__main__":
    main()
