"""The World in One Day - Saturday 5 December 2026.

Draws one front-page image summing up the world news of 5 December 2026
and writes it to /output/entry.png. Standard library only, no network.
"""
import base64
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import font_data

W = 1024
H = 1024


def png_bytes(rgb, w, h):
    """Encode an RGB bytearray as a PNG file's bytes."""
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


class Canvas:
    """A tiny RGB raster canvas with shape primitives."""

    def __init__(self, w, h, color):
        self.w = w
        self.h = h
        self.px = bytearray(color) * (w * h)

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(color)

    def blend(self, x, y, color, alpha):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] * (1 - alpha)
                                     + color[k] * alpha)

    def rect(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        row = bytes(color) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def hline(self, x, y, w, color, t=1):
        self.rect(x, y, w, t, color)

    def vline(self, x, y, h, color, t=1):
        self.rect(x, y, t, h, color)

    def circle(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            dx = int((r * r - (yy - cy) ** 2) ** 0.5)
            self.rect(cx - dx, yy, 2 * dx + 1, 1, color)

    def ring(self, cx, cy, r, color, t=2):
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            outer = (r * r - dy * dy) ** 0.5
            inner2 = (r - t) ** 2 - dy * dy
            inner = inner2 ** 0.5 if inner2 > 0 else -1
            self.rect(cx - int(outer), yy, int(outer - inner), 1, color)
            self.rect(cx + int(inner) + 1, yy, int(outer - inner), 1, color)

    def line(self, x0, y0, x1, y1, color, t=1):
        dx, dy = x1 - x0, y1 - y0
        steps = max(abs(dx), abs(dy), 1)
        for s in range(steps + 1):
            x = x0 + dx * s // steps
            y = y0 + dy * s // steps
            self.rect(x - t // 2, y - t // 2, t, t, color)

    def poly(self, pts, color):
        """Filled polygon via scanline even-odd fill."""
        ys = [p[1] for p in pts]
        for yy in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    xs.append(x0 + (yy - y0) * (x1 - x0) // (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.rect(xs[i], yy, xs[i + 1] - xs[i] + 1, 1, color)

    def tri(self, a, b, c, color):
        self.poly([a, b, c], color)


class Font:
    """Minimal TrueType renderer: cmap format 4, glyf outlines."""

    def __init__(self, b64):
        d = base64.b64decode(b64)
        self.d = d
        self.tables = {}
        n = struct.unpack(">H", d[4:6])[0]
        for i in range(n):
            off = 12 + i * 16
            tag = d[off:off + 4].decode("latin1")
            self.tables[tag] = (struct.unpack(">I", d[off + 8:off + 12])[0],
                                struct.unpack(">I", d[off + 12:off + 16])[0])
        ho, _ = self.tables["head"]
        self.units = struct.unpack(">H", d[ho + 18:ho + 20])[0]
        self.locfmt = struct.unpack(">h", d[ho + 50:ho + 52])[0]
        mo, _ = self.tables["maxp"]
        self.nglyphs = struct.unpack(">H", d[mo + 4:mo + 6])[0]
        self._parse_cmap()
        self.cache = {}

    def _t(self, tag):
        o, l = self.tables[tag]
        return self.d[o:o + l]

    def _parse_cmap(self):
        c = self._t("cmap")
        n = struct.unpack(">H", c[2:4])[0]
        sub = None
        for i in range(n):
            plat, enc = struct.unpack(">HH", c[4 + i * 8:8 + i * 8])
            off = struct.unpack(">I", c[8 + i * 8:12 + i * 8])[0]
            if struct.unpack(">H", c[off:off + 2])[0] == 4:
                sub = c[off:]
                if plat == 3:
                    break
        self.cmap = sub
        segx2 = struct.unpack(">H", sub[6:8])[0]
        self.seg = segx2 // 2
        self.end = struct.unpack(">%dH" % self.seg, sub[14:14 + segx2])
        p = 14 + segx2 + 2
        self.start = struct.unpack(">%dH" % self.seg, sub[p:p + segx2])
        p += segx2
        self.delta = struct.unpack(">%dh" % self.seg, sub[p:p + segx2])
        p += segx2
        self.rangeoff_pos = p
        self.rangeoff = struct.unpack(">%dH" % self.seg, sub[p:p + segx2])

    def glyph_id(self, ch):
        cp = ord(ch)
        sub = self.cmap
        for i in range(self.seg):
            if self.start[i] <= cp <= self.end[i]:
                if self.rangeoff[i] == 0:
                    return (cp + self.delta[i]) & 0xFFFF
                pos = (self.rangeoff_pos + 2 * i + self.rangeoff[i]
                       + 2 * (cp - self.start[i]))
                g = struct.unpack(">H", sub[pos:pos + 2])[0]
                return (g + self.delta[i]) & 0xFFFF if g else 0
        return 0

    def _loca(self, gid):
        lo, _ = self.tables["loca"]
        if self.locfmt == 1:
            a, b = struct.unpack(">II", self.d[lo + gid * 4:lo + gid * 4 + 8])
        else:
            a, b = [v * 2 for v in
                    struct.unpack(">HH", self.d[lo + gid * 2:lo + gid * 2 + 4])]
        return a, b

    def advance(self, gid):
        ho, _ = self.tables["hmtx"]
        nh = struct.unpack(">H", self._t("hhea")[34:36])[0]
        g = min(gid, nh - 1)
        return struct.unpack(">H", self.d[ho + g * 4:ho + g * 4 + 2])[0]

    def outline(self, gid, depth=0):
        """Return list of contours, each a list of (x, y, on) points."""
        if gid in self.cache:
            return self.cache[gid]
        go, _ = self.tables["glyf"]
        a, b = self._loca(gid)
        if a == b or depth > 3:
            self.cache[gid] = []
            return []
        g = self.d[go + a:go + b]
        ncont = struct.unpack(">h", g[0:2])[0]
        result = []
        if ncont < 0:
            # Composite glyph: gather component outlines with offsets.
            pos = 10
            while True:
                flags, comp = struct.unpack(">HH", g[pos:pos + 4])
                pos += 4
                if flags & 0x0001:
                    dx, dy = struct.unpack(">hh", g[pos:pos + 4])
                    pos += 4
                else:
                    dx, dy = g[pos], g[pos + 1]
                    pos += 2
                if flags & 0x0008:
                    pos += 2
                elif flags & 0x0040:
                    pos += 4
                elif flags & 0x0080:
                    pos += 8
                for cont in self.outline(comp, depth + 1):
                    result.append([(x + dx, y + dy, on) for x, y, on in cont])
                if not (flags & 0x0020):
                    break
        else:
            ends = struct.unpack(">%dH" % ncont, g[10:10 + 2 * ncont])
            pos = 10 + 2 * ncont
            ilen = struct.unpack(">H", g[pos:pos + 2])[0]
            pos += 2 + ilen
            total = ends[-1] + 1 if ncont else 0
            flags = []
            while len(flags) < total:
                f = g[pos]
                pos += 1
                flags.append(f)
                if f & 0x08:
                    rep = g[pos]
                    pos += 1
                    flags.extend([f] * rep)
            xs, ys = [], []
            x = 0
            for f in flags:
                if f & 0x02:
                    v = g[pos]
                    pos += 1
                    x += v if f & 0x10 else -v
                elif not (f & 0x10):
                    x += struct.unpack(">h", g[pos:pos + 2])[0]
                    pos += 2
                xs.append(x)
            y = 0
            for f in flags:
                if f & 0x04:
                    v = g[pos]
                    pos += 1
                    y += v if f & 0x20 else -v
                elif not (f & 0x20):
                    y += struct.unpack(">h", g[pos:pos + 2])[0]
                    pos += 2
                ys.append(y)
            start = 0
            for e in ends:
                pts = [(xs[i], ys[i], bool(flags[i] & 0x01))
                       for i in range(start, e + 1)]
                result.append(pts)
                start = e + 1
        self.cache[gid] = result
        return result


def _flatten(contours, scale, ox, oy):
    """Turn TrueType contours into polygons in device coordinates."""
    polys = []
    for cont in contours:
        pts = []
        n = len(cont)
        if n == 0:
            continue
        # Start point: first on-curve point, else midpoint of first curve.
        start = None
        for i in range(n):
            if cont[i][2]:
                start = cont[i]
                seq = [cont[(i + k) % n] for k in range(n)]
                break
        if start is None:
            x0, y0, _ = cont[0]
            x1, y1, _ = cont[1 % n]
            start = ((x0 + x1) // 2, (y0 + y1) // 2, True)
            seq = list(cont)
        cur = start
        pts.append((ox + cur[0] * scale, oy - cur[1] * scale))
        i = 0
        while i < len(seq):
            p = seq[i]
            if p[2]:
                pts.append((ox + p[0] * scale, oy - p[1] * scale))
                cur = p
                i += 1
            else:
                nxt = seq[(i + 1) % len(seq)]
                if nxt[2]:
                    end = nxt
                    step_to = (i + 2)
                else:
                    end = ((p[0] + nxt[0]) // 2, (p[1] + nxt[1]) // 2, True)
                    step_to = i + 1
                for s in range(1, 7):
                    t = s / 6.0
                    bx = ((1 - t) ** 2 * cur[0] + 2 * (1 - t) * t * p[0]
                          + t * t * end[0])
                    by = ((1 - t) ** 2 * cur[1] + 2 * (1 - t) * t * p[1]
                          + t * t * end[1])
                    pts.append((ox + bx * scale, oy - by * scale))
                cur = end
                i = step_to if nxt[2] else i + 1
                if nxt[2]:
                    cur = nxt
        polys.append(pts)
    return polys


def _fill_polys(cv, polys, color):
    """Nonzero-winding fill with 2x2 subsample coverage."""
    pts_all = [p for poly in polys for p in poly]
    if not pts_all:
        return
    minx = max(0, int(min(p[0] for p in pts_all)))
    maxx = min(cv.w - 1, int(max(p[0] for p in pts_all)) + 1)
    miny = max(0, int(min(p[1] for p in pts_all)))
    maxy = min(cv.h - 1, int(max(p[1] for p in pts_all)) + 1)
    edges = []
    for poly in polys:
        for i in range(len(poly)):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % len(poly)]
            if y0 != y1:
                edges.append((x0, y0, x1, y1))
    for yy in range(miny, maxy + 1):
        for xx in range(minx, maxx + 1):
            cover = 0
            for sy in (0.25, 0.75):
                py = yy + sy
                for sx in (0.25, 0.75):
                    px = xx + sx
                    wind = 0
                    for x0, y0, x1, y1 in edges:
                        if y0 <= py < y1 or y1 <= py < y0:
                            xi = x0 + (py - y0) * (x1 - x0) / (y1 - y0)
                            if xi > px:
                                wind += 1 if y1 > y0 else -1
                    if wind != 0:
                        cover += 1
            if cover == 4:
                cv.set(xx, yy, color)
            elif cover:
                cv.blend(xx, yy, color, cover / 4.0)


class Text:
    def __init__(self, font):
        self.font = font

    def width(self, s, size):
        scale = size / self.font.units
        return sum(self.font.advance(self.font.glyph_id(c)) * scale
                   for c in s)

    def draw(self, cv, x, y, s, size, color):
        """Draw s with baseline at y; returns the advance width."""
        scale = size / self.font.units
        cx = x
        for ch in s:
            gid = self.font.glyph_id(ch)
            polys = _flatten(self.font.outline(gid), scale, cx, y)
            _fill_polys(cv, polys, color)
            cx += self.font.advance(gid) * scale
        return cx - x


def wrap(text, font, size, maxw):
    """Greedy word wrap; returns a list of lines."""
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if font.width(trial, size) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


PALETTES = [
    dict(name="navy", bg=(238, 233, 220), mast=(14, 42, 71),
         mastfg=(245, 240, 228), card=(250, 248, 242), line=(14, 42, 71),
         ink=(24, 26, 30), accent=(178, 34, 44), accent2=(30, 96, 140),
         chip=(14, 42, 71), chipfg=(245, 240, 228)),
    dict(name="ink", bg=(233, 228, 216), mast=(22, 22, 24),
         mastfg=(240, 234, 220), card=(247, 244, 236), line=(22, 22, 24),
         ink=(26, 26, 28), accent=(146, 108, 24), accent2=(90, 90, 96),
         chip=(22, 22, 24), chipfg=(240, 234, 220)),
    dict(name="teal", bg=(230, 238, 234), mast=(10, 74, 74),
         mastfg=(240, 246, 242), card=(248, 250, 248), line=(10, 74, 74),
         ink=(22, 30, 30), accent=(196, 84, 30), accent2=(16, 110, 100),
         chip=(10, 74, 74), chipfg=(240, 246, 242)),
    dict(name="burgundy", bg=(240, 234, 226), mast=(94, 22, 34),
         mastfg=(248, 242, 234), card=(251, 248, 244), line=(94, 22, 34),
         ink=(30, 24, 24), accent=(24, 70, 110), accent2=(150, 44, 40),
         chip=(94, 22, 34), chipfg=(248, 242, 234)),
    dict(name="slate", bg=(232, 235, 238), mast=(38, 54, 74),
         mastfg=(242, 245, 248), card=(249, 250, 251), line=(38, 54, 74),
         ink=(24, 28, 34), accent=(196, 60, 40), accent2=(52, 110, 150),
         chip=(38, 54, 74), chipfg=(242, 245, 248)),
]


def icon(cv, kind, x, y, w, h, c, c2):
    """Small pictograms, one per story, drawn with canvas primitives."""
    cx, cy = x + w // 2, y + h // 2
    if kind == "asteroid":  # probe sampling a small rock
        cv.circle(x + w - 26, y + 24, 15, c2)
        cv.circle(x + w - 32, y + 18, 4, c)
        cv.poly([(x + 8, y + h - 14), (x + 30, y + h - 30),
                 (x + 44, y + h - 12)], c)
        cv.line(x + 40, y + h - 26, x + w - 34, y + 30, c, 3)
        cv.rect(x + 6, y + h - 40, 16, 12, c)
        cv.line(x + 14, y + h - 40, x + 14, y + h - 52, c, 2)
    elif kind == "vial":  # twice-yearly injection
        cv.rect(cx - 6, y + 8, 12, 26, c)
        cv.rect(cx - 2, y + 2, 4, 8, c2)
        cv.line(cx, y + 34, cx + 16, y + h - 6, c, 3)
        cv.circle(cx + 19, y + h - 4, 3, c2)
        cv.rect(x + 8, y + h - 16, 20, 10, c2)
    elif kind == "fire":  # tunnel blaze
        cv.poly([(x + 6, y + h - 8), (x + 6, y + 26), (x + 20, y + 10),
                 (x + w - 20, y + 10), (x + w - 6, y + 26),
                 (x + w - 6, y + h - 8)], c2)
        cv.poly([(cx, y + 14), (cx + 10, y + 34), (cx + 5, y + 44),
                 (cx + 12, y + 52), (cx, y + h - 10), (cx - 12, y + 52),
                 (cx - 5, y + 44), (cx - 10, y + 34)], c)
        cv.circle(cx, y + h - 22, 6, c2)
    elif kind == "mic":  # press secretary podium mic
        cv.rect(cx - 4, y + 4, 8, 22, c)
        cv.circle(cx, y + 8, 6, c)
        cv.line(cx, y + 26, cx, y + h - 18, c, 3)
        cv.poly([(x + 10, y + h - 4), (x + 16, y + h - 18),
                 (x + w - 16, y + h - 18), (x + w - 10, y + h - 4)], c2)
    elif kind == "burst":  # explosion at a research site
        pts = []
        for i in range(16):
            ang = 3.14159 * i / 8
            r = 26 if i % 2 == 0 else 12
            pts.append((cx + int(r * math.cos(ang)),
                        cy - 6 + int(r * math.sin(ang))))
        cv.poly(pts, c)
        cv.rect(x + 8, y + h - 14, w - 16, 8, c2)
    elif kind == "missile":  # barrage over a city
        cv.line(x + 12, y + h - 8, x + 26, y + h - 8, c2, 4)
        cv.rect(x + 6, y + h - 22, 12, 14, c2)
        cv.rect(x + 22, y + h - 18, 10, 10, c2)
        cv.poly([(x + w - 30, y + 6), (x + w - 14, y + 6),
                 (x + w - 8, y + 20), (x + w - 24, y + 26)], c)
        cv.line(x + w - 26, y + 24, x + 34, y + h - 26, c, 2)
        cv.circle(x + 32, y + h - 28, 5, c)
    elif kind == "chip":  # AI warning
        cv.rect(cx - 16, cy - 16, 32, 32, c)
        cv.rect(cx - 8, cy - 8, 16, 16, c2)
        for i in range(-1, 2):
            cv.vline(cx + i * 12, y + 4, 10, c, 3)
            cv.vline(cx + i * 12, y + h - 14, 10, c, 3)
            cv.hline(x + 4, cy + i * 12, 10, c, 3)
            cv.hline(x + w - 14, cy + i * 12, 10, c, 3)
    elif kind == "barrel":  # oil price cut
        cv.rect(cx - 14, y + 6, 28, h - 12, c)
        cv.hline(cx - 14, y + 16, 28, c2, 3)
        cv.hline(cx - 14, y + h - 19, 28, c2, 3)
        cv.poly([(cx + 22, y + 10), (cx + 30, y + 22), (cx + 22, y + 32),
                 (cx + 14, y + 22)], c2)
    elif kind == "plane":  # ground stop
        cv.poly([(x + 6, cy), (x + w - 18, cy - 12), (x + w - 6, cy),
                 (x + w - 18, cy + 4), (x + 30, cy + 4)], c)
        cv.poly([(cx - 4, cy + 2), (cx + 8, cy + 16), (cx - 12, cy + 16)],
                c)
        cv.poly([(x + 12, cy - 2), (x + 22, cy - 14), (x + 28, cy - 2)],
                c)
        cv.circle(x + w - 16, y + h - 14, 9, c2)
        cv.hline(x + w - 21, y + h - 16, 10, (255, 255, 255), 3)
    elif kind == "note":  # a composer's farewell
        cv.circle(cx - 8, y + h - 14, 7, c)
        cv.vline(cx - 1, y + 8, h - 22, c, 3)
        cv.poly([(cx - 1, y + 8), (cx + 14, y + 12), (cx + 14, y + 22),
                 (cx - 1, y + 18)], c2)
        for i in range(3):
            cv.hline(x + 6, y + 16 + i * 8, w - 12, c2, 1)
    elif kind == "ballot":  # state premier bid
        cv.rect(x + 10, y + h - 22, w - 20, 16, c)
        cv.hline(x + 10, y + h - 15, w - 20, c2, 3)
        cv.poly([(cx - 10, y + 4), (cx + 10, y + 4), (cx + 6, y + h - 20),
                 (cx - 6, y + h - 20)], c2)
        cv.line(cx - 4, y + 12, cx, y + 18, c, 2)
        cv.line(cx, y + 18, cx + 5, y + 9, c, 2)
    elif kind == "ship":  # vessel seized at sea
        cv.poly([(x + 6, y + h - 22), (x + w - 6, y + h - 22),
                 (x + w - 16, y + h - 10), (x + 14, y + h - 10)], c)
        cv.rect(cx - 12, y + h - 34, 24, 12, c2)
        cv.rect(cx + 2, y + h - 44, 6, 10, c)
        for i in range(3):
            cv.line(x + 8 + i * 18, y + h - 5, x + 16 + i * 18,
                    y + h - 5, c2, 2)
    elif kind == "forum":  # Doha Forum diplomacy
        for i in range(4):
            cv.vline(x + 10 + i * 14, y + 14, h - 24, c, 4)
        cv.hline(x + 6, y + 8, w - 12, c2, 4)
        cv.hline(x + 6, y + h - 10, w - 12, c2, 4)
        cv.tri((x + 6, y + 8), (x + w - 6, y + 8), (cx, y - 2), c2)


STORIES = [
    ("asteroid", "SPACE - CHINA", "Tianwen-2 Samples an Asteroid",
     "China's probe taps spinning Kamo'oalewa, the smallest body ever "
     "sampled; return set for 2027.", "CONFIRMED"),
    ("vial", "HEALTH - ZAMBIA", "HIV Shield Lands at $40 a Year",
     "Twice-yearly lenacapavir shots, near 100% protective, reach "
     "Zambia; 190,000 people covered.", "CONFIRMED"),
    ("fire", "CHINA", "Tunnel Fire Kills 26 in Fujian",
     "A truck blaze traps traffic inside a highway tunnel in Fujian; "
     "at least 26 people are dead.", "REPORTED"),
    ("mic", "USA", "Waltz Named Press Secretary",
     "Trump picks UN envoy Mike Waltz for the White House podium; "
     "he starts the job on 1 January.", "CONFIRMED"),
    ("burst", "RUSSIA", "Blast at Russia's Nuclear City",
     "An explosion at the Sarov weapons research centre kills five; "
     "officials rule out a radiation leak.", "REPORTED"),
    ("missile", "UKRAINE", "Ballistic Barrage Hits Kyiv",
     "Russian missiles leave two dead and 17 hurt in the capital, "
     "President Zelenskyy says.", "REPORTED"),
    ("chip", "UK - TECH", "MI6 Chief Warns on AI Risk",
     "Britain's spy chief urges an AI crisis hotline with China as "
     "machine dangers grow.", "REPORTED"),
    ("barrel", "ENERGY", "Saudi Cuts Asia Oil Prices",
     "Riyadh lowers its January prices for Asian buyers as "
     "oil supply recovers.", "REPORTED"),
    ("plane", "USA - TRAVEL", "Cable Fault Halts US Flights",
     "A copper-to-fiber upgrade triggers a rare FAA ground stop "
     "across the United States.", "REPORTED"),
    ("note", "CULTURE", "Eurovision's Ralph Siegel Dies",
     "The German hitmaker behind a Eurovision winner dies "
     "in Munich at the age of 81.", "CONFIRMED"),
    ("ballot", "EUROPE", "AfD Bids for a First Premier",
     "Germany's AfD aims to install its first state premier "
     "in Saxony-Anhalt.", "REPORTED"),
    ("ship", "MIDDLE EAST", "Iran Says It Seized a US Vessel",
     "The Revolutionary Guard says it took control of an "
     "unmanned American vessel.", "REPORTED"),
]

NUMBERS = [("26", "dead in the Fujian tunnel fire"),
           ("$40", "a year for HIV prevention"),
           ("190,000", "people reached in Zambia"),
           ("1.6M", "war casualties cited at Doha"),
           ("81", "Ralph Siegel's age at death")]

TIMELINE = [("00:00", "Asia: probe taps an asteroid"),
            ("07:52", "Iran says US vessel taken"),
            ("08:45", "MI6 chief warns on AI"),
            ("12:00", "Europe: AfD bids for premier"),
            ("18:00", "US: flights halted, Waltz named"),
            ("24:00", "Gulf: oil prices cut for Asia")]

FONTS = {}


def fonts():
    if not FONTS:
        FONTS["sans"] = Text(Font(font_data.SANS))
        FONTS["bold"] = Text(Font(font_data.SANSB))
        FONTS["serif"] = Text(Font(font_data.SERIFB))
    return FONTS


def draw_centered(cv, fnt, s, cx, y, size, color):
    w = fnt.width(s, size)
    fnt.draw(cv, cx - w / 2, y, s, size, color)
    return w


def draw_card(cv, pal, idx, story, x, y, w, h):
    F = fonts()
    kind, region, head, body, status = story
    cv.rect(x, y, w, h, pal["card"])
    for t in range(2):
        cv.hline(x, y + t, w, pal["line"])
        cv.hline(x, y + h - 2 + t, w, pal["line"])
        cv.vline(x + t, y, h, pal["line"])
        cv.vline(x + w - 2 + t, y, h, pal["line"])
    # Number badge and region tag.
    cv.circle(x + 17, y + 17, 12, pal["accent"])
    num = str(idx + 1)
    nw = F["bold"].width(num, 15)
    F["bold"].draw(cv, x + 17 - nw / 2, y + 22, num, 15, pal["mastfg"])
    rw = F["bold"].width(region, 10.5)
    F["bold"].draw(cv, x + w - 10 - rw, y + 21, region, 10.5, pal["accent2"])
    # Pictogram.
    icon(cv, kind, x + w // 2 - 30, y + 30, 60, 52,
         pal["accent2"], pal["accent"])
    # Headline and body.
    ly = y + 100
    for ln in wrap(head, F["bold"], 16.5, w - 20):
        F["bold"].draw(cv, x + 10, ly, ln, 16.5, pal["ink"])
        ly += 19
    ly += 3
    for ln in wrap(body, F["sans"], 12.5, w - 20)[:3]:
        if ly > y + h - 34:
            break
        F["sans"].draw(cv, x + 10, ly, ln, 12.5, pal["ink"])
        ly += 15
    # Status chip.
    cw = F["bold"].width(status, 10) + 14
    cv.rect(x + 10, y + h - 24, int(cw), 15, pal["chip"])
    F["bold"].draw(cv, x + 17, y + h - 13, status, 10, pal["mastfg"])


def draw_masthead(cv, pal, style):
    F = fonts()
    if style == 1:
        cv.rect(0, 0, W, 148, pal["mast"])
        F["bold"].draw(cv, 28, 52, "THE WORLD", 34, pal["mastfg"])
        F["bold"].draw(cv, 28, 92, "IN ONE DAY", 34, pal["mastfg"])
        F["sans"].draw(cv, 28, 122, "One page - the whole day",
                       14, pal["mastfg"])
        draw_centered(cv, F["serif"], "5 DECEMBER 2026", 724, 84, 56,
                      pal["mastfg"])
        draw_centered(cv, F["sans"], "SATURDAY", 724, 122, 17,
                      pal["mastfg"])
        return 148
    if style == 2:
        cv.hline(0, 10, W, pal["line"], 3)
        cv.hline(0, 17, W, pal["line"], 1)
        draw_centered(cv, F["bold"], "THE WORLD IN ONE DAY", W // 2, 48,
                      21, pal["ink"])
        draw_centered(cv, F["serif"], "5 DECEMBER 2026", W // 2, 108, 58,
                      pal["mast"])
        draw_centered(cv, F["sans"],
                      "Saturday - the day's world news on one page",
                      W // 2, 136, 14.5, pal["ink"])
        cv.hline(0, 146, W, pal["line"], 1)
        cv.hline(0, 150, W, pal["line"], 3)
        return 150
    cv.rect(0, 0, W, 148, pal["mast"])
    draw_centered(cv, F["bold"], "THE WORLD IN ONE DAY", W // 2, 36, 19,
                  pal["mastfg"])
    draw_centered(cv, F["serif"], "5 DECEMBER 2026", W // 2, 98, 60,
                  pal["mastfg"])
    draw_centered(cv, F["sans"],
                  "Saturday - the day's world news on one page",
                  W // 2, 130, 14.5, pal["mastfg"])
    return 148


def render(pal_idx=0, style=0):
    pal = PALETTES[pal_idx]
    F = fonts()
    cv = Canvas(W, H, pal["bg"])
    top = draw_masthead(cv, pal, style)
    # Card grid: 4 columns x 3 rows.
    gx, gy, gap = 24, top + 14, 10
    cw = (W - 2 * gx - 3 * gap) // 4
    ch = 190
    for i, story in enumerate(STORIES):
        x = gx + (i % 4) * (cw + gap)
        y = gy + (i // 4) * (ch + gap)
        draw_card(cv, pal, i, story, x, y, cw, ch)
    # Day in numbers strip.
    ny = gy + 3 * ch + 2 * gap + 12
    cv.rect(gx, ny, W - 2 * gx, 70, pal["mast"])
    F["bold"].draw(cv, gx + 14, ny + 24, "THE DAY", 15, pal["mastfg"])
    F["bold"].draw(cv, gx + 14, ny + 46, "IN NUMBERS", 15, pal["mastfg"])
    colw = (W - 2 * gx - 130) // 5
    for i, (num, label) in enumerate(NUMBERS):
        x = gx + 130 + i * colw
        draw_centered(cv, F["serif"], num, x + colw // 2, ny + 32, 25,
                      pal["mastfg"])
        for j, ln in enumerate(wrap(label, F["sans"], 10.5, colw - 8)):
            draw_centered(cv, F["sans"], ln, x + colw // 2,
                          ny + 50 + j * 12, 10.5, pal["mastfg"])
    # Timeline strip.
    ty = ny + 84
    F["bold"].draw(cv, gx, ty + 12, "THE DAY IN UTC", 13, pal["ink"])
    cv.hline(gx, ty + 30, W - 2 * gx, pal["line"], 2)
    step = (W - 2 * gx) // 6
    for i, (tm, label) in enumerate(TIMELINE):
        x = gx + i * step + 6
        cv.circle(gx + i * step + step // 2, ty + 30, 5, pal["accent"])
        draw_centered(cv, F["bold"], tm, gx + i * step + step // 2,
                      ty + 56, 12.5, pal["ink"])
        for j, ln in enumerate(wrap(label, F["sans"], 10.5, step - 10)):
            draw_centered(cv, F["sans"], ln, gx + i * step + step // 2,
                          ty + 72 + j * 12, 10.5, pal["ink"])
    # Footer: date check and legend.
    fy = ty + 96
    cv.hline(gx, fy, W - 2 * gx, pal["line"], 1)
    F["bold"].draw(cv, gx, fy + 20,
                   "DATE CHECK: every story above happened, or was first "
                   "reported, on Saturday 5 December 2026.", 12, pal["ink"])
    F["sans"].draw(cv, gx, fy + 40,
                   "Legend: CONFIRMED = carried by several wires. "
                   "REPORTED = a single wire, told as reported.", 12,
                   pal["ink"])
    return png_bytes(cv.px, W, H)


def main():
    data = render(0, 0)
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    targets = []
    if outdir:
        targets.append(os.path.join(outdir, "entry.png"))
    targets.append("/output/entry.png")
    written = False
    for path in targets:
        try:
            d = os.path.dirname(path)
            if d:
                os.makedirs(d, exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
            written = True
            break
        except OSError:
            continue
    if not written:
        try:
            with open("entry.png", "wb") as f:
                f.write(data)
        except OSError:
            pass


if __name__ == "__main__":
    main()
