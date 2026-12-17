"""A tiny vector painter in pure Python: anti-aliased polygon fills, gradients,
soft blur, clipping, a stroke font and a PNG encoder. Standard library only."""

import math
import struct
import zlib


# ---------------------------------------------------------------- geometry

def ellipse(cx, cy, rx, ry, rot=0.0, n=None):
    if n is None:
        n = max(24, int(2 * math.pi * max(rx, ry) / 3))
    c, s = math.cos(rot), math.sin(rot)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * c - y * s, cy + x * s + y * c))
    return pts


def circle(cx, cy, r, n=None):
    return ellipse(cx, cy, r, r, 0.0, n)


def arc_pts(cx, cy, rx, ry, a0, a1, n=None):
    """Points along an elliptical arc, angles in degrees (y axis down)."""
    if n is None:
        n = max(6, int(abs(a1 - a0) / 360 * 2 * math.pi * max(rx, ry) / 3))
    out = []
    for i in range(n + 1):
        t = math.radians(a0 + (a1 - a0) * i / n)
        out.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    return out


def rrect(x0, y0, x1, y1, r):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                       (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        pts += arc_pts(cx, cy, r, r, a0, a0 + 90, max(4, int(r / 2)))
    return pts


def transform(pts, dx=0.0, dy=0.0, rot=0.0, ox=0.0, oy=0.0, sx=1.0, sy=1.0):
    """Scale and rotate (degrees) about (ox, oy), then translate."""
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    out = []
    for x, y in pts:
        x, y = (x - ox) * sx, (y - oy) * sy
        out.append((ox + x * c - y * s + dx, oy + x * s + y * c + dy))
    return out


def bezier(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
                    a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def path(start, *segs, n=24):
    """start, then segments of (c1, c2, end) cubic or (end,) lines."""
    pts = [start]
    cur = start
    for seg in segs:
        if len(seg) == 1:
            pts.append(seg[0])
            cur = seg[0]
        else:
            pts += bezier(cur, seg[0], seg[1], seg[2], n)[1:]
            cur = seg[2]
    return pts


def smooth_closed(points, n=12):
    """Closed Catmull-Rom spline through points."""
    out = []
    m = len(points)
    for i in range(m):
        p0, p1, p2, p3 = (points[(i - 1) % m], points[i],
                          points[(i + 1) % m], points[(i + 2) % m])
        for j in range(n):
            t = j / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t +
                                    (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 +
                                    (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                             for k in (0, 1)))
    return out


def smooth_open(points, n=12):
    out = []
    m = len(points)
    for i in range(m - 1):
        p0 = points[max(i - 1, 0)]
        p1, p2 = points[i], points[i + 1]
        p3 = points[min(i + 2, m - 1)]
        for j in range(n):
            t = j / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t +
                                    (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 +
                                    (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                             for k in (0, 1)))
    out.append(points[-1])
    return out


def stroke(pts, width, closed=False, cap=True):
    """Contours covering a thick polyline with round joins (fill nonzero)."""
    r = width / 2
    contours = []
    m = len(pts)
    segs = m if closed else m - 1
    for i in range(segs):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % m]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        if L < 1e-9:
            continue
        nx, ny = -dy / L * r, dx / L * r
        contours.append([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                         (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)])
    nj = max(8, int(r * 1.5))
    for i, (x, y) in enumerate(pts):
        if not closed and not cap and i in (0, m - 1):
            continue
        if r > 0.8:
            contours.append(circle(x, y, r, nj))
    return contours


def area(c):
    a = 0.0
    for i in range(len(c)):
        x0, y0 = c[i]
        x1, y1 = c[(i + 1) % len(c)]
        a += x0 * y1 - x1 * y0
    return a / 2


# ------------------------------------------------------------ rasterising

def raster(contours, w, h, ss=4, orient=True):
    """Coverage mask {y: (x0, [cov...])} using nonzero winding."""
    if contours and isinstance(contours[0][0], (int, float)):
        contours = [contours]
    edges = []
    for c in contours:
        if len(c) < 3:
            continue
        flip = orient and area(c) < 0
        n = len(c)
        for i in range(n):
            x0, y0 = c[i]
            x1, y1 = c[(i + 1) % n]
            if y0 == y1:
                continue
            d = 1
            if y0 > y1:
                x0, y0, x1, y1 = x1, y1, x0, y0
                d = -1
            if flip:
                d = -d
            edges.append((y0, y1, x0, (x1 - x0) / (y1 - y0), d))
    if not edges:
        return {}
    ymin = max(0, int(math.floor(min(e[0] for e in edges))))
    ymax = min(h - 1, int(math.ceil(max(e[1] for e in edges))))
    xs_all = [p[0] for c in contours for p in c]
    xmin = max(0, int(math.floor(min(xs_all))))
    xmax = min(w - 1, int(math.ceil(max(xs_all))))
    if ymin > ymax or xmin > xmax:
        return {}
    buckets = {}
    for e in edges:
        a = max(ymin, int(math.floor(e[0])))
        b = min(ymax, int(math.ceil(e[1])))
        for y in range(a, b + 1):
            buckets.setdefault(y, []).append(e)
    W = xmax - xmin + 1
    inv = 1.0 / ss
    rows = {}
    for py in range(ymin, ymax + 1):
        es = buckets.get(py)
        if not es:
            continue
        acc = [0.0] * (W + 1)
        diff = [0.0] * (W + 2)
        hit = False
        for s in range(ss):
            sy = py + (s + 0.5) * inv
            xs = []
            for (y0, y1, x0, k, d) in es:
                if y0 <= sy < y1:
                    xs.append((x0 + (sy - y0) * k, d))
            if len(xs) < 2:
                continue
            xs.sort()
            wnd = 0
            for j in range(len(xs) - 1):
                wnd += xs[j][1]
                if wnd != 0:
                    a = xs[j][0] - xmin
                    b = xs[j + 1][0] - xmin
                    if a < 0:
                        a = 0.0
                    if b > W:
                        b = float(W)
                    if b <= a:
                        continue
                    hit = True
                    ia, ib = int(a), int(b)
                    if ia == ib:
                        acc[ia] += (b - a) * inv
                    else:
                        acc[ia] += (ia + 1 - a) * inv
                        diff[ia + 1] += inv
                        diff[ib] -= inv
                        if ib < W:
                            acc[ib] += (b - ib) * inv
        if not hit:
            continue
        run = 0.0
        row = [0.0] * W
        for i in range(W):
            run += diff[i]
            v = acc[i] + run
            row[i] = 1.0 if v > 1.0 else v
        rows[py] = (xmin, row)
    return rows


def blur_mask(mask, radius, w, h):
    if not mask or radius <= 0:
        return mask
    pad = int(radius * 2) + 2
    y0 = max(0, min(mask) - pad)
    y1 = min(h - 1, max(mask) + pad)
    x0 = max(0, min(v[0] for v in mask.values()) - pad)
    x1 = min(w - 1, max(v[0] + len(v[1]) for v in mask.values()) + pad)
    W, H = x1 - x0 + 1, y1 - y0 + 1
    grid = [[0.0] * W for _ in range(H)]
    for y, (mx, row) in mask.items():
        g = grid[y - y0]
        off = mx - x0
        for i, v in enumerate(row):
            if 0 <= off + i < W:
                g[off + i] = v
    r = max(1, int(round(radius / 1.7)))

    def box1d(line, n):
        p = [0.0] * (n + 1)
        acc = 0.0
        for i in range(n):
            acc += line[i]
            p[i + 1] = acc
        k = 2 * r + 1
        return [(p[min(n, i + r + 1)] - p[max(0, i - r)]) / k for i in range(n)]

    for _ in range(3):
        grid = [box1d(g, W) for g in grid]
        cols = [box1d([grid[y][x] for y in range(H)], H) for x in range(W)]
        grid = [[cols[x][y] for x in range(W)] for y in range(H)]
    out = {}
    for j in range(H):
        g = grid[j]
        if max(g) > 1e-4:
            out[y0 + j] = (x0, g)
    return out


def intersect(m1, m2):
    out = {}
    for y, (xa, ra) in m1.items():
        if y not in m2:
            continue
        xb, rb = m2[y]
        lo = max(xa, xb)
        hi = min(xa + len(ra), xb + len(rb))
        if hi <= lo:
            continue
        out[y] = (lo, [ra[x - xa] * rb[x - xb] for x in range(lo, hi)])
    return out


def subtract(m1, m2):
    out = {}
    for y, (xa, ra) in m1.items():
        if y not in m2:
            out[y] = (xa, ra)
            continue
        xb, rb = m2[y]
        nb = len(rb)
        row = []
        for i, v in enumerate(ra):
            j = xa + i - xb
            c = rb[j] if 0 <= j < nb else 0.0
            row.append(v * (1 - c))
        out[y] = (xa, row)
    return out


# ------------------------------------------------------------------ paints

def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def hexc(s):
    s = s.lstrip('#')
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def linear(p0, p1, c0, c1):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L2 = dx * dx + dy * dy

    def f(x, y):
        t = ((x - p0[0]) * dx + (y - p0[1]) * dy) / L2
        t = 0.0 if t < 0 else 1.0 if t > 1 else t
        return mix(c0, c1, t)
    return f


def radial(cx, cy, r, c0, c1, ry=None):
    ry = ry or r

    def f(x, y):
        t = math.hypot((x - cx) / r, (y - cy) / ry)
        t = 1.0 if t > 1 else t
        return mix(c0, c1, t)
    return f


def stops(p0, p1, cols):
    """Linear gradient with evenly spaced colour stops."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L2 = dx * dx + dy * dy
    n = len(cols) - 1

    def f(x, y):
        t = ((x - p0[0]) * dx + (y - p0[1]) * dy) / L2
        t = 0.0 if t < 0 else 1.0 if t > 1 else t
        k = min(n - 1, int(t * n))
        return mix(cols[k], cols[k + 1], t * n - k)
    return f


# ------------------------------------------------------------------ canvas

class Canvas:
    def __init__(self, w, h, bg=(255, 255, 255)):
        self.w, self.h = w, h
        n = w * h
        self.r = [float(bg[0])] * n
        self.g = [float(bg[1])] * n
        self.b = [float(bg[2])] * n

    def mask(self, contours, ss=4):
        return raster(contours, self.w, self.h, ss)

    def fill(self, contours, paint, alpha=1.0, blur=0, clip=None, mask=None,
             mode='normal'):
        m = mask if mask is not None else raster(contours, self.w, self.h)
        if blur:
            m = blur_mask(m, blur, self.w, self.h)
        if clip is not None:
            m = intersect(m, clip)
        self.paint_mask(m, paint, alpha, mode)
        return m

    def paint_mask(self, m, paint, alpha=1.0, mode='normal'):
        R, G, B, w = self.r, self.g, self.b, self.w
        func = callable(paint)
        if not func:
            pr, pg, pb = paint
        for y, (x0, row) in m.items():
            base = y * w + x0
            for i, c in enumerate(row):
                if c <= 0.0005:
                    continue
                a = c * alpha
                idx = base + i
                if func:
                    pr, pg, pb = paint(x0 + i + 0.5, y + 0.5)
                if mode == 'normal':
                    R[idx] += (pr - R[idx]) * a
                    G[idx] += (pg - G[idx]) * a
                    B[idx] += (pb - B[idx]) * a
                elif mode == 'multiply':
                    R[idx] += (R[idx] * pr / 255 - R[idx]) * a
                    G[idx] += (G[idx] * pg / 255 - G[idx]) * a
                    B[idx] += (B[idx] * pb / 255 - B[idx]) * a
                elif mode == 'screen':
                    R[idx] += (255 - (255 - R[idx]) * (255 - pr) / 255 - R[idx]) * a
                    G[idx] += (255 - (255 - G[idx]) * (255 - pg) / 255 - G[idx]) * a
                    B[idx] += (255 - (255 - B[idx]) * (255 - pb) / 255 - B[idx]) * a
                elif mode == 'add':
                    R[idx] = min(255.0, R[idx] + pr * a)
                    G[idx] = min(255.0, G[idx] + pg * a)
                    B[idx] = min(255.0, B[idx] + pb * a)

    def full(self, paint):
        w = self.w
        for y in range(self.h):
            for x in range(w):
                i = y * w + x
                self.r[i], self.g[i], self.b[i] = paint(x + 0.5, y + 0.5)

    def line(self, pts, width, paint, alpha=1.0, closed=False, blur=0, clip=None):
        return self.fill(stroke(pts, width, closed), paint, alpha, blur, clip)

    def text(self, s, x, y, size, width, paint, alpha=1.0, spacing=1.5,
             align='left', rot=0.0, clip=None, blur=0):
        cs = text_strokes(s, x, y, size, spacing, align, rot)
        contours = []
        for pl in cs:
            contours += stroke(pl, width)
        return self.fill(contours, paint, alpha, blur, clip)

    def png_bytes(self):
        w, h = self.w, self.h
        raw = bytearray()
        R, G, B = self.r, self.g, self.b
        prev = bytes(w * 3)
        for y in range(h):
            row = bytearray(w * 3)
            base = y * w
            for x in range(w):
                i = base + x
                row[3 * x] = max(0, min(255, int(R[i] + 0.5)))
                row[3 * x + 1] = max(0, min(255, int(G[i] + 0.5)))
                row[3 * x + 2] = max(0, min(255, int(B[i] + 0.5)))
            # filter 2 (Up) compresses smooth artwork well
            up = bytes((row[k] - prev[k]) & 255 for k in range(w * 3))
            raw.append(2)
            raw += up
            prev = row
        def chunk(t, d):
            c = struct.pack('>I', len(d)) + t + d
            return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
        ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
        return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) +
                chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b''))


# -------------------------------------------------------------- stroke font
# Glyphs on a 4 x 6 grid, y down; each glyph is a list of polylines.

def _a(cx, cy, rx, ry, a0, a1):
    return arc_pts(cx, cy, rx, ry, a0, a1, max(6, int(abs(a1 - a0) / 15)))


GLYPHS = {
    'A': [[(0, 6), (2, 0), (4, 6)], [(0.7, 4), (3.3, 4)]],
    'B': [[(0, 0), (0, 6)], [(0, 0), (2.4, 0)] + _a(2.4, 1.5, 1.3, 1.5, -90, 90) + [(0, 3)],
          [(0, 3), (2.6, 3)] + _a(2.6, 4.5, 1.4, 1.5, -90, 90) + [(0, 6)]],
    'C': [_a(2, 3, 2, 3, 40, 320)],
    'D': [[(0, 0), (0, 6), (1.6, 6)] + _a(1.6, 3, 2.4, 3, 90, -90) + [(0, 0)]],
    'E': [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    'F': [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
    'G': [_a(2, 3, 2, 3, -40, -330), [(2.3, 3.4), (4, 3.4), (4, 4.6)]],
    'H': [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    'I': [[(2, 0), (2, 6)], [(0.9, 0), (3.1, 0)], [(0.9, 6), (3.1, 6)]],
    'J': [[(4, 0), (4, 4.4)] + _a(2, 4.4, 2, 1.6, 0, 180)],
    'K': [[(0, 0), (0, 6)], [(4, 0), (0, 3.8)], [(1.4, 2.5), (4, 6)]],
    'L': [[(0, 0), (0, 6), (4, 6)]],
    'M': [[(0, 6), (0, 0), (2, 3.6), (4, 0), (4, 6)]],
    'N': [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    'O': [_a(2, 3, 2, 3, 0, 360)],
    'P': [[(0, 6), (0, 0), (2.4, 0)] + _a(2.4, 1.6, 1.6, 1.6, -90, 90) + [(0, 3.2)]],
    'Q': [_a(2, 3, 2, 3, 0, 360), [(2.6, 4.4), (4.2, 6.3)]],
    'R': [[(0, 6), (0, 0), (2.4, 0)] + _a(2.4, 1.6, 1.6, 1.6, -90, 90) + [(0, 3.2)],
          [(2, 3.2), (4, 6)]],
    'S': [_a(2, 1.5, 2, 1.5, -20, -270) + _a(2, 4.5, 2, 1.5, -90, 160)],
    'T': [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    'U': [[(0, 0), (0, 4)] + _a(2, 4, 2, 2, 180, 0) + [(4, 0)]],
    'V': [[(0, 0), (2, 6), (4, 0)]],
    'W': [[(0, 0), (1, 6), (2, 2.4), (3, 6), (4, 0)]],
    'X': [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    'Y': [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
    'Z': [[(0, 0), (4, 0), (0, 6), (4, 6)]],
    '0': [_a(2, 3, 1.8, 3, 0, 360)],
    '1': [[(0.9, 1.2), (2.2, 0), (2.2, 6)], [(0.9, 6), (3.5, 6)]],
    '2': [_a(2, 1.8, 2, 1.8, 200, 380) + [(0, 6), (4, 6)]],
    '3': [_a(2, 1.5, 1.9, 1.5, 200, 450) + _a(2, 4.5, 2, 1.5, -90, 160)],
    '4': [[(3, 6), (3, 0), (0, 4.2), (4, 4.2)]],
    '5': [[(3.8, 0), (0.4, 0), (0.1, 2.7)] + _a(2, 4.1, 2, 1.9, 235, 520)],
    '6': [_a(2, 4.1, 1.9, 1.9, 0, 360), [(0.1, 4.1)] + _a(4, 4.1, 3.9, 4.1, 180, 255)],
    '7': [[(0, 0), (4, 0), (1.4, 6)]],
    '8': [_a(2, 1.5, 1.7, 1.5, 0, 360), _a(2, 4.4, 2, 1.6, 0, 360)],
    '9': [_a(2, 1.9, 1.9, 1.9, 0, 360), [(3.9, 1.9)] + _a(0, 1.9, 3.9, 4.1, 0, 75)],
    '!': [[(2, 0), (2, 4)], [(2, 5.8), (2, 5.85)]],
    '.': [[(2, 5.8), (2, 5.85)]],
    ',': [[(2.2, 5.6), (1.6, 6.8)]],
    '-': [[(0.8, 3.2), (3.2, 3.2)]],
    "'": [[(2, 0), (2, 1.6)]],
    ':': [[(2, 1.8), (2, 1.85)], [(2, 5.8), (2, 5.85)]],
    '?': [_a(2, 1.6, 2, 1.6, 180, 405) + [(2, 4)], [(2, 5.8), (2, 5.85)]],
    '/': [[(4, 0), (0, 6)]],
    '#': [[(1.3, 0), (1.3, 6)], [(2.9, 0), (2.9, 6)], [(0, 2), (4, 2)], [(0, 4), (4, 4)]],
    '+': [[(2, 1.2), (2, 4.8)], [(0.2, 3), (3.8, 3)]],
    '*': [[(2, 0.6), (2, 4.6)], [(0.3, 1.6), (3.7, 3.6)], [(3.7, 1.6), (0.3, 3.6)]],
    ' ': [],
}

NARROW = {'I': 2.4, '1': 3.0, '!': 1.2, '.': 1.2, ',': 1.2, "'": 1.2, ':': 1.2, ' ': 2.6}


def text_width(s, size, spacing=1.5):
    u = size / 6.0
    tot = 0.0
    for ch in s:
        tot += (NARROW.get(ch, 4.0) + spacing) * u
    return tot - spacing * u


def text_strokes(s, x, y, size, spacing=1.5, align='left', rot=0.0):
    """Polylines for text whose cap top-left is (x, y) (or centre if align)."""
    u = size / 6.0
    tw = text_width(s, size, spacing)
    ox = x - (tw / 2 if align == 'center' else tw if align == 'right' else 0)
    out = []
    cx = ox
    for ch in s.upper():
        g = GLYPHS.get(ch, [])
        wch = NARROW.get(ch, 4.0)
        shift = (wch - 4.0) / 2
        for pl in g:
            out.append([(cx + (px + shift) * u, y + py * u) for px, py in pl])
        cx += (wch + spacing) * u
    if rot:
        pivot = (x, y + size / 2)
        out = [transform(pl, rot=rot, ox=pivot[0], oy=pivot[1]) for pl in out]
    return out


def arc_text_strokes(s, cx, cy, radius, size, spacing=1.5, top=True, center_deg=None):
    """Polylines for text set along a circle. `radius` is the radius of the
    letters' vertical middle. Top text reads clockwise with letters leaning
    outwards; bottom text reads anticlockwise with letters leaning inwards."""
    u = size / 6.0
    total = text_width(s, size, spacing)
    span = total / radius
    if center_deg is None:
        center_deg = -90.0 if top else 90.0
    c0 = math.radians(center_deg)
    out = []
    pos = 0.0
    for ch in s.upper():
        wch = NARROW.get(ch, 4.0)
        shift = (wch - 4.0) / 2
        mid = pos + wch * u / 2
        if top:
            th = c0 - span / 2 + mid / radius
            upx, upy = math.cos(th), math.sin(th)
            rx, ry = -math.sin(th), math.cos(th)
        else:
            th = c0 + span / 2 - mid / radius
            upx, upy = -math.cos(th), -math.sin(th)
            rx, ry = math.sin(th), -math.cos(th)
        px = cx + radius * math.cos(th)
        py = cy + radius * math.sin(th)
        for pl in GLYPHS.get(ch, []):
            pts = []
            for gx, gy in pl:
                lx = (gx + shift) * u - wch * u / 2
                ly = gy * u - 3 * u
                pts.append((px + rx * lx - upx * ly, py + ry * lx - upy * ly))
            out.append(pts)
        pos += (wch + spacing) * u
    return out


def save(canvas, path_):
    data = canvas.png_bytes()
    with open(path_, 'wb') as f:
        f.write(data)
    return len(data)
