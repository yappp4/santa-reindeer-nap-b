# SPDX-License-Identifier: MIT
"""Wordless picture: Santa's reindeer fast asleep on Christmas Eve.

Pure-stdlib rasterizer (no PIL in the grader): shapes are drawn with
signed-distance coverage into an RGB buffer, then encoded as PNG with
zlib + struct.  One 1024x1024 image, no letters anywhere in it.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
img = bytearray(W * H * 3)

# palette -----------------------------------------------------------------
INK = (43, 29, 58)          # deep plum outline
SKY_TOP = (16, 24, 64)
SKY_LOW = (58, 62, 122)
MOON = (250, 240, 205)
SNOW = (238, 244, 255)
SNOW_SHADE = (196, 214, 242)
PINE = (24, 74, 66)
PINE_DARK = (16, 54, 52)
BROWN = (166, 106, 62)      # reindeer coat
BROWN_DARK = (128, 76, 44)
CREAM = (246, 226, 190)
MUZZLE = (232, 190, 148)
ANTLER = (214, 178, 128)
RED = (205, 44, 52)
RED_DARK = (156, 30, 42)
GOLD = (248, 196, 76)
GOLD_DARK = (214, 150, 44)
GREEN = (44, 140, 92)
TEAL = (36, 150, 160)
ORANGE = (245, 130, 44)
SKIN = (250, 205, 168)
WHITE = (255, 252, 246)


def blend(x, y, col, a):
    if a <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if a > 1.0:
        a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    img[i] = int(img[i] * ia + col[0] * a)
    img[i + 1] = int(img[i + 1] * ia + col[1] * a)
    img[i + 2] = int(img[i + 2] * ia + col[2] * a)


def cover(d):
    """Coverage from signed distance (negative = inside), ~1.6px AA."""
    c = 0.5 - d / 1.6
    return 0.0 if c < 0.0 else (1.0 if c > 1.0 else c)


def ellipse(cx, cy, rx, ry, col, alpha=1.0, ang=0.0):
    ca, sa = math.cos(ang), math.sin(ang)
    ext = math.hypot(rx, ry) + 3
    x0, x1 = max(0, int(cx - ext)), min(W - 1, int(cx + ext))
    y0, y1 = max(0, int(cy - ext)), min(H - 1, int(cy + ext))
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            d = (math.hypot(u, v) - 1.0) * min(rx, ry)
            a = cover(d) * alpha
            if a > 0.003:
                blend(x, y, col, a)


def ellipse_outline(cx, cy, rx, ry, width, col, alpha=1.0, ang=0.0):
    ca, sa = math.cos(ang), math.sin(ang)
    ext = math.hypot(rx, ry) + width + 3
    x0, x1 = max(0, int(cx - ext)), min(W - 1, int(cx + ext))
    y0, y1 = max(0, int(cy - ext)), min(H - 1, int(cy + ext))
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            d = abs(math.hypot(u, v) - 1.0) * min(rx, ry) - width / 2.0
            a = cover(d) * alpha
            if a > 0.003:
                blend(x, y, col, a)


def capsule(x1, y1, x2, y2, r, col, alpha=1.0):
    x0 = max(0, int(min(x1, x2) - r - 3)); x1b = min(W - 1, int(max(x1, x2) + r + 3))
    y0 = max(0, int(min(y1, y2) - r - 3)); y1b = min(H - 1, int(max(y1, y2) + r + 3))
    vx, vy = x2 - x1, y2 - y1
    vv = vx * vx + vy * vy or 1.0
    for y in range(y0, y1b + 1):
        for x in range(x0, x1b + 1):
            t = ((x - x1) * vx + (y - y1) * vy) / vv
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            d = math.hypot(x - (x1 + t * vx), y - (y1 + t * vy)) - r
            a = cover(d) * alpha
            if a > 0.003:
                blend(x, y, col, a)


def polyline(pts, r, col, alpha=1.0):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        capsule(x1, y1, x2, y2, r, col, alpha)


def curve(p0, p1, p2, r, col, alpha=1.0, steps=26):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        s = 1.0 - t
        pts.append((s * s * p0[0] + 2 * s * t * p1[0] + t * t * p2[0],
                    s * s * p0[1] + 2 * s * t * p1[1] + t * t * p2[1]))
    polyline(pts, r, col, alpha)


def polygon(pts, col, alpha=1.0):
    ys = [p[1] for p in pts]
    y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
    n = len(pts)
    for y in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                nodes.append(x1 + (y - yy1) / (yy2 - yy1) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            xa, xb = int(nodes[i]), int(nodes[i + 1])
            for x in range(max(0, xa), min(W - 1, xb) + 1):
                blend(x, y, col, alpha)


def rrect(cx, cy, w, h, r, col, alpha=1.0, ang=0.0):
    ca, sa = math.cos(ang), math.sin(ang)
    ext = math.hypot(w, h) / 2 + 3
    x0, x1 = max(0, int(cx - ext)), min(W - 1, int(cx + ext))
    y0, y1 = max(0, int(cy - ext)), min(H - 1, int(cy + ext))
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = abs(dx * ca + dy * sa) - (w / 2 - r)
            v = abs(-dx * sa + dy * ca) - (h / 2 - r)
            d = math.hypot(max(u, 0.0), max(v, 0.0)) + min(max(u, v), 0.0) - r
            a = cover(d) * alpha
            if a > 0.003:
                blend(x, y, col, a)


def outlined_ellipse(cx, cy, rx, ry, col, ang=0.0, ow=5.0):
    ellipse(cx, cy, rx + ow, ry + ow, INK, ang=ang)
    ellipse(cx, cy, rx, ry, col, ang=ang)


def bell(cx, cy, r=13):
    ellipse(cx, cy, r + 3, r + 3, INK)
    ellipse(cx, cy, r, r, GOLD)
    ellipse(cx - r * 0.35, cy - r * 0.35, r * 0.32, r * 0.32, (255, 236, 170))
    capsule(cx - r * 0.55, cy + r * 0.45, cx + r * 0.55, cy + r * 0.45, 2.2, GOLD_DARK)
    ellipse(cx, cy + r * 0.62, 3.2, 3.2, INK)


def gift(cx, cy, w, h, col, ribbon, ang=0.0):
    rrect(cx, cy, w + 9, h + 9, 8, INK, ang=ang)
    rrect(cx, cy, w, h, 7, col, ang=ang)
    ca, sa = math.cos(ang), math.sin(ang)
    # ribbon cross, drawn in the box's own frame
    for (u1, v1, u2, v2) in ((0, -h / 2, 0, h / 2), (-w / 2, 0, w / 2, 0)):
        capsule(cx + u1 * ca - v1 * sa, cy + u1 * sa + v1 * ca,
                cx + u2 * ca - v2 * sa, cy + u2 * sa + v2 * ca, 6, ribbon)
    ellipse(cx - 13, cy - h / 2 - 6, 15, 9, ribbon, ang=ang - 0.5)
    ellipse(cx + 13, cy - h / 2 - 6, 15, 9, ribbon, ang=ang + 0.5)


def pine(cx, base, hgt, col):
    w = hgt * 0.34
    for i, f in enumerate((1.0, 0.74, 0.48)):
        top = base - hgt * (0.34 + 0.33 * i)
        polygon([(cx - w * f, base - hgt * 0.30 * i),
                 (cx + w * f, base - hgt * 0.30 * i),
                 (cx, top)], col)
    rrect(cx, base + 8, 16, 26, 4, (92, 58, 40))


# scene -------------------------------------------------------------------
def sky():
    for y in range(H):
        t = y / H
        col = tuple(int(SKY_TOP[i] + (SKY_LOW[i] - SKY_TOP[i]) * min(1.0, t * 1.35))
                    for i in range(3))
        row = bytes(col) * W
        img[y * W * 3:(y + 1) * W * 3] = row
    rng = random.Random(20261220)
    for _ in range(170):
        x, y = rng.uniform(0, W), rng.uniform(0, 640)
        r = rng.uniform(1.2, 3.4)
        ellipse(x, y, r, r, WHITE, alpha=rng.uniform(0.35, 0.95))
    for (x, y) in ((150, 110), (420, 70), (610, 180), (90, 300), (520, 300)):
        capsule(x - 13, y, x + 13, y, 2.0, WHITE, alpha=0.8)
        capsule(x, y - 13, x, y + 13, 2.0, WHITE, alpha=0.8)
    # moon, top right, with a sleepy face of craters (no letters, just dots)
    for i in range(12):
        ellipse(862, 148, 158 - i * 6, 158 - i * 6, (255, 244, 200), alpha=0.028)
    outlined_ellipse(862, 148, 72, 72, MOON, ow=4)
    for (x, y, r) in ((838, 122, 13), (890, 168, 17), (852, 186, 10), (896, 112, 9)):
        ellipse(x, y, r, r, (232, 216, 172))
    curve((826, 150), (842, 162), (860, 150), 3.4, (196, 172, 128))  # closed eye
    curve((876, 150), (892, 162), (908, 150), 3.4, (196, 172, 128))


def ground():
    pine(58, 700, 300, PINE_DARK)
    pine(140, 712, 215, PINE)
    pine(972, 706, 290, PINE_DARK)
    pine(905, 716, 200, PINE)
    pine(660, 700, 150, PINE_DARK)
    # baubles + star on the left pine: it is Christmas Eve, after all
    for (x, y, c) in ((58, 452, GOLD), (38, 540, RED), (82, 556, TEAL),
                      (52, 622, GOLD), (92, 648, RED), (24, 648, (150, 84, 190))):
        ellipse(x, y, 10, 10, c)
        ellipse(x - 3, y - 3, 3.5, 3.5, WHITE)
    capsule(58, 382, 58, 418, 5, GOLD)
    capsule(40, 400, 76, 400, 5, GOLD)
    ellipse(512, 1085, 790, 400, SNOW_SHADE)
    ellipse(500, 1062, 770, 388, SNOW)
    ellipse(250, 880, 300, 60, (255, 255, 255), alpha=0.55)
    ellipse(800, 930, 260, 55, SNOW_SHADE, alpha=0.5)


def sleigh():
    # shadow, runners first
    ellipse(845, 690, 185, 30, (150, 172, 220), alpha=0.55)
    curve((668, 668), (830, 700), (985, 652), 7, GOLD_DARK)
    curve((985, 652), (1010, 618), (982, 600), 7, GOLD_DARK)   # curled front
    capsule(720, 640, 712, 678, 6, GOLD_DARK)
    capsule(920, 632, 928, 672, 6, GOLD_DARK)
    # sack of gifts piled high
    outlined_ellipse(880, 470, 105, 92, GREEN, ang=0.15)
    ellipse(845, 430, 60, 48, (58, 160, 106), ang=0.2)
    gift(800, 448, 92, 76, TEAL, GOLD, ang=-0.14)
    gift(918, 412, 84, 70, (150, 84, 190), GOLD, ang=0.16)
    gift(862, 372, 74, 60, RED, CREAM, ang=-0.06)
    # body: deep red tub with gold trim
    polygon([(688, 540), (985, 512), (958, 622), (716, 648)], INK)
    polygon([(696, 546), (976, 519), (950, 614), (722, 640)], RED)
    curve((696, 548), (835, 574), (976, 521), 8, GOLD)
    curve((724, 628), (838, 650), (946, 606), 5, RED_DARK)
    # string of coloured bulbs along the trim
    for i, c in enumerate((GOLD, TEAL, (150, 84, 190), GOLD, TEAL, (255, 120, 140))):
        t = i / 5.0
        bx = 742 + 196 * t
        by = 566 + 26 * math.sin(t * math.pi) - 34 * t
        ellipse(bx, by, 15, 15, c, alpha=0.25)
        ellipse(bx, by, 8, 8, c)
        ellipse(bx - 2.5, by - 2.5, 2.8, 2.8, WHITE)
    ellipse(835, 582, 26, 26, GOLD)
    ellipse(835, 582, 15, 15, RED_DARK)
    # lantern hanging off the curled runner, warm glow while it waits
    for r, a in ((86, 0.08), (64, 0.12), (46, 0.16)):
        ellipse(958, 566, r, r, (255, 196, 90), alpha=a)
    capsule(978, 606, 960, 540, 4, INK)
    rrect(958, 566, 40, 52, 9, INK)
    rrect(958, 566, 31, 43, 7, (255, 214, 110))
    ellipse(958, 566, 9, 13, (255, 246, 200))


def santa():
    x = 752
    ellipse(x + 6, 838, 92, 20, (150, 172, 220), alpha=0.55)
    # legs: one planted, one tapping mid-air with motion arcs
    capsule(x - 26, 726, x - 34, 806, 25, RED_DARK)
    capsule(x + 34, 726, x + 66, 782, 25, RED_DARK)
    rrect(x - 40, 820, 62, 30, 12, INK)                    # planted boot
    rrect(x + 82, 788, 62, 30, 12, INK, ang=-0.35)         # tapping boot
    for r in (34, 52):
        pts = [(x + 96 + r * math.cos(a), 800 + r * 0.62 * math.sin(a))
               for a in (0.5, 0.9, 1.3, 1.7)]
        polyline(pts, 4.5, (120, 140, 200), alpha=0.85)
    # round body, belt, trim
    outlined_ellipse(x, 656, 82, 96, RED)
    capsule(x, 578, x, 742, 13, WHITE)
    rrect(x, 700, 148, 34, 8, INK)
    rrect(x, 700, 44, 30, 5, GOLD)
    rrect(x, 700, 26, 17, 4, INK)
    # arm on hip (impatient), other arm holding a pocket watch out
    capsule(x + 66, 612, x + 116, 668, 23, RED)
    capsule(x + 116, 668, x + 74, 700, 21, RED)
    ellipse(x + 72, 702, 19, 19, SKIN)
    capsule(x - 66, 614, x - 126, 648, 23, RED)
    ellipse(x - 132, 652, 19, 19, SKIN)
    curve((x - 132, 660), (x - 140, 692), (x - 128, 716), 3.5, GOLD_DARK)
    ellipse(x - 126, 738, 30, 30, INK)
    ellipse(x - 126, 738, 25, 25, GOLD)
    ellipse(x - 126, 738, 19, 19, WHITE)
    capsule(x - 126, 738, x - 126, 724, 3.4, INK)
    capsule(x - 126, 738, x - 114, 744, 3.4, INK)
    # head, beard, hat, unimpressed face
    outlined_ellipse(x, 512, 56, 54, SKIN)
    ellipse(x - 8, 566, 62, 58, WHITE)                     # beard mass
    ellipse(x + 30, 548, 44, 50, WHITE)
    ellipse(x - 42, 540, 36, 44, WHITE)
    ellipse(x, 528, 30, 24, SKIN)                          # face window
    ellipse(x - 26, 536, 13, 9, (244, 150, 140), alpha=0.8)
    ellipse(x + 26, 536, 13, 9, (244, 150, 140), alpha=0.8)
    ellipse(x, 540, 11, 9, (238, 150, 130))                # nose
    capsule(x - 30, 506, x - 8, 514, 5, WHITE)             # stern brows
    capsule(x + 30, 506, x + 8, 514, 5, WHITE)
    ellipse(x - 17, 522, 5.5, 7, INK)
    ellipse(x + 17, 522, 5.5, 7, INK)
    curve((x - 14, 562), (x, 554), (x + 14, 562), 4, (150, 90, 80))  # flat mouth
    polygon([(x - 58, 492), (x + 58, 492), (x + 96, 428), (x + 40, 420)], INK)
    polygon([(x - 52, 488), (x + 52, 488), (x + 88, 434), (x + 40, 428)], RED)
    rrect(x, 492, 124, 30, 14, WHITE)
    ellipse(x + 92, 432, 21, 21, WHITE)


def reindeer():
    # hay nest + squashed gift used as a pillow
    ellipse(400, 878, 340, 66, (150, 172, 220), alpha=0.5)
    for (cx, cy, rx, ry) in ((250, 862, 190, 52), (470, 872, 230, 56), (620, 856, 150, 46)):
        ellipse(cx, cy, rx, ry, (232, 190, 96))
    rng = random.Random(7)
    for _ in range(90):
        x, y = rng.uniform(90, 740), rng.uniform(826, 902)
        capsule(x, y, x + rng.uniform(26, 58), y + rng.uniform(-7, 7), 3.2,
                (206, 158, 66) if rng.random() < 0.5 else (248, 214, 130))

    # tail and kicked-out hind leg (behind body)
    outlined_ellipse(676, 668, 40, 26, CREAM, ang=-0.7)
    capsule(590, 790, 676, 848, 34, BROWN)
    capsule(676, 848, 742, 836, 24, BROWN_DARK)
    rrect(762, 832, 54, 34, 12, INK, ang=-0.15)

    # big sleeping body, belly cream underneath
    outlined_ellipse(418, 730, 292, 152, BROWN, ang=-0.05)
    ellipse(420, 792, 232, 96, CREAM, ang=-0.04)
    ellipse(560, 668, 120, 62, (188, 128, 78), ang=-0.2, alpha=0.45)  # warm sheen
    # spots on the rump
    for (x, y, r) in ((612, 700, 15), (648, 742, 11), (586, 752, 10), (636, 664, 9)):
        ellipse(x, y, r, r * 0.7, CREAM, alpha=0.85)

    # front legs stretched out in front, hooves up
    capsule(262, 812, 138, 862, 30, BROWN)
    capsule(138, 862, 96, 852, 22, BROWN_DARK)
    rrect(76, 846, 52, 36, 13, INK, ang=0.25)
    capsule(300, 846, 196, 900, 30, BROWN_DARK)
    capsule(196, 900, 150, 894, 22, BROWN)
    rrect(128, 890, 52, 36, 13, INK, ang=0.15)

    # squashed gift used as a pillow, in front of the body, under the head
    gift(158, 778, 176, 104, TEAL, GOLD, ang=0.04)
    # neck + head resting sideways on the gift pillow
    capsule(268, 682, 196, 646, 62, BROWN)
    # antlers first (behind head): two big branching beams
    for (bx, lean) in ((196, -46), (262, 34)):
        beam = [(bx, 566), (bx + lean * 0.4, 486), (bx + lean, 404)]
        polyline(beam, 15, INK)
        polyline(beam, 10, ANTLER)
        for (tx, ty, dx, dy) in ((bx + lean * 0.25, 512, -52, -40),
                                 (bx + lean * 0.55, 462, 46, -44),
                                 (bx + lean * 0.85, 424, -40, -48)):
            capsule(tx, ty, tx + dx, ty + dy, 10, INK)
            capsule(tx, ty, tx + dx, ty + dy, 6.5, ANTLER)
    outlined_ellipse(196, 634, 108, 82, BROWN, ang=-0.16)
    ellipse(150, 600, 62, 40, (188, 128, 78), ang=-0.2, alpha=0.65)
    # flopped ear with a bauble caught on it, drawn over the head
    outlined_ellipse(296, 578, 48, 24, BROWN_DARK, ang=0.55)
    ellipse(296, 578, 31, 13, (240, 180, 170), ang=0.55)
    ellipse(334, 606, 14, 14, RED)
    ellipse(329, 601, 5, 5, WHITE)
    # muzzle + glowing red nose, snore puffs
    ellipse(96, 580, 66, 66, (255, 90, 80), alpha=0.20)
    outlined_ellipse(112, 684, 66, 48, MUZZLE, ang=-0.12)
    ellipse(58, 664, 30, 27, INK)
    ellipse(58, 664, 25, 22, (232, 48, 56))
    ellipse(49, 654, 9, 7, (255, 170, 160))
    curve((96, 706), (122, 720), (152, 708), 4.5, INK)      # contented mouth
    capsule(150, 714, 156, 736, 5, (170, 210, 245))         # drool drip
    ellipse(158, 744, 7, 10, (170, 210, 245))
    # closed eye: a happy downward arc with lashes, cheek blush
    curve((168, 622), (196, 640), (226, 620), 6, INK)
    capsule(180, 634, 172, 646, 4, INK)
    capsule(206, 638, 202, 652, 4, INK)
    ellipse(238, 672, 24, 15, (244, 150, 140), alpha=0.75)
    for (x, y, r, a) in ((44, 614, 13, 0.4), (70, 584, 18, 0.3), (104, 556, 23, 0.22)):
        ellipse(x, y, r, r * 0.8, WHITE, alpha=a)

    # ---- harness, half on: one strap buckled, the rest slipped loose ----
    # chest strap curved around the round body, bells along it
    curve((330, 606), (452, 716), (492, 856), 27, INK)
    curve((330, 606), (452, 716), (492, 856), 21, RED)
    curve((330, 606), (452, 716), (492, 856), 6, GOLD)
    for (bx, by) in ((362, 656), (412, 728), (456, 800)):
        bell(bx, by, 14)
    # collar slipped halfway down the neck at a drunken angle
    capsule(238, 612, 336, 716, 23, INK)
    capsule(238, 612, 336, 716, 17, RED_DARK)
    bell(264, 652, 15)
    bell(306, 696, 15)
    # loose strap trailing off the rump into the snow, open buckle
    curve((560, 636), (640, 760), (600, 892), 13, INK)
    curve((560, 636), (640, 760), (600, 892), 9, RED)
    curve((600, 892), (540, 932), (462, 918), 13, INK)
    curve((600, 892), (540, 932), (462, 918), 9, RED)
    rrect(452, 916, 52, 40, 8, GOLD, ang=0.2)
    rrect(452, 916, 34, 23, 6, SNOW, ang=0.2)
    bell(640, 792, 14)
    bell(512, 934, 13)
    bell(392, 946, 12)
    # a harness loop wrongly around the front leg
    ellipse_outline(196, 866, 27, 24, 14, INK, ang=0.4)
    ellipse_outline(196, 866, 27, 24, 9, RED, ang=0.4)
    bell(214, 892, 11)
    # one slack rein drooping from the harness toward the waiting sleigh
    curve((512, 636), (612, 768), (700, 600), 6, RED_DARK)
    # hay tufts spilling in front of the belly
    rng2 = random.Random(21)
    for _ in range(26):
        x, y = rng2.uniform(150, 700), rng2.uniform(876, 906)
        capsule(x, y, x + rng2.uniform(24, 44), y + rng2.uniform(-5, 5), 3.2,
                (206, 158, 66) if rng2.random() < 0.5 else (248, 214, 130))


def dream_and_clock():
    # thought-bubble trail up from the sleeping head, clear of the antlers
    for (x, y, r) in ((318, 522, 14), (352, 462, 21), (388, 398, 29)):
        outlined_ellipse(x, y, r, r * 0.85, WHITE, ow=4)
    # cloud bubble: dreaming of a giant carrot under a summer sun
    for (cx, cy, rx, ry) in ((408, 262, 132, 86), (314, 288, 78, 58),
                             (506, 288, 80, 58), (410, 214, 94, 62)):
        ellipse(cx, cy, rx + 5, ry + 5, INK)
    for (cx, cy, rx, ry) in ((408, 262, 132, 86), (314, 288, 78, 58),
                             (506, 288, 80, 58), (410, 214, 94, 62)):
        ellipse(cx, cy, rx, ry, (240, 248, 255))
    ellipse(502, 208, 34, 34, GOLD)
    for a in range(0, 360, 45):
        rad = math.radians(a)
        capsule(502 + 42 * math.cos(rad), 208 + 42 * math.sin(rad),
                502 + 56 * math.cos(rad), 208 + 56 * math.sin(rad), 5, GOLD)
    ellipse(384, 326, 88, 22, (190, 230, 190), alpha=0.85)  # dream meadow
    # fat carrot, tip down into the meadow, greens fanned thin
    for (dx, dy) in ((-58, -22), (-66, 10), (-44, -48), (-16, -62), (14, -58)):
        capsule(338, 228, 338 + dx, 228 + dy, 7, GREEN)
    polygon([(310, 214), (414, 252), (356, 340), (306, 288)], INK)
    polygon([(318, 222), (404, 254), (356, 330), (314, 286)], ORANGE)
    capsule(338, 262, 374, 250, 5, (205, 96, 30))
    capsule(344, 294, 372, 284, 5, (205, 96, 30))

    # alarm clock ringing ignored in the snow by the hooves
    cx, cy = 316, 946
    for r in (58, 76):
        pts = [(cx + r * math.cos(a), cy - 18 + r * 0.7 * math.sin(a))
               for a in (-2.6, -2.2, -1.8, -1.4)]
        polyline(pts, 4.5, (120, 140, 200), alpha=0.85)
    capsule(cx - 30, cy + 40, cx - 46, cy + 66, 7, INK)
    capsule(cx + 30, cy + 40, cx + 46, cy + 66, 7, INK)
    ellipse(cx - 40, cy - 52, 24, 17, GOLD, ang=-0.5)
    ellipse(cx + 40, cy - 52, 24, 17, GOLD, ang=0.5)
    ellipse(cx, cy, 56, 56, INK)
    ellipse(cx, cy, 50, 50, RED)
    ellipse(cx, cy, 40, 40, WHITE)
    for a in range(0, 360, 90):
        rad = math.radians(a)
        capsule(cx + 30 * math.cos(rad), cy + 30 * math.sin(rad),
                cx + 36 * math.cos(rad), cy + 36 * math.sin(rad), 4, INK)
    capsule(cx, cy, cx, cy - 28, 5, INK)
    capsule(cx, cy, cx + 20, cy + 12, 5, INK)
    ellipse(cx, cy, 6, 6, RED)


def snowfall():
    rng = random.Random(99)
    for _ in range(240):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r = rng.uniform(2.0, 5.2)
        ellipse(x, y, r, r, WHITE, alpha=rng.uniform(0.35, 0.9))


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += img[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    sky()
    ground()
    sleigh()
    reindeer()
    santa()          # in front, so the watch and tapping foot read clearly
    dream_and_clock()
    snowfall()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
