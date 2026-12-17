#!/usr/bin/env python3
"""Night Shift Operator - retro-futuristic mission patch.

Pure-stdlib deterministic renderer: draws at 2x supersampling with
scanline fills, box-downsamples to 1024x1024, writes a PNG by hand.
No external assets, fonts or libraries, so it runs identically anywhere.
"""
import math, os, struct, zlib

S = 2                      # supersample factor
W = H = 1024 * S
buf = bytearray(W * H * 3)

NAVY   = (11, 16, 38)
NAVY2  = (18, 27, 64)
CREAM  = (246, 234, 205)
ORANGE = (240, 106, 45)
AMBER  = (250, 183, 49)
TEAL   = (32, 178, 170)
TEALD  = (16, 92, 102)
RED    = (214, 48, 49)
INK    = (8, 10, 24)

def px(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i:i+3] = bytes(c)

def hline(y, x0, x1, c):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0); x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)

def fill_all(c):
    global buf
    buf = bytearray(bytes(c) * (W * H))

def circle(cx, cy, r, c):
    cx, cy, r = cx * S, cy * S, r * S
    for y in range(int(cy - r), int(cy + r) + 1):
        dy = y - cy
        dx = math.sqrt(max(0.0, r * r - dy * dy))
        hline(y, int(cx - dx), int(cx + dx), c)

def ring(cx, cy, r_out, r_in, c):
    cx, cy = cx * S, cy * S
    ro, ri = r_out * S, r_in * S
    for y in range(int(cy - ro), int(cy + ro) + 1):
        dy = y - cy
        dxo = math.sqrt(max(0.0, ro * ro - dy * dy))
        if abs(dy) < ri:
            dxi = math.sqrt(ri * ri - dy * dy)
            hline(y, int(cx - dxo), int(cx - dxi), c)
            hline(y, int(cx + dxi), int(cx + dxo), c)
        else:
            hline(y, int(cx - dxo), int(cx + dxo), c)

def poly(pts, c):
    p = [(x * S, y * S) for x, y in pts]
    ys = [q[1] for q in p]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(p)
        for i in range(n):
            x1, y1 = p[i]; x2, y2 = p[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            hline(y, int(xs[i]), int(xs[i + 1]), c)

def rect(x0, y0, x1, y1, c):
    for y in range(int(y0 * S), int(y1 * S) + 1):
        hline(y, int(x0 * S), int(x1 * S), c)

def rrect(x0, y0, x1, y1, r, c):
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, c)

def capsule(p1, p2, w, c):
    (x1, y1), (x2, y2) = p1, p2
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], c)
    circle(x1, y1, w / 2, c)
    circle(x2, y2, w / 2, c)

def arc_band(cx, cy, r, w, a0, a1, c, step=0.6):
    """Thick arc from angle a0 to a1 degrees (0=east, CCW positive in math,
    but screen y is flipped, so positive goes up)."""
    n = max(2, int(abs(a1 - a0) / step))
    prev = None
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        pt = (cx + r * math.cos(a), cy - r * math.sin(a))
        if prev:
            capsule(prev, pt, w, c)
        prev = pt

def star4(cx, cy, r, c):
    poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
          (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
          (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
          (cx - r * 0.22, cy - r * 0.22)], c)

