#!/usr/bin/env python3
"""Third Shift Again.

A tired orange tabby works the 3 a.m. till at a convenience store,
scanning one last can for a customer who is barely awake himself.
Rendered with a tiny pure-stdlib rasterizer: no image libraries,
just a framebuffer, hand-drawn shapes, and a hand-rolled PNG writer.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024
BUF = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def mix(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


def shade(c, f):
    return tuple(clamp(v * f) for v in c)


def put(x, y, c, a=255):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if a >= 255:
            BUF[i:i + 3] = bytes(c)
        elif a > 0:
            t = a / 255.0
            BUF[i] = clamp(BUF[i] * (1 - t) + c[0] * t)
            BUF[i + 1] = clamp(BUF[i + 1] * (1 - t) + c[1] * t)
            BUF[i + 2] = clamp(BUF[i + 2] * (1 - t) + c[2] * t)


def hspan(y, x0, x1, c, a=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    if a >= 255:
        i = (y * W + x0) * 3
        BUF[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)
    else:
        for x in range(x0, x1 + 1):
            put(x, y, c, a)


def rect(x, y, w, h, c, a=255, c2=None):
    for j in range(int(h)):
        col = mix(c, c2, j / max(1, h - 1)) if c2 else c
        hspan(int(y) + j, x, x + w - 1, col, a)


def rrect(x, y, w, h, r, c, a=255, c2=None):
    for j in range(int(h)):
        yy = int(y) + j
        inset = 0
        if j < r:
            inset = r - math.sqrt(max(0.0, r * r - (r - j) ** 2))
        elif j >= h - r:
            d = j - (h - r - 1)
            inset = r - math.sqrt(max(0.0, r * r - d * d))
        col = mix(c, c2, j / max(1, h - 1)) if c2 else c
        hspan(yy, x + inset, x + w - 1 - inset, col, a)


def ellipse(cx, cy, rx, ry, c, a=255, c2=None):
    for j in range(int(cy - ry), int(cy + ry) + 1):
        t = (j - cy) / ry if ry else 0
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        col = mix(c, c2, (t + 1) / 2) if c2 else c
        hspan(j, cx - dx, cx + dx, col, a)


def ring(cx, cy, rx, ry, thick, c, a=255):
    for j in range(int(cy - ry - thick), int(cy + ry + thick) + 1):
        for i in range(int(cx - rx - thick), int(cx + rx + thick) + 1):
            d = math.sqrt(((i - cx) / rx) ** 2 + ((j - cy) / ry) ** 2)
            if abs(d - 1.0) * min(rx, ry) <= thick / 2:
                put(i, j, c, a)


def poly(points, c, a=255):
    ys = [p[1] for p in points]
    for j in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(points)
        for k in range(n):
            x0, y0 = points[k]
            x1, y1 = points[(k + 1) % n]
            if (y0 <= j < y1) or (y1 <= j < y0):
                nodes.append(x0 + (j - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for k in range(0, len(nodes) - 1, 2):
            hspan(j, nodes[k], nodes[k + 1], c, a)


def line(x0, y0, x1, y1, w, c, a=255):
    dist = max(1.0, math.hypot(x1 - x0, y1 - y0))
    steps = int(dist * 1.6) + 1
    r = w / 2.0
    for s in range(steps + 1):
        t = s / steps
        ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r, c, a)


def arc(cx, cy, rx, ry, a0, a1, w, c, alpha=255):
    steps = 60
    prev = None
    for s in range(steps + 1):
        t = a0 + (a1 - a0) * s / steps
        p = (cx + rx * math.cos(t), cy + ry * math.sin(t))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, c, alpha)
        prev = p


class Rng:
    def __init__(self, seed):
        self.s = seed & 0x7FFFFFFF

    def next(self):
        self.s = (self.s * 1103515245 + 12345) & 0x7FFFFFFF
        return self.s

    def pick(self, seq):
        return seq[self.next() % len(seq)]

    def span(self, lo, hi):
        return lo + self.next() % (hi - lo + 1)


# ---------------------------------------------------------------- palette
WALL_TOP = (18, 52, 64)
WALL_BOT = (28, 84, 84)
TEAL = (20, 120, 122)
TEAL_D = (12, 74, 84)
CREAM = (246, 232, 200)
ORANGE = (238, 138, 52)
ORANGE_D = (196, 96, 34)
ORANGE_L = (252, 190, 110)
PINK = (244, 150, 158)
NAVY = (30, 44, 86)
RED = (214, 48, 56)
CYAN = (120, 224, 238)
WARM = (255, 214, 140)


def glow(cx, cy, rx, ry, c, strength=70):
    for k in range(5, 0, -1):
        ellipse(cx, cy, rx * k / 5, ry * k / 5, c, strength // 5)


def background():
    rect(0, 0, W, 760, WALL_TOP, c2=WALL_BOT)
    # faint wall panels
    for x in range(0, W, 128):
        rect(x, 90, 3, 640, (10, 36, 44), a=90)
    rect(0, 0, W, 92, (10, 30, 42), c2=(16, 44, 56))
    rect(0, 88, W, 6, (8, 24, 34))
    # ceiling light strips
    for cx in (210, 512, 814):
        glow(cx, 120, 210, 110, WARM, 55)
        line(cx, 0, cx, 52, 5, (8, 20, 28))
        poly([(cx - 52, 86), (cx + 52, 86), (cx + 30, 52), (cx - 30, 52)],
             (24, 60, 70))
        ellipse(cx, 88, 50, 12, (255, 236, 180))
        ellipse(cx, 88, 34, 8, (255, 252, 230))


def window():
    rng = Rng(311)
    rrect(36, 128, 268, 318, 14, (10, 26, 58), c2=(22, 52, 96))
    # stars
    for _ in range(90):
        x = rng.span(48, 292)
        y = rng.span(140, 330)
        s = rng.span(1, 3)
        ellipse(x, y, s, s, (220, 235, 255), rng.span(90, 230))
    # moon with a sleepy face of shadow
    glow(238, 196, 70, 70, (200, 220, 255), 60)
    ellipse(238, 196, 34, 34, (246, 240, 210), c2=(222, 214, 176))
    ellipse(226, 188, 7, 7, (214, 206, 170))
    ellipse(250, 208, 5, 5, (214, 206, 170))
    # rooftops
    poly([(36, 446), (36, 392), (96, 392), (96, 366), (150, 366),
          (150, 404), (214, 404), (214, 378), (268, 378), (268, 410),
          (304, 410), (304, 446)], (8, 18, 40))
    for _ in range(26):
        x = rng.span(48, 292)
        y = rng.span(378, 434)
        rect(x, y, 7, 9, (255, 206, 120), a=rng.span(120, 240))
    # neon oval sign, no words needed at 3 a.m.
    glow(128, 252, 92, 58, (255, 110, 180), 70)
    ring(128, 252, 78, 42, 7, (255, 120, 190), 235)
    ring(128, 252, 62, 30, 5, (120, 230, 255), 220)
    ellipse(128, 252, 10, 10, (255, 220, 240))
    # frame + mullions + glass streaks
    ring(170, 287, 134, 159, 3, (0, 0, 0), 0)  # no-op keeps ring warm
    rect(36, 128, 268, 8, TEAL_D)
    rect(36, 438, 268, 8, TEAL_D)
    rect(36, 128, 8, 318, TEAL_D)
    rect(296, 128, 8, 318, TEAL_D)
    rect(166, 128, 6, 318, TEAL_D)
    for k in range(5):
        line(70 + k * 46, 430, 130 + k * 46, 150, 5, (190, 225, 255), 15)


def product(x, y, w, h, c, rng, kind):
    if kind == 0:      # can
        rrect(x, y, w, h, 5, shade(c, 0.82), c2=shade(c, 1.12))
        ellipse(x + w / 2, y + 4, w / 2 - 2, 5, (206, 214, 220))
        rect(x + 3, y + h * 0.34, w - 6, h * 0.3, CREAM, a=235)
        ellipse(x + w / 2, y + h * 0.49, w * 0.22, h * 0.1, c)
        rect(x + 4, y + 8, 4, h - 16, (255, 255, 255), a=70)
    elif kind == 1:    # bottle
        rrect(x + w * 0.18, y + h * 0.22, w * 0.64, h * 0.78, 7,
              shade(c, 0.85), c2=shade(c, 1.15))
        rect(x + w * 0.38, y + 6, w * 0.24, h * 0.2, shade(c, 0.9))
        rect(x + w * 0.34, y, w * 0.32, 9, (240, 240, 240))
        rect(x + w * 0.24, y + h * 0.48, w * 0.52, h * 0.26, CREAM, a=235)
        rect(x + w * 0.28, y + h * 0.3, 4, h * 0.6, (255, 255, 255), a=80)
    else:              # snack box / bag
        rrect(x, y, w, h, 4, shade(c, 0.85), c2=shade(c, 1.14))
        rect(x, y, w, 7, shade(c, 0.62))
        rect(x, y + h - 7, w, 7, shade(c, 0.62))
        ellipse(x + w / 2, y + h * 0.46, w * 0.3, h * 0.2, CREAM, a=240)
        ellipse(x + w / 2, y + h * 0.46, w * 0.17, h * 0.11, shade(c, 1.2))
        rect(x + 4, y + h * 0.74, w - 8, 4, (255, 255, 255), a=150)
        rect(x + 4, y + h * 0.83, w - 14, 4, (255, 255, 255), a=110)


def shelves():
    rng = Rng(97)
    palette = [(214, 64, 64), (240, 160, 48), (64, 170, 110), (64, 120, 220),
               (150, 84, 200), (240, 110, 160), (48, 190, 200), (240, 210, 70),
               (120, 200, 70), (230, 110, 60)]
    rrect(326, 132, 372, 330, 12, (16, 58, 66), c2=(22, 74, 78))
    for row in range(3):
        top = 148 + row * 106
        x = 342
        while x < 668:
            w = rng.span(30, 46)
            h = rng.span(66, 84)
            product(x, top + 86 - h, w, h, rng.pick(palette), rng,
                    rng.span(0, 2))
            x += w + rng.span(4, 9)
        rect(334, top + 86, 356, 10, (240, 226, 196))
        rect(334, top + 94, 356, 5, (150, 128, 92))
        # price tags
        tx = 352
        while tx < 664:
            rrect(tx, top + 97, 26, 12, 3, (252, 250, 240))
            rect(tx + 4, top + 101, 12, 3, (90, 90, 90))
            rect(tx + 4, top + 106, 8, 2, (170, 170, 170))
            tx += rng.span(48, 76)
    # hanging sign board above shelves: simple shapes only
    rrect(408, 104, 208, 34, 10, (250, 244, 224))
    ellipse(448, 121, 13, 13, RED)
    rect(474, 114, 92, 6, TEAL_D)
    rect(474, 125, 64, 5, (150, 160, 160))


def fridge():
    rng = Rng(55)
    glow(858, 300, 180, 240, CYAN, 65)
    rrect(724, 118, 264, 356, 16, (200, 222, 228), c2=(150, 182, 196))
    rrect(738, 134, 112, 300, 10, (170, 226, 238), c2=(110, 190, 216))
    rrect(862, 134, 112, 300, 10, (170, 226, 238), c2=(110, 190, 216))
    drinks = [(230, 70, 70), (250, 170, 60), (90, 210, 120), (80, 150, 240),
              (190, 110, 230), (250, 230, 90), (70, 210, 210), (240, 120, 170)]
    for door_x in (738, 862):
        for row in range(4):
            top = 150 + row * 72
            x = door_x + 10
            while x < door_x + 92:
                w = rng.span(20, 26)
                product(x, top + 56 - rng.span(44, 56), w, 52,
                        rng.pick(drinks), rng, rng.span(0, 1))
                x += w + 5
            rect(door_x + 6, top + 58, 100, 5, (240, 250, 252), a=200)
        # condensation + glass streak
        for _ in range(46):
            ellipse(rng.span(door_x + 8, door_x + 104),
                    rng.span(142, 426), 2, 3, (255, 255, 255),
                    rng.span(50, 130))
        line(door_x + 18, 424, door_x + 66, 146, 7, (255, 255, 255), 20)
    rect(852, 134, 8, 300, (120, 150, 164))
    rrect(838, 252, 7, 74, 3, (90, 116, 130))
    rrect(868, 252, 7, 74, 3, (90, 116, 130))
    rrect(724, 440, 264, 34, 8, (90, 120, 134))
    for k in range(9):
        rect(740 + k * 27, 448, 16, 18, (60, 86, 100))


def clock():
    cx, cy = 640, 66
    glow(cx, cy, 66, 66, WARM, 45)
    ellipse(cx, cy, 46, 46, (30, 40, 52))
    ellipse(cx, cy, 40, 40, (250, 247, 236), c2=(232, 226, 206))
    for k in range(12):
        a = k * math.pi / 6
        r0 = 30 if k % 3 else 27
        line(cx + r0 * math.cos(a), cy + r0 * math.sin(a),
             cx + 36 * math.cos(a), cy + 36 * math.sin(a),
             4 if k % 3 == 0 else 2, (50, 56, 66))
    line(cx, cy, cx, cy - 30, 6, (36, 42, 54))          # minute: twelve
    line(cx, cy, cx + 24, cy, 8, (36, 42, 54))          # hour: three
    line(cx, cy, cx - 18, cy + 24, 3, RED)
    ellipse(cx, cy, 6, 6, RED)


def floor():
    rect(0, 742, W, H - 742, (26, 58, 66), c2=(12, 30, 40))
    # perspective tile seams
    for k in range(-6, 13):
        line(512 + k * 46, 742, 512 + k * 128, H, 3, (8, 22, 30), 170)
    for j, y in enumerate((782, 830, 890, 962)):
        line(0, y, W, y, 3, (8, 22, 30), 170)
    # light reflections: short horizontal shimmers on the tiles
    rng = Rng(23)
    for cx, c in ((210, WARM), (512, WARM), (814, WARM), (858, CYAN),
                  (128, (255, 130, 195))):
        for _ in range(30):
            x = cx + rng.span(-84, 84)
            y = rng.span(940, 1012)
            ln = rng.span(16, 58)
            line(x, y, x + ln, y, rng.span(3, 5), c, rng.span(18, 48))


def counter():
    ellipse(512, 940, 470, 30, (4, 14, 20), a=130)    # grounded shadow
    # front panel
    rrect(84, 692, 856, 238, 18, TEAL, c2=TEAL_D)
    rect(100, 908, 824, 14, (8, 44, 54), a=200)       # kick plate
    rect(84, 692, 856, 16, (250, 244, 224))
    rect(84, 800, 856, 10, (250, 244, 224), a=190)
    for x in range(120, 920, 64):
        rect(x, 724, 3, 190, (8, 52, 62), a=110)
    # paw-print logo on the front
    ellipse(300, 812, 44, 34, (250, 244, 224), a=225)
    for dx, dy in ((-52, -34), (-18, -48), (18, -48), (52, -34)):
        ellipse(300 + dx, 812 + dy, 15, 20, (250, 244, 224), a=225)
    # menu strips
    for k in range(3):
        rrect(520, 742 + k * 44, 210, 30, 8, (16, 66, 76), a=200)
        ellipse(544, 757 + k * 44, 10, 10,
                [(240, 170, 60), (120, 220, 160), (240, 130, 170)][k])
        rect(566, 750 + k * 44, 118, 6, (230, 240, 238), a=210)
        rect(566, 761 + k * 44, 82, 5, (170, 200, 200), a=180)
    # counter top with warm sheen
    poly([(64, 692), (960, 692), (922, 640), (102, 640)], (246, 226, 188))
    poly([(64, 692), (960, 692), (946, 672), (78, 672)], (226, 198, 152))
    for k in range(7):
        line(150 + k * 118, 688, 190 + k * 118, 646, 8, (255, 250, 232), 60)
    ellipse(430, 676, 210, 20, (120, 84, 50), a=70)   # cat shadow pool
    ellipse(800, 676, 130, 16, (120, 84, 50), a=60)


def till_and_scanner():
    # register body + glowing screen
    rrect(586, 566, 150, 92, 12, (44, 56, 72), c2=(28, 38, 52))
    poly([(600, 570), (716, 570), (700, 492), (616, 492)], (36, 48, 64))
    poly([(612, 560), (704, 560), (692, 502), (624, 502)], (150, 236, 220))
    glow(658, 530, 90, 60, (140, 240, 220), 55)
    rect(632, 514, 46, 9, (20, 90, 84))
    rect(632, 530, 30, 7, (20, 90, 84), a=200)
    ellipse(688, 540, 9, 9, RED)
    # keypad
    for r in range(3):
        for cix in range(5):
            rrect(600 + cix * 26, 584 + r * 22, 20, 16, 4,
                  (226, 232, 236) if (r + cix) % 4 else (250, 190, 90))
    # receipt curling out, absurdly long
    pts = [(724, 520), (756, 540), (742, 584), (766, 624), (748, 668),
           (772, 700)]
    for k in range(len(pts) - 1):
        line(pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1], 30,
             (252, 250, 242))
    for k in range(len(pts) - 1):
        line(pts[k][0] - 7, pts[k][1] + 4, pts[k + 1][0] - 7,
             pts[k + 1][1] + 4, 3, (170, 176, 182))
        line(pts[k][0] + 4, pts[k][1] + 10, pts[k + 1][0] + 4,
             pts[k + 1][1] + 10, 3, (196, 200, 206))
    # scanner bed with red glass
    rrect(238, 622, 196, 52, 14, (40, 50, 66), c2=(26, 34, 48))
    rrect(258, 630, 156, 30, 10, (120, 18, 28), c2=(196, 36, 48))
    glow(336, 644, 120, 42, (255, 70, 80), 80)
    for k in range(5):
        line(272 + k * 32, 656, 292 + k * 32, 634, 4, (255, 150, 150), 160)
    # the can being scanned, barcode facing the beam
    product(452, 576, 54, 84, (64, 150, 230), Rng(4), 0)
    rrect(486, 606, 20, 34, 3, (252, 252, 252))
    for k in range(6):
        rect(489 + k * 3, 610, 1 + (k % 2), 26, (20, 20, 20))
    poly([(414, 640), (486, 612), (486, 640)], (255, 60, 70), a=70)
    line(414, 640, 490, 624, 4, (255, 90, 100), 200)
    # snack + noodle cup waiting their turn
    product(150, 588, 58, 76, (240, 150, 50), Rng(8), 2)
    poly([(512, 660), (568, 660), (560, 606), (520, 606)], (250, 246, 236))
    rect(518, 618, 44, 12, RED)
    ellipse(540, 606, 22, 7, (252, 250, 244))
    arc(540, 584, 12, 20, math.pi * 0.1, math.pi * 1.5, 4,
        (255, 255, 255), 120)
    # coins
    for x, y in ((516, 672), (540, 680), (500, 684)):
        ellipse(x, y, 13, 6, (240, 200, 90))
        ellipse(x, y - 2, 13, 6, (252, 224, 130))


def cat():
    cx = 428
    # tail curling up beside the till, striped
    arc(560, 600, 74, 96, math.pi * 0.95, math.pi * 1.95, 34, ORANGE)
    arc(560, 600, 74, 96, math.pi * 1.15, math.pi * 1.3, 36, ORANGE_D)
    arc(560, 600, 74, 96, math.pi * 1.5, math.pi * 1.64, 36, ORANGE_D)
    ellipse(492, 512, 22, 22, ORANGE_L)
    # stool seat peeking out at both sides
    ellipse(cx - 128, 628, 52, 18, RED)
    ellipse(cx + 128, 628, 52, 18, RED)
    # body: shirt, then the little uniform vest
    ellipse(cx, 566, 138, 122, (246, 240, 228), c2=(220, 210, 192))
    poly([(cx - 132, 500), (cx - 34, 452), (cx - 16, 676), (cx - 128, 676)],
         NAVY)
    poly([(cx + 132, 500), (cx + 34, 452), (cx + 16, 676), (cx + 128, 676)],
         NAVY)
    poly([(cx - 34, 452), (cx + 34, 452), (cx + 16, 676), (cx - 16, 676)],
         (250, 246, 236))
    for k in range(3):
        ellipse(cx, 498 + k * 30, 7, 7, (70, 80, 96))
    # vest shading + pocket + name tag
    line(cx - 118, 520, cx - 104, 664, 16, shade(NAVY, 0.7), 160)
    line(cx + 118, 520, cx + 104, 664, 16, shade(NAVY, 1.35), 120)
    rrect(cx - 112, 596, 52, 40, 6, shade(NAVY, 1.25))
    rect(cx - 112, 596, 52, 10, shade(NAVY, 0.75))
    # staff ID badge on a lanyard, hanging over the shirt
    line(cx - 26, 470, cx - 8, 562, 6, RED)
    line(cx + 26, 470, cx + 8, 562, 6, RED)
    rrect(cx - 36, 560, 72, 46, 7, (252, 250, 242))
    ellipse(cx - 16, 578, 11, 11, ORANGE)
    rect(cx + 2, 569, 26, 6, (60, 66, 78))
    rect(cx + 2, 580, 18, 5, (150, 156, 166))
    rect(cx - 28, 594, 56, 5, RED)
    # arms: one paw flat on the scanner, one hovering over the till keys
    line(cx - 104, 540, 356, 622, 52, ORANGE)
    line(cx - 104, 540, 356, 622, 52, ORANGE_D, 60)
    line(cx + 104, 536, 618, 600, 52, ORANGE)
    for t in (0.35, 0.6, 0.82):
        x = cx - 104 + (356 - (cx - 104)) * t
        y = 540 + (622 - 540) * t
        line(x - 12, y - 18, x + 10, y + 16, 9, ORANGE_D, 200)
        x2 = cx + 104 + (618 - (cx + 104)) * t
        y2 = 536 + (600 - 536) * t
        line(x2 - 10, y2 - 18, x2 + 12, y2 + 16, 9, ORANGE_D, 200)
    # short vest sleeves where the arms leave the body
    ellipse(cx - 104, 540, 34, 30, NAVY)
    ellipse(cx - 100, 544, 26, 23, ORANGE)
    ellipse(cx + 104, 536, 34, 30, NAVY)
    ellipse(cx + 100, 540, 26, 23, ORANGE)
    ellipse(348, 632, 40, 24, ORANGE_L, c2=ORANGE)     # scanner paw
    for dx in (-22, 0, 22):
        line(348 + dx, 618, 348 + dx, 640, 4, ORANGE_D, 200)
    ellipse(626, 606, 38, 24, ORANGE_L, c2=ORANGE)     # till paw
    for dx in (-20, 0, 20):
        line(626 + dx, 592, 626 + dx, 614, 4, ORANGE_D, 200)
    # ears first so the cap can sit between them
    poly([(cx - 138, 330), (cx - 168, 196), (cx - 58, 262)], ORANGE)
    poly([(cx + 138, 330), (cx + 168, 196), (cx + 58, 262)], ORANGE)
    poly([(cx - 128, 306), (cx - 146, 228), (cx - 82, 268)], PINK)
    poly([(cx + 128, 306), (cx + 146, 228), (cx + 82, 268)], PINK)
    # head with warm gradient
    ellipse(cx, 368, 156, 132, ORANGE_L, c2=ORANGE)
    ellipse(cx - 58, 316, 86, 58, (255, 214, 150), a=120)
    # tabby stripes
    for dx, ln in ((-64, 44), (-22, 56), (22, 56), (64, 44)):
        line(cx + dx, 252, cx + dx * 0.8, 252 + ln, 13, ORANGE_D, 215)
    for side in (-1, 1):
        for k in range(3):
            line(cx + side * 146, 356 + k * 30, cx + side * 104,
                 366 + k * 30, 11, ORANGE_D, 190)
    # fur strokes around the cheeks
    rng = Rng(71)
    for _ in range(130):
        a = rng.span(0, 628) / 100.0
        x = cx + 148 * math.cos(a)
        y = 368 + 124 * math.sin(a)
        line(x, y, x + 12 * math.cos(a), y + 12 * math.sin(a), 4,
             ORANGE_D if rng.span(0, 1) else ORANGE_L, 120)
    # muzzle
    ellipse(cx, 438, 74, 48, (255, 240, 218), c2=(248, 222, 190))
    poly([(cx - 16, 414), (cx + 16, 414), (cx, 434)], (232, 110, 130))
    arc(cx - 22, 436, 22, 16, math.pi * 0.15, math.pi * 0.95, 6,
        (120, 62, 44))
    arc(cx + 22, 436, 22, 16, math.pi * 0.05, math.pi * 0.85, 6,
        (120, 62, 44))
    # whiskers
    for side in (-1, 1):
        for k, dy in enumerate((-14, 2, 18)):
            line(cx + side * 52, 430 + dy, cx + side * 168,
                 418 + dy * 2, 4, (255, 252, 246), 190)
    # half-asleep professional eyes
    for side in (-1, 1):
        ex = cx + side * 62
        ellipse(ex, 366, 34, 30, (255, 252, 244))
        ellipse(ex, 372, 17, 20, (196, 124, 36))
        ellipse(ex, 372, 6, 16, (26, 20, 16))
        ellipse(ex - 6, 362, 5, 5, (255, 255, 255))
        # heavy eyelid, three-quarters shut
        poly([(ex - 36, 366), (ex + 36, 366), (ex + 30, 330),
              (ex - 30, 330)], ORANGE)
        arc(ex, 362, 36, 30, math.pi * 1.05, math.pi * 1.95, 7, ORANGE_D)
        line(ex - 30, 352, ex + 30, 356, 6, (140, 76, 36))   # lid crease
        # eye bags of a true night-shift veteran
        arc(ex, 392, 26, 14, math.pi * 0.15, math.pi * 0.85, 5,
            ORANGE_D, 150)
        # raised, unimpressed brow
        line(ex - 34, 318 + (6 if side < 0 else 0), ex + 30, 310, 9,
             ORANGE_D)
    # blush of exhaustion
    ellipse(cx - 104, 424, 26, 14, (244, 150, 130), a=110)
    ellipse(cx + 104, 424, 26, 14, (244, 150, 130), a=110)
    # little staff cap, ears poking past it
    ellipse(cx, 262, 96, 52, TEAL, c2=TEAL_D)
    ellipse(cx, 292, 118, 22, TEAL_D)
    ellipse(cx, 288, 118, 18, TEAL)
    ellipse(cx, 252, 16, 16, (250, 244, 224))
    ellipse(cx, 252, 9, 9, RED)


def customer():
    cx = 838
    # hoodie body in front of the counter's right end
    ellipse(cx, 716, 128, 210, (96, 74, 140), c2=(70, 54, 108))
    poly([(cx - 118, 640), (cx + 118, 640), (cx + 128, 930),
          (cx - 128, 930)], (88, 68, 130))
    line(cx - 60, 700, cx - 52, 920, 14, (64, 48, 100), 170)
    line(cx + 66, 700, cx + 58, 920, 14, (122, 98, 168), 140)
    rrect(cx - 58, 826, 116, 66, 14, (76, 58, 116))
    line(cx - 58, 826, cx - 20, 860, 8, (56, 42, 88))
    line(cx + 58, 826, cx + 20, 860, 8, (56, 42, 88))
    # arm reaching for the counter, coffee in hand; the sleeve is a
    # shade lighter than the hoodie so the reach reads at a glance
    line(cx - 96, 692, 660, 664, 58, (56, 42, 88))
    line(cx - 96, 686, 660, 658, 50, (128, 104, 172))
    poly([(576, 708), (632, 708), (622, 634), (586, 634)], (252, 248, 238))
    rect(581, 660, 46, 28, (196, 140, 92))
    ellipse(604, 634, 24, 9, (232, 226, 216))
    ellipse(660, 666, 32, 25, (238, 190, 152))
    for dx in (-16, 0, 16):
        line(660 + dx, 650, 660 + dx, 678, 4, (200, 150, 116))
    arc(596, 608, 11, 18, math.pi * 0.1, math.pi * 1.5, 4,
        (255, 255, 255), 130)
    arc(616, 600, 9, 15, math.pi * 0.1, math.pi * 1.5, 4,
        (255, 255, 255), 100)
    # nodding head
    ellipse(cx - 6, 520, 88, 96, (242, 198, 160), c2=(226, 176, 138))
    ellipse(cx - 92, 528, 16, 24, (232, 182, 144))     # ear
    # messy hair, slept-in
    ellipse(cx - 4, 448, 92, 52, (52, 40, 34), c2=(38, 30, 26))
    rng = Rng(19)
    for _ in range(46):
        x = cx + rng.span(-84, 84)
        y = 452 + rng.span(-26, 22)
        line(x, y, x + rng.span(-16, 16), y - rng.span(8, 30), 7,
             (52, 40, 34), 220)
    ellipse(cx - 88, 492, 20, 44, (52, 40, 34))
    for dx in (-64, -32, 0, 32, 64):   # uneven fringe, slept-in
        ellipse(cx + dx, 486 + (10 if dx % 64 == 0 else 0), 22, 18,
                (52, 40, 34))
    # closed eyes, open yawn
    arc(cx - 44, 524, 20, 12, math.pi * 0.1, math.pi * 0.9, 6, (70, 48, 38))
    arc(cx + 36, 524, 20, 12, math.pi * 0.1, math.pi * 0.9, 6, (70, 48, 38))
    line(cx - 62, 500, cx - 26, 496, 7, (70, 48, 38))
    line(cx + 20, 496, cx + 54, 500, 7, (70, 48, 38))
    ellipse(cx - 4, 578, 24, 30, (120, 52, 58))
    ellipse(cx - 4, 592, 16, 14, (196, 110, 118))
    ellipse(cx - 4, 552, 10, 14, (232, 182, 144))      # nose
    ellipse(cx - 62, 560, 20, 12, (240, 160, 140), a=110)
    ellipse(cx + 56, 560, 20, 12, (240, 160, 140), a=110)
    # hand politely covering half the yawn
    ellipse(cx + 40, 596, 34, 26, (238, 190, 152))
    for dx in (-18, -2, 14):
        line(cx + 40 + dx, 578, cx + 40 + dx, 606, 4, (200, 150, 116))


def sleep_bubbles():
    for x, y, r in ((742, 442, 13), (716, 408, 19), (682, 364, 27)):
        ring(x, y, r, r, 5, (200, 230, 255), 190)
        ellipse(x - r * 0.35, y - r * 0.35, r * 0.22, r * 0.22,
                (255, 255, 255), 170)


def finish():
    # warm pool of light over the till, cool edges
    glow(470, 470, 430, 360, WARM, 34)
    # vignette
    for j in range(H):
        for i in range(0, W, 2):
            dx = (i - 512) / 640.0
            dy = (j - 512) / 640.0
            d = dx * dx + dy * dy
            if d > 0.72:
                a = min(120, int((d - 0.72) * 190))
                put(i, j, (4, 10, 18), a)
                put(i + 1, j, (4, 10, 18), a)
    # fine deterministic grain so flat areas still feel printed;
    # 2x2 blocks keep the PNG comfortably under the size cap
    for j in range(0, H, 2):
        for i in range(0, W, 2):
            n = ((i * 73856093) ^ (j * 19349663) ^ ((i + j) * 83492791)) % 7
            d = n - 3
            for jj in (j, j + 1):
                k = (jj * W + i) * 3
                for _ in range(2):
                    BUF[k] = clamp(BUF[k] + d)
                    BUF[k + 1] = clamp(BUF[k + 1] + d)
                    BUF[k + 2] = clamp(BUF[k + 2] + d)
                    k += 3


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for j in range(H):
        row = BUF[j * stride:(j + 1) * stride]
        raw.append(1)  # Sub filter: gradients compress far better
        raw.extend(row[:3])
        raw.extend((row[k] - row[k - 3]) & 0xFF for k in range(3, stride))

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


def main():
    background()
    window()
    shelves()
    fridge()
    clock()
    floor()
    cat()                    # behind the counter, paws reaching over it
    counter()
    till_and_scanner()
    # redraw the paws on top of the counter edge they rest on
    ellipse(348, 632, 40, 24, ORANGE_L, c2=ORANGE)
    for dx in (-22, 0, 22):
        line(348 + dx, 618, 348 + dx, 640, 4, ORANGE_D, 200)
    ellipse(626, 606, 38, 24, ORANGE_L, c2=ORANGE)
    for dx in (-20, 0, 20):
        line(626 + dx, 592, 626 + dx, 614, 4, ORANGE_D, 200)
    customer()
    sleep_bubbles()          # the customer's eyelids are winning
    finish()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
