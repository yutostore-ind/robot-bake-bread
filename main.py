#!/usr/bin/env python3
"""One Image: A Friendly Robot Trying to Bake Bread.

Original 1024x1024 picture, Python standard library only (the grader's
pinned python3.13 has no third-party packages): flat shapes are
rasterised here at 2x, box-downscaled, and encoded as PNG with
zlib/struct.

The one clear comic idea: a tiny round kitchen robot, dusted head to
toe in flour, stands on tiptoe on a flour-slick counter proudly
hoisting a sourdough loaf almost as big as itself. The loaf is
hilariously lopsided -- one side ballooned into a huge golden dome,
the other sagging down in a droopy tip -- while the robot beams at
the viewer, one hand lost inside an oven mitt three sizes too big.
"""

import binascii
import math
import os
import struct
import zlib

SUPERSAMPLE = 2
S = SUPERSAMPLE  # short alias used throughout the rasteriser
SIZE = 1024
EXPECTED_SIZE = (1024, 1024)
MAX_PNG_BYTES = 1024 * 1024  # grader entry must stay under 1 MiB
W = H = SIZE * S


def resolve_output_path():
    """Return the validated output path (ENTRY_OUT or the default).

    Raises ValueError with a clear message for an empty override or a
    path that does not end in .png, instead of failing obscurely later.
    """
    out = os.environ.get("ENTRY_OUT", "/output/entry.png").strip()
    if not out:
        raise ValueError("ENTRY_OUT is set but empty; unset it or give a .png path")
    if not out.lower().endswith(".png"):
        raise ValueError(f"output path must end in .png, got: {out!r}")
    return out

# warm kitchen palette
WALL_TOP = (252, 231, 199)
WALL_LOW = (246, 205, 160)
HALO = (255, 243, 214)
COUNTER = (196, 128, 78)
COUNTER_DARK = (160, 96, 56)
OUTLINE = (74, 44, 34)
STEEL = (196, 222, 228)
STEEL_LIGHT = (232, 246, 248)
STEEL_SHADE = (140, 178, 192)
TEAL = (38, 156, 158)
TEAL_DARK = (24, 116, 122)
CREAM = (255, 248, 234)
FLOUR = (255, 253, 247)
CRUST = (214, 138, 58)
CRUST_LIGHT = (240, 178, 92)
CRUST_DARK = (168, 96, 36)
CRUMB = (252, 230, 188)
RED = (220, 74, 66)
RED_DARK = (178, 48, 44)
CHEEK = (250, 150, 138)
EYE = (38, 42, 58)
GOLD = (250, 196, 72)
WOOD = (176, 116, 66)
SACK = (238, 214, 172)
SACK_DARK = (206, 172, 122)