# ---- stroke font: polylines in a 0..1 box (y down) -------------------------
GLYPH = {
 'A': [[(0,1),(.5,0),(1,1)], [(.22,.62),(.78,.62)]],
 'C': [[(.92,.22),(.62,0),(.3,.06),(0,.38),(0,.62),(.3,.94),(.62,1),(.92,.78)]],
 'E': [[(.9,0),(0,0),(0,1),(.9,1)], [(0,.5),(.72,.5)]],
 'F': [[(.9,0),(0,0),(0,1)], [(0,.5),(.7,.5)]],
 'G': [[(.92,.24),(.6,0),(.28,.08),(0,.4),(0,.62),(.3,.94),(.64,1),(.95,.82),(.95,.58),(.58,.58)]],
 'H': [[(0,0),(0,1)], [(1,0),(1,1)], [(0,.5),(1,.5)]],
 'I': [[(.5,.02),(.5,.98)]],
 'M': [[(0,1),(0,0),(.5,.55),(1,0),(1,1)]],
 'N': [[(0,1),(0,0),(1,1),(1,0)]],
 'O': [[(.28,0),(.72,0),(1,.3),(1,.7),(.72,1),(.28,1),(0,.7),(0,.3),(.28,0)]],
 'P': [[(0,1),(0,0),(.72,0),(1,.24),(.72,.5),(0,.5)]],
 'R': [[(0,1),(0,0),(.72,0),(1,.24),(.72,.5),(0,.5)], [(.55,.5),(1,1)]],
 'S': [[(.9,.18),(.6,0),(.25,.08),(0,.32),(.2,.52),(.8,.6),(1,.78),(.72,1),(.3,.96),(0,.8)]],
 'T': [[(0,0),(1,0)], [(.5,0),(.5,1)]],
 'U': [[(0,0),(0,.68),(.28,1),(.72,1),(1,.68),(1,0)]],
 'W': [[(0,0),(.22,1),(.5,.35),(.78,1),(1,0)]],
 '0': [[(.3,0),(.7,0),(1,.32),(1,.68),(.7,1),(.3,1),(0,.68),(0,.32),(.3,0)]],
 '3': [[(.1,.12),(.45,0),(.8,.14),(.62,.46),(.3,.5)], [(.62,.46),(.85,.62),(.72,.92),(.35,1),(.08,.86)]],
 ':': [[(.5,.28),(.5,.34)], [(.5,.68),(.5,.74)]],
 '.': [[(.5,.92),(.5,.98)]],
 ' ': [],
}

def draw_glyph(ch, cx, cy, size, rot_deg, w, c):
    """Draw glyph centred at (cx,cy), rotated rot_deg clockwise on screen."""
    a = math.radians(rot_deg)
    ca, sa = math.cos(a), math.sin(a)
    gw, gh = size * 0.72, size
    for line in GLYPH.get(ch, []):
        pts = []
        for gx, gy in line:
            lx, ly = (gx - 0.5) * gw, (gy - 0.5) * gh
            pts.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca))
        for p1, p2 in zip(pts, pts[1:]):
            capsule(p1, p2, w, c)

def arc_text(text, cx, cy, r, size, w, c, top=True, spread=None):
    n = len(text)
    if spread is None:
        spread = n * (size * 1.18) / r * 180 / math.pi
    for i, ch in enumerate(text):
        t = 0 if n == 1 else i / (n - 1) - 0.5
        if top:
            ang = 90 - t * spread          # math angle, up = 90
            rot = -t * spread
        else:
            ang = -90 + t * spread
            rot = t * spread
        a = math.radians(ang)
        x, y = cx + r * math.cos(a), cy - r * math.sin(a)
        draw_glyph(ch, x, y, size, rot, w, c)

