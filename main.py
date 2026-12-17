"""Writes entry.png: a tiny, sleepy owl barista pouring its very first latte
heart, which comes out hilariously crooked. Pure standard library."""

import math
import os
import sys

# the grader runs `python3 -P`, which leaves this folder off sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from draw import (Canvas, circle, ellipse, rrect, stroke, smooth_open, smooth_closed,
                  transform, linear, radial, stops, hexc, save, arc_pts, subtract,
                  text_strokes)

W = H = 1024

FEATHER = hexc('9A6A4A')
FEATHER_D = hexc('6E4630')
FEATHER_L = hexc('C29470')
FACE = hexc('F1DFC3')
BELLY = hexc('EBD4B0')
APRON = hexc('6E9C7A')
APRON_D = hexc('4F7A5E')
CREAM = hexc('FFF7EA')
FOAM = hexc('FFF9EF')


class Rand:
    def __init__(self, seed):
        self.s = seed

    def __call__(self):
        self.s = (self.s * 1103515245 + 12345) & 0x7fffffff
        return self.s / 0x7fffffff


def lens(pts, width):
    """A stroke that tapers to a point at its far end, like a feather."""
    n = len(pts)
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1
        t = i / (n - 1)
        w = width / 2 * math.sin(math.pi * (0.25 + 0.75 * t)) ** 0.7
        left.append((x - dy / L * w, y + dx / L * w))
        right.append((x + dy / L * w, y - dx / L * w))
    return left + right[::-1]


# ------------------------------------------------------------- the cafe

def cafe(c):
    c.full(stops((0, 0), (0, 760), [hexc('F0D2A8'), hexc('E8BF8C'), hexc('D9A46F')]))
    # morning window, soft and out of focus
    c.fill(rrect(640, 70, 960, 430, 18), hexc('FFF4D6'), alpha=0.9, blur=14)
    for x in (800,):
        c.fill([(x - 7, 60), (x + 7, 60), (x + 7, 440), (x - 7, 440)], hexc('D8A877'), alpha=0.8, blur=8)
    c.fill([(630, 245), (970, 245), (970, 259), (630, 259)], hexc('D8A877'), alpha=0.8, blur=8)
    # a sunbeam slanting in across the counter
    c.fill([(640, 70), (960, 70), (700, 1024), (260, 1024)], hexc('FFF1CC'), alpha=0.22, blur=40)
    # shelf with blurry cups
    c.fill([(40, 250), (420, 250), (420, 266), (40, 266)], hexc('8E5D3B'), alpha=0.7, blur=6)
    for x, col in ((90, 'E9E2D2'), (160, '7DA7A0'), (230, 'D97C5A'), (330, 'E9E2D2')):
        c.fill(rrect(x - 30, 190, x + 30, 252, 12), hexc(col), alpha=0.65, blur=7)
    # a potted plant, blurred
    c.fill(rrect(880, 560, 980, 700, 14), hexc('C26A47'), alpha=0.6, blur=10)
    for a in (-60, -30, 0, 30, 60):
        t = math.radians(a - 90)
        c.fill(ellipse(930 + 70 * math.cos(t), 560 + 80 * math.sin(t), 22, 54, rot=math.radians(a)),
               hexc('6E9C64'), alpha=0.6, blur=10)
    # wooden counter
    c.fill([(0, 742), (W, 742), (W, H), (0, H)],
           linear((0, 742), (0, H), hexc('C38E5C'), hexc('A06A3E')))
    c.fill([(0, 738), (W, 738), (W, 748), (0, 748)], hexc('E7B985'), alpha=0.8)
    for y, a in ((800, 0.25), (870, 0.2), (950, 0.2)):
        c.line(smooth_open([(0, y), (300, y + 6), (600, y - 4), (1024, y + 5)], 8), 3, hexc('8E5A32'), alpha=a)


# -------------------------------------------------------------- the mug

MUG_C = (610, 652)
MUG_RX, MUG_RY = 176, 102