class Canvas:
    def __init__(self, color):
        self.rows = [bytearray(bytes(color) * W) for _ in range(H)]

    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        self.rows[y][x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * S), int(y1 * S)):
            self.span(y, int(x0 * S), int(x1 * S) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        y_lo = max(0, int((cy - ry) * S))
        y_hi = min(H - 1, int((cy + ry) * S))
        for y in range(y_lo, y_hi + 1):
            dy = ((y + 0.5) / S - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self.span(y, int((cx - dx) * S), int((cx + dx) * S), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def rellipse(self, cx, cy, rx, ry, deg, color):
        """Rotated ellipse, filled by sampling its outline polygon."""
        a = math.radians(deg)
        pts = []
        for i in range(72):
            t = 2 * math.pi * i / 72
            x, y = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + x * math.cos(a) - y * math.sin(a),
                        cy + x * math.sin(a) + y * math.cos(a)))
        self.polygon(pts, color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        y_lo = max(0, int(min(ys) * S))
        y_hi = min(H - 1, int(max(ys) * S))
        n = len(pts)
        for y in range(y_lo, y_hi + 1):
            fy = (y + 0.5) / S
            nodes = []
            for i in range(n):
                x0, yy0 = pts[i]
                x1, yy1 = pts[(i + 1) % n]
                if (yy0 <= fy < yy1) or (yy1 <= fy < yy0):
                    nodes.append(x0 + (fy - yy0) * (x1 - x0) / (yy1 - yy0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(nodes[i] * S), int(nodes[i + 1] * S), color)

    def line(self, pts, color, width):
        r = width / 2.0
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            dist = math.hypot(x1 - x0, y1 - y0)
            steps = max(1, int(dist / max(1.0, r / 2.0)))
            for i in range(steps + 1):
                t = i / steps
                self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)

    def arc(self, cx, cy, rx, ry, a0, a1, color, width):
        pts = []
        steps = 40
        for i in range(steps + 1):
            t = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.line(pts, color, width)

    def rrect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in [(x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)]:
            self.circle(cx, cy, r, color)

    def blob(self, cx, cy, radii, color, squash=1.0):
        """Closed smooth-ish blob from polar radii (degrees step equal)."""
        pts = []
        n = len(radii)
        for i, r in enumerate(radii):
            t = 2 * math.pi * i / n
            pts.append((cx + r * math.cos(t), cy + r * squash * math.sin(t)))
        self.polygon(pts, color)
        return pts

    def downscale(self):
        out = []
        for y in range(SIZE):
            r0, r1 = self.rows[2 * y], self.rows[2 * y + 1]
            row = bytearray(SIZE * 3)
            for x in range(SIZE):
                i, j = 6 * x, 3 * x
                row[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) >> 2
                row[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) >> 2
                row[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) >> 2
            out.append(bytes(row))
        return out


def outlined_ellipse(c, cx, cy, rx, ry, fill, ow=7):
    c.ellipse(cx, cy, rx + ow, ry + ow, OUTLINE)
    c.ellipse(cx, cy, rx, ry, fill)


def smooth_pts(pts, subdiv=6):
    """Catmull-Rom sampling so hand-placed outlines read as soft shapes."""
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1, p2, p3 = pts[i-1], pts[i], pts[(i+1) % n], pts[(i+2) % n]
        for j in range(subdiv):
            t = j / subdiv
            out.append(tuple(
                0.5 * ((2*p1[k]) + (-p0[k]+p2[k])*t +
                       (2*p0[k]-5*p1[k]+4*p2[k]-p3[k])*t*t +
                       (-p0[k]+3*p1[k]-3*p2[k]+p3[k])*t*t*t)
                for k in (0, 1)))
    return out


def draw_background(c):
    for y in range(0, 884, 4):
        t = y / 884.0
        col = tuple(int(WALL_TOP[i] + (WALL_LOW[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        c.rect(0, y, 1024, y + 4, col)
    # soft halo behind the hero so the silhouette pops
    c.circle(512, 500, 392, HALO)
    c.circle(512, 500, 352, (255, 248, 228))
    # two quiet shelves, jars only -- kitchen, no clutter
    for sx in (36, 812):
        c.rrect(sx, 238, sx + 176, 256, 8, WOOD)
        for jx, jh, col in [(sx + 18, 62, TEAL), (sx + 74, 84, RED),
                            (sx + 128, 54, GOLD)]:
            c.rrect(jx, 238 - jh, jx + 40, 238, 9, col)
            c.rrect(jx + 4, 238 - jh - 12, jx + 36, 238 - jh + 2, 6, OUTLINE)
    # counter
    c.rect(0, 884, 1024, 1024, COUNTER)
    c.rect(0, 884, 1024, 902, COUNTER_DARK)
    for x in range(60, 1024, 170):
        c.line([(x, 930), (x + 90, 930)], COUNTER_DARK, 5)
    # spilled flour the robot is standing in
    c.ellipse(512, 922, 330, 46, FLOUR)
    c.ellipse(300, 940, 120, 26, FLOUR)
    c.ellipse(730, 946, 140, 24, FLOUR)
    for fx, fy in [(352, 958), (428, 972), (612, 966), (690, 956)]:
        c.rellipse(fx, fy, 26, 11, -18, (240, 226, 205))  # flour footprints


def draw_props(c):
    # tipped flour sack, bottom left, spilling
    c.polygon([(58, 884), (84, 726), (196, 700), (238, 884)], OUTLINE)
    c.polygon([(68, 884), (92, 736), (190, 712), (228, 884)], SACK)
    c.polygon([(92, 736), (190, 712), (206, 770), (104, 792)], SACK_DARK)
    c.ellipse(146, 726, 44, 15, FLOUR)
    c.ellipse(238, 884, 84, 20, FLOUR)
    # wheat stalk drawn on the sack (no text)
    c.line([(148, 862), (148, 796)], GOLD, 7)
    for i in range(4):
        yy = 806 + i * 15
        c.rellipse(132, yy, 17, 8, -38, GOLD)
        c.rellipse(164, yy, 17, 8, 38, GOLD)
    # rolling pin, bottom right
    c.line([(796, 878), (986, 840)], OUTLINE, 52)
    c.line([(796, 878), (986, 840)], WOOD, 40)
    c.line([(812, 874), (970, 844)], (206, 150, 96), 16)
    c.circle(782, 882, 17, RED_DARK)
    c.circle(1000, 836, 17, RED_DARK)
    c.ellipse(884, 888, 76, 12, FLOUR)


def draw_robot(c):
    # legs on tiptoe, knees bent under the loaf's weight
    c.line([(452, 836), (424, 884), (414, 916)], OUTLINE, 46)
    c.line([(452, 836), (424, 884), (414, 916)], STEEL_SHADE, 32)
    c.line([(572, 836), (612, 880), (646, 904)], OUTLINE, 46)
    c.line([(572, 836), (612, 880), (646, 904)], STEEL_SHADE, 32)
    # feet: one flat, one slipping sideways in the flour
    c.rellipse(408, 928, 58, 24, -6, OUTLINE)
    c.rellipse(408, 924, 52, 19, -6, RED)
    c.rellipse(668, 916, 58, 24, 24, OUTLINE)
    c.rellipse(668, 912, 52, 19, 24, RED)
    c.line([(700, 946), (772, 958)], FLOUR, 12)  # skid mark

    # round belly in a teal apron (loaf will overlap its top)
    outlined_ellipse(c, 512, 788, 154, 112, STEEL)
    c.polygon([(424, 712), (600, 712), (638, 878), (386, 878)], TEAL)
    c.rrect(466, 812, 558, 868, 14, TEAL_DARK)          # apron pocket
    c.rrect(466, 812, 558, 830, 9, TEAL)
    # flour handprint slapped on the apron, below the loaf
    c.ellipse(432, 842, 20, 25, FLOUR)
    for dx, dy, ln, ang in [(-24, -34, 19, -18), (-8, -42, 23, -6),
                            (9, -41, 21, 7), (25, -32, 16, 20),
                            (-30, -6, 15, -58)]:
        c.rellipse(432 + dx, 842 + dy, 7, ln, ang, FLOUR)
    c.ellipse(600, 846, 30, 17, FLOUR)

    # arms reaching up around the loaf (hands drawn later, in front)
    c.line([(398, 760), (300, 742), (258, 692)], OUTLINE, 52)
    c.line([(398, 760), (300, 742), (258, 692)], STEEL, 36)
    c.line([(626, 764), (716, 758), (772, 724)], OUTLINE, 52)
    c.line([(626, 764), (716, 758), (772, 724)], STEEL, 36)
    # teal collar where head meets body, peeking over the loaf
    c.ellipse(512, 482, 92, 30, OUTLINE)
    c.ellipse(512, 478, 86, 25, TEAL)

    # head held high above the loaf: dome, dial ears, antenna
    c.circle(346, 348, 38, OUTLINE)
    c.circle(346, 348, 30, GOLD)
    c.circle(678, 348, 38, OUTLINE)
    c.circle(678, 348, 30, GOLD)
    outlined_ellipse(c, 512, 340, 166, 140, STEEL)
    c.ellipse(458, 272, 100, 56, STEEL_LIGHT)           # dome shine
    c.line([(614, 232), (640, 182)], OUTLINE, 13)
    c.circle(646, 170, 21, OUTLINE)
    c.circle(646, 170, 14, GOLD)
    # puffy chef hat flopped to one side, flour-dusted
    for hx, hy, hr in [(392, 196, 52), (448, 168, 60), (504, 188, 50),
                       (420, 222, 48), (486, 220, 46)]:
        c.circle(hx, hy, hr + 7, OUTLINE)
    for hx, hy, hr in [(392, 196, 52), (448, 168, 60), (504, 188, 50),
                       (420, 222, 48), (486, 220, 46)]:
        c.circle(hx, hy, hr, FLOUR)
    c.rrect(368, 226, 536, 268, 16, OUTLINE)
    c.rrect(375, 233, 529, 262, 12, CREAM)
    c.ellipse(430, 182, 36, 17, (240, 232, 214))
    # face: big shiny eyes, raised brows, open proud grin, rosy cheeks
    for ex in (448, 576):
        c.ellipse(ex, 352, 31, 40, EYE)
        c.circle(ex - 10, 336, 11, FLOUR)
        c.circle(ex + 9, 366, 6, FLOUR)
    c.arc(448, 300, 38, 20, 200, 340, OUTLINE, 10)
    c.arc(576, 300, 38, 20, 200, 340, OUTLINE, 10)
    c.arc(448, 344, 34, 38, 185, 355, STEEL, 17)         # content eyelids
    c.arc(576, 344, 34, 38, 185, 355, STEEL, 17)
    grin = [(512 + 58 * math.cos(math.radians(a)),
             408 + 46 * math.sin(math.radians(a))) for a in range(8, 173, 8)]
    c.polygon(grin, OUTLINE)                             # wide proud grin
    grin = [(512 + 50 * math.cos(math.radians(a)),
             408 + 39 * math.sin(math.radians(a))) for a in range(8, 173, 8)]
    c.polygon(grin, (122, 52, 48))
    c.ellipse(512, 442, 27, 12, (238, 128, 128))         # tongue
    c.ellipse(404, 420, 34, 21, CHEEK)
    c.ellipse(620, 420, 34, 21, CHEEK)
    # flour dusted over dome and cheeks
    c.ellipse(622, 272, 26, 12, FLOUR)
    c.circle(646, 288, 10, FLOUR)
    c.ellipse(388, 456, 24, 11, FLOUR)
    c.circle(648, 392, 15, FLOUR)
    c.circle(372, 322, 12, FLOUR)
    for fx, fy, r in [(540, 246, 8), (656, 452, 7), (358, 408, 7)]:
        c.circle(fx, fy, r, FLOUR)


def draw_hands(c):
    # bare three-prong claw gripping the loaf's lower-left crust
    for a in (-52, -8, 40):
        t = math.radians(-90 + a)
        c.line([(258, 692), (258 + 50 * math.cos(t), 692 + 50 * math.sin(t))],
               OUTLINE, 22)
        c.line([(258, 692), (258 + 45 * math.cos(t), 692 + 45 * math.sin(t))],
               STEEL_SHADE, 13)
    c.circle(258, 692, 27, OUTLINE)
    c.circle(258, 692, 20, STEEL)
    # oversized oven mitt cupping the sagging right side from below
    c.rellipse(798, 706, 64, 84, 28, OUTLINE)
    c.rellipse(798, 706, 56, 76, 28, RED)
    c.rellipse(738, 736, 29, 46, 56, OUTLINE)
    c.rellipse(738, 736, 22, 39, 56, RED)
    for dx, dy in [(-24, -38), (18, -50), (-36, 2), (28, -2), (-12, 36),
                   (30, 34)]:
        c.circle(798 + dx, 706 + dy, 10, CREAM)         # mitt polka dots
    c.rellipse(764, 776, 48, 20, 28, RED_DARK)          # mitt cuff
    c.ellipse(812, 742, 26, 13, FLOUR)
    c.rellipse(806, 664, 52, 30, 34, OUTLINE)           # droop over mitt
    c.rellipse(806, 664, 44, 23, 34, CRUST)
    c.rellipse(792, 653, 26, 11, 34, CRUST_LIGHT)


def draw_loaf(c):
    # Hilariously lopsided boule: huge ballooned dome on the left, the
    # right side sagging low into a droopy tip over the mitt.
    pts = [(256, 676), (240, 586), (300, 516), (404, 478), (512, 484),
           (592, 522), (656, 562), (742, 592), (810, 636), (824, 686),
           (766, 726), (656, 746), (518, 754), (386, 746), (298, 720)]
    cx, cy = 532, 618
    big = [(cx + (x - cx) * 1.03, cy + (y - cy) * 1.045) for x, y in pts]
    c.polygon(smooth_pts(big), OUTLINE)
    c.polygon(smooth_pts(pts), CRUST)
    # golden dome light + darker baked underside
    c.ellipse(408, 566, 150, 66, CRUST_LIGHT)
    c.polygon(smooth_pts([(262, 676), (386, 740), (520, 748), (660, 740),
                          (770, 720), (812, 684), (740, 748), (560, 772),
                          (380, 764), (286, 722)]), CRUST_DARK)
    # the sagging droop, outlined against the mitt
    c.rellipse(818, 688, 54, 32, 36, OUTLINE)
    c.rellipse(818, 688, 46, 25, 36, CRUST)
    c.rellipse(804, 676, 28, 13, 36, CRUST_LIGHT)
    # pale sourdough scoring: three curved slashes following the dome
    for sx, sy in [(330, 600), (442, 578), (552, 592)]:
        slash = [(sx + 34 * math.sin(t / 46.0), sy - t) for t in range(0, 96, 12)]
        c.line([(x + 7, y + 5) for x, y in slash], CRUST_DARK, 19)
        c.line(slash, CRUMB, 15)
    # flour dusting in small soft clusters + crust speckles
    for fx, fy, rx, ry in [(372, 516, 40, 13), (612, 600, 32, 11),
                           (308, 640, 25, 10), (700, 652, 26, 10)]:
        c.ellipse(fx, fy, rx, ry, (250, 238, 214))
    for fx, fy in [(348, 616), (492, 640), (586, 666), (700, 636),
                   (428, 688), (648, 600)]:
        c.circle(fx, fy, 7, CRUST_DARK)
    # steam curls off the fresh crust, clear of the face
    for sx, sy in [(716, 556)]:
        wave = [(sx + 17 * math.sin(t / 30.0), sy - t) for t in range(0, 118, 10)]
        c.line(wave, (255, 255, 255), 14)
    hx, hy = 764, 446
    c.circle(hx - 15, hy, 17, (255, 196, 196))
    c.circle(hx + 15, hy, 17, (255, 196, 196))
    c.polygon([(hx - 30, hy + 5), (hx + 30, hy + 5), (hx, hy + 42)],
              (255, 196, 196))


def draw_flour_puffs(c):
    for cx, cy, r in [(196, 420, 30), (238, 452, 22), (856, 372, 26),
                      (846, 470, 18), (168, 640, 24), (862, 700, 22)]:
        c.circle(cx, cy, r, FLOUR)
        c.circle(cx + r, cy + 8, int(r * 0.66), FLOUR)
        c.circle(cx - r, cy + 10, int(r * 0.58), FLOUR)
    for fx, fy, r in [(150, 520, 8), (884, 540, 9), (250, 330, 7),
                      (780, 300, 8), (120, 760, 7), (910, 780, 8)]:
        c.circle(fx, fy, r, FLOUR)


def draw_scene():
    c = Canvas(WALL_TOP)
    draw_background(c)
    draw_props(c)
    draw_robot(c)
    draw_loaf(c)
    draw_hands(c)
    draw_flour_puffs(c)
    return c


def write_png(rows, path):
    """Encode downscaled RGB rows as PNG, guarding the entry contract.

    Fails loudly before writing anything if the frame is not exactly
    1024x1024 or the encoded file would exceed the 1 MiB limit.
    """
    if len(rows) != EXPECTED_SIZE[1] or any(
            len(row) != EXPECTED_SIZE[0] * 3 for row in rows):
        raise ValueError(
            f"frame must be {EXPECTED_SIZE[0]}x{EXPECTED_SIZE[1]} RGB, "
            f"got {len(rows)} rows of "
            f"{len(rows[0]) // 3 if rows else 0} pixels")
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    if len(png) >= MAX_PNG_BYTES:
        raise ValueError(
            f"encoded PNG is {len(png)} bytes, over the 1 MiB entry limit")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out = resolve_output_path()
    size = write_png(draw_scene().downscale(), out)
    print(f"wrote {out}: {SIZE}x{SIZE}, {size} bytes")


if __name__ == "__main__":
    main()