# ---- scene -----------------------------------------------------------------
def draw():
    fill_all(NAVY)
    # faint stars on the square ground
    seed = 1234567
    for _ in range(140):
        seed = (seed * 1103515245 + 12345) & 0x7fffffff
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) & 0x7fffffff
        y = seed % 1024
        if math.hypot(x - 512, y - 512) > 492:
            circle(x, y, 2.2, (120, 140, 190))

    cx = cy = 512
    circle(cx, cy, 486, ORANGE)          # outer merrowed edge
    circle(cx, cy, 472, CREAM)           # lettering band
    # stitch dashes
    for i in range(72):
        a = math.radians(i * 5)
        x, y = cx + 458 * math.cos(a), cy + 458 * math.sin(a)
        circle(x, y, 3.2, ORANGE)
    circle(cx, cy, 344, NAVY2)           # inner field
    ring(cx, cy, 344, 332, ORANGE)

    # retro sunburst wedges inside the field (clipped by re-ring after)
    for i in range(24):
        a0 = math.radians(i * 15)
        a1 = math.radians(i * 15 + 7.5)
        col = TEALD if i % 2 == 0 else (24, 38, 84)
        poly([(cx, cy + 60),
              (cx + 340 * math.cos(a0), cy + 60 + 340 * math.sin(a0)),
              (cx + 340 * math.cos(a1), cy + 60 + 340 * math.sin(a1))], col)
    circle(cx, cy, 344, NAVY2) if False else None
    ring(cx, cy, 344, 330, ORANGE)
    # repaint outside-field spill of wedges: restore band + redraw inner edge
    ring(cx, cy, 472, 344, CREAM)
    for i in range(72):
        a = math.radians(i * 5)
        circle(cx + 458 * math.cos(a), cy + 458 * math.sin(a), 3.2, ORANGE)
    ring(cx, cy, 344, 330, ORANGE)

    # crescent moon behind the head
    circle(cx - 128, 330, 118, AMBER)
    circle(cx - 84, 306, 104, NAVY2)
    star4(cx + 196, 300, 26, CREAM)
    star4(cx + 238, 392, 16, AMBER)
    star4(cx - 232, 470, 15, CREAM)

    # ---- robot operator -----------------------------------------------------
    # shoulders / torso
    poly([(cx - 178, 836), (cx - 128, 690), (cx + 128, 690), (cx + 178, 836)], TEALD)
    poly([(cx - 178, 836), (cx - 128, 690), (cx - 96, 690), (cx - 128, 836)], TEAL)
    # chest gauge
    circle(cx, 772, 44, CREAM)
    circle(cx, 772, 36, NAVY)
    arc_band(cx, 772, 27, 7, 150, 30, AMBER)
    capsule((cx, 772), (cx + 18, 752), 7, ORANGE)
    circle(cx, 772, 7, CREAM)
    # chest stripes
    rect(cx - 150, 812, cx - 70, 826, ORANGE)
    rect(cx + 70, 812, cx + 150, 826, ORANGE)
    # neck
    rect(cx - 42, 640, cx + 42, 700, INK)
    rect(cx - 42, 656, cx + 42, 666, TEAL)
    rect(cx - 42, 680, cx + 42, 690, TEAL)
    # head shell: orange cap over cream jaw
    rrect(cx - 138, 356, cx + 138, 656, 92, ORANGE)
    rrect(cx - 138, 438, cx + 138, 656, 92, CREAM)
    rect(cx - 138, 438, cx + 138, 520, CREAM)
    rect(cx - 138, 430, cx + 138, 442, NAVY)
    # face plate
    rrect(cx - 108, 448, cx + 108, 622, 56, NAVY)
    # visor eyes: two glowing lenses + smile arc of light
    circle(cx - 48, 516, 27, TEAL)
    circle(cx + 48, 516, 27, TEAL)
    circle(cx - 48, 516, 13, CREAM)
    circle(cx + 48, 516, 13, CREAM)
    arc_band(cx, 548, 44, 11, 205, 335, AMBER)
    # cheek vents
    for sgn in (-1, 1):
        for k in range(3):
            capsule((cx + sgn * 76, 566 + k * 16), (cx + sgn * 94, 566 + k * 16), 6, TEALD)
    # headset ear cups + mic boom
    rrect(cx - 172, 470, cx - 128, 580, 20, ORANGE)
    rrect(cx + 128, 470, cx + 172, 580, 20, ORANGE)
    circle(cx - 150, 525, 13, NAVY)
    circle(cx + 150, 525, 13, NAVY)
    capsule((cx + 150, 578), (cx + 96, 640), 13, INK)
    circle(cx + 88, 646, 15, RED)
    # antenna with star tip
    capsule((cx, 356), (cx, 268), 13, CREAM)
    star4(cx, 238, 34, AMBER)
    circle(cx, 238, 9, ORANGE)
    # cap badge: tiny crescent
    circle(cx, 392, 17, CREAM)
    circle(cx + 8, 386, 14, ORANGE)

    # orbit swoosh across the field, in front at the bottom
    arc_band(cx, 560, 300, 13, 198, 342, ORANGE)
    arc_band(cx, 560, 300, 5, 198, 342, CREAM)
    # satellite dot on the orbit
    a = math.radians(215)
    sx, sy = cx + 300 * math.cos(a), 560 - 300 * math.sin(a)
    circle(sx, sy, 17, CREAM)
    circle(sx, sy, 10, RED)

    # ---- lettering on the cream band ---------------------------------------
    arc_text("NIGHT SHIFT", cx, cy, 404, 60, 12.5, NAVY, top=True)
    arc_text("OPERATOR", cx, cy, 404, 60, 12.5, NAVY, top=False)
    star4(cx - 406, cy, 22, ORANGE)
    star4(cx + 406, cy, 22, ORANGE)

def write_png(path):
    # box downsample 2x -> 1024
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            for ch in range(3):
                raw.append((buf[i0 + ch] + buf[i0 + 3 + ch] +
                            buf[i1 + ch] + buf[i1 + 3 + ch] + 2) // 4)
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

if __name__ == "__main__":
    draw()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    try:
        n = write_png(out)
    except OSError:
        out = "entry.png"
        n = write_png(out)
    print(f"wrote {out} {n} bytes 1024x1024")