def mug(c):
    cx, cy = MUG_C
    # shadow on the counter
    c.fill(ellipse(cx + 20, 900, 200, 34), hexc('6E4224'), alpha=0.45, blur=18)
    # handle
    hd = smooth_open([(cx + 160, 700), (cx + 236, 700), (cx + 246, 790), (cx + 150, 830)], 10)
    c.line(hd, 40, hexc('C9D8D2'))
    # body: a speckled sage-glazed ceramic mug
    shape = [(cx - MUG_RX, cy), (cx - MUG_RX + 8, 780)] + \
        arc_pts(cx, 850, MUG_RX - 22, 46, 180, 0, 60) + [(cx + MUG_RX - 8, 780), (cx + MUG_RX, cy)]
    mm = c.fill(shape, linear((cx - MUG_RX, 0), (cx + MUG_RX, 0), hexc('DCE8E2'), hexc('8FB0A6')))
    c.fill(ellipse(cx - 100, 760, 34, 80), hexc('FFFFFF'), alpha=0.45, blur=16, clip=mm)
    rnd = Rand(5)
    for _ in range(70):
        x = cx - MUG_RX + rnd() * MUG_RX * 2
        y = cy + rnd() * 200
        c.fill(circle(x, y, 1.6, 8), hexc('6E8A82'), alpha=0.5, clip=mm)
    # rim
    c.fill(ellipse(cx, cy, MUG_RX, MUG_RY), hexc('EEF4F0'))
    c.fill(ellipse(cx, cy + 3, MUG_RX - 12, MUG_RY - 10), hexc('B7CCC5'))
    # coffee crema
    crema = ellipse(cx, cy + 6, MUG_RX - 20, MUG_RY - 16)
    cm = c.fill(crema, radial(cx - 20, cy, MUG_RX, hexc('C0884E'), hexc('7A4A22'), ry=MUG_RY))
    c.fill(ellipse(cx, cy + 6, MUG_RX - 36, MUG_RY - 28), hexc('D49A5C'), alpha=0.35, blur=12, clip=cm)
    return cm


TIP = (40, 112)


def heart_pts():
    # a heart whose left half got all the milk and whose point wandered off:
    # sharp at the notch and the tip, one huge lobe, one shy little one
    notch = (6, -34)
    left = smooth_open([notch, (-14, -72), (-60, -92), (-104, -70), (-118, -24),
                        (-96, 24), (-44, 66), TIP], 10)
    right = smooth_open([TIP, (38, 66), (58, 26), (70, -10), (62, -44), (38, -58), (18, -52), notch], 10)
    return left + right[1:-1]


def latte_art(c, cm):
    cx, cy = MUG_C
    hx, hy, sx, sy = cx - 8, cy - 4, 1.04, 0.66
    flat = heart_pts()
    heart = [(hx + x * sx, hy + y * sy) for x, y in flat]
    c.fill([(x + 2, y + 3) for x, y in heart], hexc('5E3418'), alpha=0.35, blur=4, clip=cm)
    c.fill(heart, FOAM, clip=cm)
    c.fill([(hx + (x * 0.62 - 20) * sx, hy + (y * 0.62 - 8) * sy) for x, y in flat],
           hexc('FFFFFF'), alpha=0.7, blur=7, clip=cm)
    # the wobbly drag-line where the pour wandered on past the point
    tx, ty = hx + TIP[0] * sx, hy + TIP[1] * sy
    tail = smooth_open([(tx - 2, ty - 2), (tx + 20, ty - 2), (tx + 36, ty - 14), (tx + 54, ty - 8),
                        (tx + 66, ty - 18)], 8)
    c.line(tail, 6, FOAM, clip=cm)
    return (tx + 66, ty - 18)


# ---------------------------------------------------------- the pitcher

PITCHER_C = (570, 466)
PITCHER_ROT = 38


def pitcher_place(pts):
    return transform([(PITCHER_C[0] + x, PITCHER_C[1] + y) for x, y in pts],
                     rot=PITCHER_ROT, ox=PITCHER_C[0], oy=PITCHER_C[1])


def pitcher(c):
    body = smooth_closed([(-40, -56), (36, -56), (44, -20), (54, 40), (46, 58),
                          (-46, 58), (-54, 40), (-46, -20)], 8)
    spout = [(30, -56), (78, -74), (44, -30)]
    handle = smooth_open([(-44, -40), (-82, -36), (-86, 14), (-50, 30)], 8)
    c.line(pitcher_place(handle), 14, hexc('8C979E'))
    pts = pitcher_place(body)
    bm = c.fill([pts, pitcher_place(spout)], linear((PITCHER_C[0] - 60, 0), (PITCHER_C[0] + 60, 0),
                                                    hexc('E9EEF0'), hexc('8D9AA3')))
    c.fill(pitcher_place(ellipse(-18, 0, 10, 44)), hexc('FFFFFF'), alpha=0.7, blur=5, clip=bm)
    c.line(pitcher_place([(-40, -56), (36, -56)]), 5, hexc('C7D0D6'))
    return pitcher_place([(80, -72)])[0]


def milk_stream(c, start, end):
    sx, sy = start
    ex, ey = end
    pts = []
    for i in range(21):
        t = i / 20
        x = sx + (ex - sx) * t * t + 6 * math.sin(t * 3)
        y = sy + (ey - sy) * t
        pts.append((x, y))
    c.line(pts, 11, hexc('FFFFFF'), alpha=0.5, blur=3)
    c.line(pts, 8, FOAM)
    c.fill(ellipse(ex, ey, 14, 6), FOAM)


# -------------------------------------------------------------- the owl

def owl(c):
    # feet and shadow
    c.fill(ellipse(326, 758, 140, 20), hexc('6E4224'), alpha=0.4, blur=14)
    # far wing
    c.fill(ellipse(206, 610, 46, 100, rot=0.25), FEATHER_D)
    # body
    body = ellipse(326, 606, 128, 148)
    bm = c.fill(body, radial(300, 560, 200, FEATHER_L, FEATHER))
    c.fill(ellipse(330, 640, 84, 104), BELLY, clip=bm)
    for y in (575, 610, 645, 680):
        for x in (300, 330, 360):
            c.line(arc_pts(x + (y % 2) * 8, y, 9, 6, 20, 160, 8), 3, hexc('C9A57E'))
    # cozy cafe apron with a neck strap and a pocket
    for x0, x1 in ((298, 286), (354, 366)):
        c.line([(x0, 556), (x1, 500)], 9, APRON_D)
    apron = smooth_closed([(292, 550), (360, 550), (370, 596), (404, 640), (398, 712), (366, 752),
                           (286, 752), (254, 712), (248, 640), (282, 596)], 10)
    am = c.fill(apron, linear((244, 0), (408, 0), APRON, APRON_D), clip=bm)
    c.line(smooth_open([(292, 552), (360, 552)], 2), 4, hexc('8FBFA2'), alpha=0.8, clip=am)
    c.line([(232, 600), (420, 600)], 8, APRON_D, clip=bm)
    # a little bow where the apron strings tie at the side
    bow_dark = hexc('3E6550')
    for lx, rot in ((-17, -0.35), (17, 0.35)):
        c.fill(ellipse(262 + lx, 598, 19, 12, rot=rot), bow_dark)
        c.fill(ellipse(262 + lx, 598, 13, 7, rot=rot), APRON)
    for pts in ([(258, 604), (250, 618), (244, 630)], [(266, 604), (274, 618), (282, 628)]):
        c.fill(lens(smooth_open(pts, 6), 10), bow_dark)
    c.fill(circle(262, 599, 8), bow_dark)
    c.fill(circle(262, 599, 5), APRON)
    c.fill(rrect(296, 640, 356, 690, 10), APRON_D, clip=am)
    c.fill(ellipse(326, 660, 10, 14, rot=0.5), hexc('6E4630'))
    c.line(arc_pts(332, 660, 7, 12, 110, 250, 8), 2.5, APRON_D)
    # feet
    for x in (290, 362):
        for d in (-12, 0, 12):
            c.fill(ellipse(x + d, 752, 8, 6), hexc('E9A23B'))
    # head
    head = ellipse(322, 410, 122, 112)
    hm = c.fill(head, radial(290, 360, 180, FEATHER_L, FEATHER))
    # ruffled bed-head: ear tufts (one flopped over) and a few soft cowlicks
    for (x, y, a, l, w, col) in ((250, 326, -118, 76, 30, FEATHER), (396, 324, -8, 70, 30, FEATHER),
                                 (304, 304, -104, 36, 14, FEATHER_L), (326, 302, -76, 44, 14, FEATHER_L),
                                 (348, 306, -50, 30, 12, FEATHER_L), (206, 424, 165, 26, 12, FEATHER),
                                 (438, 444, 18, 24, 11, FEATHER)):
        t = math.radians(a)
        pts = [(x + l * i / 12 * math.cos(t), y + l * i / 12 * math.sin(t)) for i in range(13)]
        c.fill(lens(pts, w), col)
    c.fill(ellipse(322, 410, 122, 112), radial(290, 360, 180, FEATHER_L, FEATHER), clip=hm)
    # bed-head: a few feathers on the crown and cheeks that slept the wrong way
    for (x, y, a, l, w) in ((290, 318, -140, 30, 12), (338, 312, -30, 34, 12),
                            (316, 314, -88, 28, 10), (214, 380, -160, 22, 10)):
        t = math.radians(a)
        pts = [(x + l * i / 10 * math.cos(t), y + l * i / 10 * math.sin(t)) for i in range(11)]
        c.fill(lens(pts, w), FEATHER_D)
    # ruffled chest feathers poking out above the apron bib
    for (x, y, a) in ((276, 540, -120), (372, 536, -60), (384, 560, -30)):
        t = math.radians(a)
        pts = [(x + 22 * i / 8 * math.cos(t), y + 22 * i / 8 * math.sin(t)) for i in range(9)]
        c.fill(lens(pts, 10), FEATHER_L)
    # facial disc
    fm = c.fill([circle(280, 418, 64), circle(364, 418, 64)], FACE)
    # left eye: half-shut and very, very sleepy
    c.fill(circle(280, 420, 42), hexc('2B1A12'))
    em = c.fill(circle(280, 420, 38), radial(270, 412, 46, hexc('FFD45E'), hexc('E89A1E')))
    c.fill(circle(284, 428, 16), hexc('1A0F0A'), clip=em)
    lid = [(230, 370), (330, 370), (330, 424), (230, 424)]
    c.fill(lid, radial(280, 390, 60, hexc('C89A76'), FEATHER), clip=c.mask(circle(280, 420, 43)))
    c.line([(238, 424), (322, 424)], 6, hexc('2B1A12'))
    # right eye: open, focused on the pour, but with tired bags
    c.fill(circle(366, 420, 42), hexc('2B1A12'))
    em2 = c.fill(circle(366, 420, 38), radial(356, 410, 46, hexc('FFD45E'), hexc('E89A1E')))
    c.fill(circle(376, 434, 18), hexc('1A0F0A'), clip=em2)
    c.fill(circle(370, 428, 5), hexc('FFFFFF'), clip=em2)
    # a heavy, drooping upper lid: still watching the pour, only just
    lid2 = [(318, 360), (414, 360)] + arc_pts(366, 392, 48, 16, 0, 180, 24)
    lm2 = c.mask(circle(366, 420, 43))
    c.fill(lid2, radial(366, 380, 60, hexc('C89A76'), FEATHER), clip=lm2)
    c.line(arc_pts(366, 392, 46, 16, 8, 172, 24), 5, hexc('2B1A12'), clip=c.mask(circle(366, 420, 46)))
    c.line(arc_pts(366, 438, 34, 20, 30, 150, 12), 3, hexc('C9A07A'), alpha=0.8)
    c.line(arc_pts(280, 438, 34, 20, 30, 150, 12), 3, hexc('C9A07A'), alpha=0.8)
    # beak and blush
    # beak, with the tip of a tongue poking out in deep concentration
    c.fill(ellipse(334, 480, 7, 6, rot=0.4), hexc('F07F86'))
    c.fill(smooth_closed([(312, 452), (336, 452), (324, 480)], 4), hexc('E9A23B'))
    for x in (252, 396):
        c.fill(ellipse(x, 462, 20, 10), hexc('F2928A'), alpha=0.55, blur=6)
    # near wing reaching up to steady the pitcher
    wing = smooth_closed([(410, 520), (456, 458), (506, 408), (532, 406), (524, 444), (480, 520),
                          (440, 600), (408, 620)], 10)
    c.fill(wing, linear((400, 0), (520, 0), FEATHER, FEATHER_D))
    for k in range(3):
        c.line(smooth_open([(420 + k * 10, 600 - k * 4), (462 + k * 10, 520 - k * 14)], 6), 3, FEATHER_L, alpha=0.6)


def zzz(c):
    for x, y, s, a in ((176, 300, 30, 0.85), (140, 250, 22, 0.7), (118, 212, 16, 0.55)):
        cs = []
        for pl in text_strokes('Z', x, y, s, rot=-10):
            cs += stroke(pl, 5)
        c.fill(cs, hexc('7A5236'), alpha=a)


def details(c):
    # steam curling up from the latte
    for k, x in enumerate((772, 806)):
        pts = [(x + 10 * math.sin(t / 6 + k * 2), 580 - t * 3) for t in range(0, 34)]
        c.line(smooth_open(pts[::3], 6), 8, hexc('FFFFFF'), alpha=0.5, blur=3)
    # a few stray feathers drifting down
    for x, y, r in ((470, 300, 0.6), (180, 520, -0.4)):
        f = ellipse(x, y, 8, 20, rot=r)
        c.fill(f, FEATHER_L)
        c.line([(x - 12 * math.sin(-r), y - 22 * math.cos(r)), (x + 12 * math.sin(-r), y + 22 * math.cos(r))],
               2, FEATHER_D)


def main():
    out = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    os.makedirs(out, exist_ok=True)
    c = Canvas(W, H)
    cafe(c)
    owl(c)
    cm = mug(c)
    end = latte_art(c, cm)
    spout = pitcher(c)
    milk_stream(c, spout, end)
    zzz(c)
    details(c)
    size = save(c, os.path.join(out, 'entry.png'))
    print('wrote entry.png', size, 'bytes')


if __name__ == '__main__':
    main()
