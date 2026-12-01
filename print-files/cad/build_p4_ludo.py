#!/usr/bin/env python3
"""No Skips P4 Ludo: our own 4 player board, pegs and keys.

Units mm. Display orientation: face (visible side) at z = T, back at z = 0, viewed from +z,
x right, y up. Print orientation (exported) is the part rotated 180 deg about X so the
visible face is on the bed.

Board 360 x 360 mm (same footprint as the Six Cuts chess board), 15 x 15 cells of 24 mm.
Pinwheel split: four IDENTICAL tiles (9 x 6 cells = 216 x 144 mm: one 6 x 6 yard + one 3 x 6 arm)
round a 3 x 3 centre piece (72 x 72 mm). One tile geometry, four colourways.

Needs: pip install manifold3d trimesh shapely rtree mapbox-earcut
Run:   python build_p4_ludo.py [outdir]
"""
import sys, os, json, math, zipfile
import numpy as np
import trimesh
from shapely.geometry import Polygon, Point, box, MultiPolygon
from shapely import affinity
from shapely.ops import unary_union
import manifold3d as m3d
from manifold3d import Manifold, CrossSection, FillRule, OpType

# ---------------------------------------------------------------- parameters
C = 24.0                 # cell pitch
T = 6.0                  # board thickness
BAND = 1.2               # colour inlay band under the visible face
BEV = 0.6                # stepped bevel (3 steps of 0.2)
CELL = 22.0              # track cell square (2.0 gap)
MARGIN = (C - CELL) / 2
PEG_D = 13.0
RC_PEG = 1.0             # corner radius of the peg and of the chess blocks
SEAT_CLR = 0.2           # guide clearance per side
SEAT_R = PEG_D / 2 + SEAT_CLR      # 6.7 (half width of the square seat)
SEAT_RC = RC_PEG + SEAT_CLR        # 1.2 seat corner radius: the seat is the peg offset by 0.2
SEAT_GUIDE = BAND + 0.05 # straight guide wall depth (inlay band plus 0.05 so no two edges share a plane)
SEAT_DEPTH = 4.2         # total depth to floor
SEAT_RF = SEAT_R - (SEAT_DEPTH - SEAT_GUIDE)   # 3.75 floor half width (45 deg faces)
PEG_FOOT = 2.7           # 45 deg foot chamfer height
PEG_RB = PEG_D / 2 - PEG_FOOT                   # 3.8 bottom half width
KEY_T = 3.1              # production key (chess board rule: 0.1 shy of the pocket)
POCKET_D = 3.2
KEY_CLR = 0.2            # pocket clearance per side
KEY_GROW = 0.175         # production key grown by this: gap 0.025 mm a side (owner picked this on the chess board keys, 27 Nov)
INSET = 0.1              # seam edges pulled in 0.1 mm each: two pieces leave a 0.2 mm seam (as the chess quadrants)
TILE_W, TILE_H = 9 * C, 6 * C
CENTRE = 3 * C
BOARD = 15 * C
SEG = 64
DENS = 1.24              # g/cm3 PLA

COLOURWAYS = ['red', 'bone', 'night', 'tri']     # tile A (bottom left), then CCW: B, C, D
GLYPH = {'red': 'heart', 'bone': 'diamond', 'night': 'spade', 'tri': 'club'}   # card suits: one per player


# ---------------------------------------------------------------- helpers
def cs_from_poly(poly):
    polys = [poly] if isinstance(poly, Polygon) else list(poly.geoms)
    contours = []
    for p in polys:
        if p.is_empty:
            continue
        contours.append(np.array(p.exterior.coords)[:-1])
        for h in p.interiors:
            contours.append(np.array(h.coords)[:-1])
    return CrossSection(contours, FillRule.EvenOdd)


def ext(poly, z0, z1):
    if poly.is_empty:
        return None
    return Manifold.extrude(cs_from_poly(poly), z1 - z0).translate((0, 0, z0))


def union_all(ms):
    ms = [m for m in ms if m is not None]
    return Manifold.batch_boolean(ms, OpType.Add) if len(ms) > 1 else ms[0]


def to_trimesh(m):
    mesh = m.to_mesh()
    return trimesh.Trimesh(vertices=np.array(mesh.vert_properties)[:, :3],
                           faces=np.array(mesh.tri_verts), process=False)


def rsq(cx, cy, half, r=1.0):
    return box(cx - half + r, cy - half + r, cx + half - r, cy + half - r).buffer(r, quad_segs=8)


def circ(cx, cy, r, segs=SEG):
    return Point(cx, cy).buffer(r, quad_segs=segs // 4)


def seat_poly(x=0.0, y=0.0, clr=SEAT_CLR):
    return rsq(x, y, PEG_D / 2 + clr, RC_PEG + clr)


def seat_solid(clr=SEAT_CLR):
    """Square peg seat cavity (Six Cuts is built of rounded squares), face at z=T: 1.25 straight guide, 45 degree faces down to a
    flat square floor. The seat is the peg offset by clr, so the corners match too."""
    half, rc = PEG_D / 2 + clr, RC_PEG + clr
    floor_half = half - (SEAT_DEPTH - SEAT_GUIDE)
    zf, zg = T - SEAT_DEPTH, T - SEAT_GUIDE
    # sharp cornered squares for the cone: every face is exactly 45 degrees, hips included (rounded corners would flatten to 55 degrees
    # at the diagonal and need support); the corner room is free, the peg is held by the rounded guide above
    sq = lambda h: box(-h, -h, h, h)
    cone = Manifold.batch_hull([ext(sq(floor_half), zf, zf + 0.01), ext(sq(half), zg - 0.01, zg)])
    return union_all([cone, ext(rsq(0, 0, half, rc), zg - 0.01, T + 0.2)])


def stepped_body(poly, z0=0.0, z1=T):
    """Extrude poly with a 3 step 0.2 mm bevel at both faces."""
    steps = [(-0.6, 0.0, 0.2), (-0.4, 0.2, 0.4), (-0.2, 0.4, 0.6),
             (0.0, 0.6, T - 0.6),
             (-0.2, T - 0.6, T - 0.4), (-0.4, T - 0.4, T - 0.2), (-0.6, T - 0.2, T)]
    parts = []
    for off, a, b in steps:
        p = poly.buffer(off, join_style=2, mitre_limit=5) if off else poly
        parts.append(ext(p, a, b))
    return union_all(parts)


# ---------------------------------------------------------------- glyphs
GLYPH_UPRIGHT = True    # True: every yard suit reads upright from the front edge of the board (tiles are turned 90 deg each in the pinwheel,
                        # so the glyph is counter-rotated in the tile). False: each suit faces its own player.


def glyph(kind, cx, cy, s=1.0, rot=0.0):
    """Card suit, 14.5 mm tall at s=1 (diamond a touch taller to match the optical weight of the others). rot = degrees about its centre."""
    h = 14.5 * s * (1.1 if kind == 'diamond' else 1.0)
    g = suit(kind, h)
    if rot:
        g = affinity.rotate(g, rot, origin=(0, 0))
    return affinity.translate(g, cx, cy)


# ---------------------------------------------------------------- tri stripes
def stripes(region, width, bbox_c, phase=0.37):
    """Return (red, ivory) parts of region cut into diagonal R, I, K stripes (K = base shows)."""
    cx, cy = bbox_c
    R = 400
    cols = {0: [], 1: [], 2: []}
    n = int(2 * R / width) + 2
    for i in range(-n // 2, n // 2 + 1):
        band = box(i * width + phase, -R, (i + 1) * width + phase, R)
        band = affinity.rotate(band, 45, origin=(0, 0))
        band = affinity.translate(band, cx, cy)
        cols[i % 3].append(band)
    red = region.intersection(unary_union(cols[0]))
    ivo = region.intersection(unary_union(cols[1]))
    return red, ivo


def fill(region, cw, centre, stripe_w):
    """Colour a region by colourway: returns (red, ivory) polygons. Night/black = nothing."""
    e = Polygon()
    if cw == 'red':
        return region, e
    if cw == 'bone':
        return e, region
    if cw == 'night':
        return e, e
    return stripes(region, stripe_w, centre)


# ---------------------------------------------------------------- tile
def tile_outline():
    pts = [(TILE_W - INSET, 0), (TILE_W - INSET, TILE_H - INSET), (0, TILE_H - INSET)]
    pts += [(3 + 3 * math.cos(math.radians(a)), 3 + 3 * math.sin(math.radians(a))) for a in range(180, 271, 10)]
    return Polygon(pts)


def key_poly(u, v, ang):
    """Bow tie key centred at (u, v) with the seam along direction ang (degrees)."""
    p = Polygon([(-6, -4), (-3, 0), (-6, 4), (6, 4), (3, 0), (6, -4)])
    p = affinity.rotate(p, ang, origin=(0, 0))
    return affinity.translate(p, u, v)


KEY_BASE = Polygon([(-6, -4), (-3, 0), (-6, 4), (6, 4), (3, 0), (6, -4)])   # u along seam, v across


def tile_keys():
    """Key centres and seam directions in tile local frame: (x, y, rot_deg).
    rot 90: seam runs along y (u=y). rot 0: seam runs along x."""
    ks = []
    for y in (2 * C, 4 * C):                  # right edge, seam with the next tile
        ks.append((TILE_W, y, 90))
    for x in (2 * C, 4 * C):                  # top left edge, seam with the previous tile
        ks.append((x, TILE_H, 0))
    ks.append((7.5 * C, TILE_H, 0))           # top right edge, seam with the centre piece
    return ks


def key_shape(x, y, rot, grow=0.0):
    p = KEY_BASE
    if rot == 90:
        # u along y, v along x: swap axes (u,v)->(v,u) means rotate by 90 then mirror not needed (symmetric)
        p = affinity.rotate(p, 90, origin=(0, 0))
    p = affinity.translate(p, x, y)
    return p.buffer(grow, quad_segs=6) if grow else p


def tile_seats():
    s = []
    for r in range(0, 6):
        for c in (6, 8):
            s.append(((c + .5) * C, (r + .5) * C))
    for r in range(0, 6):
        s.append((7.5 * C, (r + .5) * C))
    for dx in (-17, 17):
        for dy in (-17, 17):
            s.append((3 * C + dx, 3 * C + dy))
    return sorted(set(s))


def tile_regions(cw, cut=True):
    """Colour regions of one tile for colourway cw: (red poly, ivory poly)."""
    red, ivo = [], []

    # yard pad + keyline + glyph
    pcx, pcy = 3 * C, 3 * C
    pad = rsq(pcx, pcy, 60.0, 6.0)
    key = pad.buffer(1.2 + 1.2, join_style=1).difference(pad.buffer(1.2, join_style=1))
    ivo.append(key)
    g = glyph(GLYPH[cw], pcx, pcy, 1.0, rot=(-90 * COLOURWAYS.index(cw) if GLYPH_UPRIGHT else 0))
    pr, pi = fill(pad, cw, (pcx, pcy), 17.0)
    if cw == 'red':
        pr = pr.difference(g); ivo.append(g)
    elif cw == 'bone':
        pi = pi.difference(g)                 # black glyph (base shows)
    elif cw == 'night':
        ivo.append(g)                         # ivory glyph on black pad
    else:
        pr = pr.difference(g.buffer(1.4)); pi = pi.difference(g.buffer(1.4)); ivo.append(g)
    red.append(pr); ivo.append(pi)

    # track cells (ivory)
    ring_cells = []
    for r in range(0, 6):
        for c in (6, 8):
            ring_cells.append((c, r))
    ring_cells.append((7, 0))
    for (c, r) in ring_cells:
        if (c, r) == (6, 0):
            continue
        ivo.append(rsq((c + .5) * C, (r + .5) * C, CELL / 2, 1.0))

    # start cell (6, 0): fill + start ring
    sc = ((6 + .5) * C, .5 * C)
    cell = rsq(sc[0], sc[1], CELL / 2, 1.0)
    ring = rsq(sc[0], sc[1], 9.1, 2.2).difference(rsq(sc[0], sc[1], 7.9, 1.8))
    if cw == 'night':
        ivo.append(ring)
    else:
        sr, si = fill(cell.difference(ring), cw, sc, 7.0)
        red.append(sr); ivo.append(si)

    # home strip (col 7, rows 1..5): one continuous runway
    strip = box(7 * C + MARGIN, 1 * C + MARGIN, 8 * C - MARGIN, 6 * C - MARGIN)
    if cw == 'night':
        ivo.append(strip.difference(strip.buffer(-1.2)))
    else:
        sr, si = fill(strip, cw, (7.5 * C, 3.5 * C), 7.0)
        red.append(sr); ivo.append(si)

    red = unary_union(red); ivo = unary_union(ivo)
    if cut:
        seats = unary_union([seat_poly(x, y) for x, y in tile_seats()])
        red = red.difference(seats); ivo = ivo.difference(seats)
    return red, ivo


def build_tile(cw, with_parts=True):
    outline = tile_outline()
    body = stepped_body(outline)
    # seats
    s = seat_solid()
    body = body - union_all([s.translate((x, y, 0)) for x, y in tile_seats()])
    # key pockets (from the back, z 0..KEY_T)
    pockets = [ext(key_shape(x, y, r, KEY_CLR), -0.1, POCKET_D) for x, y, r in tile_keys()]
    body = body - union_all(pockets)
    # side flutes on the outer edges (bottom edge y=0 and left edge x=0), plain band at the face
    tris = []
    for x in np.arange(5.0, TILE_W - 2.0, 1.0):
        tris.append(Polygon([(x - 0.4, -0.01), (x + 0.4, -0.01), (x, 0.2)]))
    for y in np.arange(5.0, TILE_H - 2.0, 1.0):
        tris.append(Polygon([(-0.01, y - 0.4), (-0.01, y + 0.4), (0.2, y)]))
    fl = ext(unary_union(tris), BEV, T - BAND)
    body = body - fl
    red, ivo = tile_regions(cw)
    r0, i0 = tile_regions(cw, cut=False)          # pocket in the base is the whole region (the seat cavity is already cut)
    base = body - ext(unary_union([r0, i0]), T - BAND, T + 0.1)
    parts = {'base': base}
    if not ivo.is_empty:
        parts['ivory'] = ext(ivo, T - BAND, T)
    if not red.is_empty:
        parts['red'] = ext(red, T - BAND, T)
    return parts, body


# ---------------------------------------------------------------- centre piece
def centre_seats():
    k = [-24.6, -8.2, 8.2, 24.6]
    return [(CENTRE / 2 + x, CENTRE / 2 + y, 'ABCD'[(0 if (x < 0 and y < 0) else 1 if (x > 0 and y < 0) else 2 if (x > 0 and y > 0) else 3)])
            for x in k for y in k]


def build_centre(order=COLOURWAYS):
    """Block owners: BL = tile A, BR = B, TR = C, TL = D (counter clockwise, same as the board)."""
    outline = box(INSET, INSET, CENTRE - INSET, CENTRE - INSET)
    body = stepped_body(outline)
    seats = centre_seats()
    s = seat_solid()
    body = body - union_all([s.translate((x, y, 0)) for x, y, _ in seats])
    ks = []
    for (x, y, rot) in [(CENTRE / 2, 0, 0), (CENTRE, CENTRE / 2, 90), (CENTRE / 2, CENTRE, 0), (0, CENTRE / 2, 90)]:
        ks.append(ext(key_shape(x, y, rot, KEY_CLR), -0.1, POCKET_D))
    body = body - union_all(ks)
    red, ivo = [], []
    owner = {l: order['ABCD'.index(l)] for l in 'ABCD'}
    for (x, y, l) in seats:
        cw = owner[l]
        cell = rsq(x, y, 7.6, 0.8)
        r_, i_ = fill(cell, cw, (x, y), 5.0)
        red.append(r_); ivo.append(i_)
    # block glyphs at the block centres
    centres = {'A': (CENTRE / 2 - 16.4, CENTRE / 2 - 16.4), 'B': (CENTRE / 2 + 16.4, CENTRE / 2 - 16.4),
               'C': (CENTRE / 2 + 16.4, CENTRE / 2 + 16.4), 'D': (CENTRE / 2 - 16.4, CENTRE / 2 + 16.4)}
    holes = []
    for l, (gx, gy) in centres.items():
        cw = owner[l]
        g = glyph(GLYPH[cw], gx, gy, 0.5)
        if cw == 'bone':
            holes.append(g)            # black glyph on ivory cells (cut)
        else:
            ivo.append(g)
    sc = unary_union([seat_poly(x, y) for x, y, _ in seats])
    red_u = unary_union(red); ivo_u = unary_union(ivo)
    redp = red_u.difference(sc)
    ivop = ivo_u.difference(sc)
    if holes:
        ivop = ivop.difference(unary_union(holes))
        ivo_u = ivo_u.difference(unary_union(holes))
    base = body - ext(unary_union([red_u, ivo_u]), T - BAND, T + 0.1)
    parts = {'base': base}
    if not ivop.is_empty:
        parts['ivory'] = ext(ivop, T - BAND, T)
    if not redp.is_empty:
        parts['red'] = ext(redp, T - BAND, T)
    return parts, body


# ---------------------------------------------------------------- key
def build_key():
    return ext(KEY_BASE.buffer(KEY_GROW, quad_segs=6), 0, KEY_T)


# ---------------------------------------------------------------- pegs (Six Cuts language: rounded square, one cut, 0.6 mm edges, engraved glyph)
PEG_STYLE = 'pyramid'    # 'cut' (square column, one 30 degree cut, glyph) or 'pyramid' (the chess pawn at peg size)
PEG_CUT_DEG = 30.0       # the cut, same range as the chess tip angles (23 to 33 degrees)
PEG_LOW = 20.0           # column height on the low side of the cut
PEG_TOP_Z = 27.0         # pyramid height
PEG_PLINTH = 5.4         # pyramid: straight plinth so the fit in the seat does not depend on the taper
PEG_TIP = 1.8            # pyramid tip flat (pawn: 1.6)
GLYPH_W = 1.0            # engraved stroke on pegs (chess uses 1.6 at four times the size)
GLYPH_K = 0.75           # glyph scale: keeps the diamond inside the 8.8 mm face and inside the tri ivory band
GLYPH_D = 0.5
PEG_GLYPH_Z = {'cut': 14.0, 'pyramid': 13.5}
PEG_BANDS = {'cut': (10.0, 18.0), 'pyramid': (10.0, 17.0)}     # tri: black below, ivory band, red above (red takes the cut face)
PEG_GLYPH = {'red': 'heart', 'bone': 'diamond', 'night': 'spade', 'tri': 'club'}


def suit(kind, h=6.4):
    """Card suit as a solid shape, h mm tall, centred on the origin (suits: heart, diamond, spade, club).
    Spade and club carry a flared stem that sticks out below the body so they cannot be read as an upside-down heart / a blob."""
    C = lambda x, y, r: Point(x, y).buffer(r, quad_segs=16)

    def stem(y_top, y_bot, w_top, w_bot):
        # concave flare: narrow neck widening to the foot (n points per side, quadratic)
        n = 10
        ys = [y_top + (y_bot - y_top) * i / n for i in range(n + 1)]
        ws = [w_top + (w_bot - w_top) * (i / n) ** 2.2 for i in range(n + 1)]
        return Polygon([(-w, y) for w, y in zip(ws, ys)] + [(w, y) for w, y in reversed(list(zip(ws, ys)))])

    if kind == 'heart':
        g = unary_union([Polygon(np.vstack([np.array(c.convex_hull.exterior.coords), [(0, -1.0)]])).convex_hull
                         for c in (C(-0.5, 0.5, 0.5), C(0.5, 0.5, 0.5))] + [Polygon([(-0.93, 0.3), (0.93, 0.3), (0, -1.0)])])
    elif kind == 'diamond':
        g = Polygon([(0, 1.0), (0.68, 0), (0, -1.0), (-0.68, 0)])
    elif kind == 'spade':
        tip = Point(0, 1.0)
        lobes = [C(-0.50, -0.12, 0.47), C(0.50, -0.12, 0.47)]
        body = unary_union([unary_union([l, tip]).convex_hull for l in lobes] + [Polygon([(-0.4, 0.0), (0.4, 0.0), (0, 0.9)]), Polygon([(-0.25, -0.30), (0.25, -0.30), (0.25, 0.10), (-0.25, 0.10)])])
        g = unary_union([body, stem(-0.30, -1.0, 0.13, 0.44)])
    else:   # club: three leaves, a filled core between them, flared stem
        top, left, right = (0, 0.58), (-0.53, -0.10), (0.53, -0.10)
        g = unary_union([C(*top, 0.41), C(*left, 0.41), C(*right, 0.41), Polygon([top, left, right]).buffer(0.1),
                         stem(-0.05, -1.0, 0.13, 0.44)])
    x0, y0, x1, y1 = g.bounds
    g = affinity.translate(g, -(x0 + x1) / 2, -(y0 + y1) / 2)
    return affinity.scale(g, h / (y1 - y0), h / (y1 - y0), origin=(0, 0)).buffer(0.15, quad_segs=8).buffer(-0.15, quad_segs=8)


def peg_ring(kind):
    return suit(kind)


def soft(m, r=0.6, seg=16):
    """Round every edge of a CONVEX solid to r mm (same look as the chess pawn's soft()): hull of small spheres on the eroded
    vertices. Cleaner than Minkowski, whose sliver faces collapse to non-manifold edges when the STL is written in float32."""
    sph = Manifold.sphere(r, seg)
    v = np.asarray(m.minkowski_difference(sph).to_mesh().vert_properties)[:, :3]
    d = np.asarray(sph.to_mesh().vert_properties)[:, :3]
    return Manifold.hull_points((v[:, None, :] + d[None, :, :]).reshape(-1, 3))


def peg_solid(style=None):
    style = style or PEG_STYLE
    h = PEG_D / 2
    slab = lambda half, r, z: ext(rsq(0, 0, half, r), z, z + 0.01)
    if style == 'cut':
        m = Manifold.batch_hull([slab(PEG_RB, RC_PEG, 0), slab(h, RC_PEG, PEG_FOOT), slab(h, RC_PEG, 40.0)])
        t = math.tan(math.radians(PEG_CUT_DEG))
        n = np.array([t, 0.0, -1.0]); nn = np.linalg.norm(n)
        m = m.trim_by_plane(tuple(n / nn), -(PEG_LOW + h * t) / nn)
    else:
        m = Manifold.batch_hull([slab(PEG_RB, RC_PEG, 0), slab(h, RC_PEG, PEG_FOOT), slab(h, RC_PEG, PEG_PLINTH),
                                 slab(PEG_TIP / 2, 0.5, PEG_TOP_Z)])
    return soft(m)


def peg_height(style=None):
    style = style or PEG_STYLE
    return PEG_LOW + PEG_D * math.tan(math.radians(PEG_CUT_DEG)) if style == 'cut' else PEG_TOP_Z


def engrave_peg(m, kind, style):
    """Glyph on the +y and -y faces (front and back), 0.6 mm deep, like the chess pieces."""
    g = peg_ring(kind)
    zc = PEG_GLYPH_Z[style]
    if style == 'cut':
        half, phi = PEG_D / 2, 0.0
    else:
        tp = (PEG_D / 2 - PEG_TIP / 2) / (PEG_TOP_Z - PEG_PLINTH)
        half, phi = PEG_D / 2 - (zc - PEG_PLINTH) * tp, math.atan(tp)
    cut = ext(g, -1.0, GLYPH_D).rotate((90 + math.degrees(phi), 0, 0)).translate((0, half, zc))
    return m - union_all([cut, cut.rotate((0, 0, 180))])


def build_peg(cw, style=None):
    style = style or PEG_STYLE
    s = engrave_peg(peg_solid(style), PEG_GLYPH[cw], style)
    if cw != 'tri':
        return {'body': s}, s
    zb = PEG_BANDS[style]
    blk = s.trim_by_plane((0, 0, -1), -zb[0])
    ivo = s.trim_by_plane((0, 0, 1), zb[0]).trim_by_plane((0, 0, -1), -zb[1])
    red = s.trim_by_plane((0, 0, 1), zb[1])
    return {'black': blk, 'ivory': ivo, 'red': red}, s


# ---------------------------------------------------------------- export
def to_print_orientation(m, h):
    """Rotate 180 deg about X so the visible face (z=T) lies on the bed; shift y by h."""
    mat = np.array([[1, 0, 0, 0], [0, -1, 0, h], [0, 0, -1, T], ])
    return m.transform(mat)


def write_stl(m, path):
    to_trimesh(m).export(path)


def mesh_stats(m):
    tm = to_trimesh(m)
    return dict(vol=float(m.volume()), g=float(m.volume()) / 1000 * DENS, wt=bool(tm.is_watertight),
                bbox=[round(float(x), 3) for x in tm.extents])


def write_3mf(path, objects):
    """objects: list of (name, [(partname, Manifold, extruder 1..4)], (tx, ty, tz)).
    Component objects with per part extruder assignment (Bambu Studio model_settings.config)."""
    ns = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
    res = []
    items = []
    cfg = []
    oid = 1
    for name, parts, (tx, ty, tz) in objects:
        comp_ids = []
        for pname, mm, ex in parts:
            tm = to_trimesh(mm)
            v = tm.vertices; f = tm.faces
            vx = ''.join(f'<vertex x="{a:.5f}" y="{b:.5f}" z="{c:.5f}"/>' for a, b, c in v)
            fx = ''.join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
            res.append(f'<object id="{oid}" type="model"><mesh><vertices>{vx}</vertices><triangles>{fx}</triangles></mesh></object>')
            comp_ids.append((oid, pname, ex)); oid += 1
        comps = ''.join(f'<component objectid="{i}"/>' for i, _, _ in comp_ids)
        res.append(f'<object id="{oid}" type="model"><components>{comps}</components></object>')
        items.append(f'<item objectid="{oid}" transform="1 0 0 0 1 0 0 0 1 {tx} {ty} {tz}" printable="1"/>')
        pc = ''.join(f'<part id="{i}" subtype="normal_part"><metadata key="name" value="{pn}"/>'
                     f'<metadata key="extruder" value="{ex}"/></part>' for i, pn, ex in comp_ids)
        cfg.append(f'<object id="{oid}"><metadata key="name" value="{name}"/><metadata key="extruder" value="{comp_ids[0][2]}"/>{pc}</object>')
        oid += 1
    model = (f'<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="en-US" xmlns="{ns}">'
             f'<metadata name="Title">No Skips P4 Ludo</metadata><resources>{"".join(res)}</resources>'
             f'<build>{"".join(items)}</build></model>')
    ct = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
          '<Default Extension="config" ContentType="text/xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', ct)
        z.writestr('_rels/.rels', rels)
        z.writestr('3D/3dmodel.model', model)
        z.writestr('Metadata/model_settings.config',
                   '<?xml version="1.0" encoding="UTF-8"?><config>' + ''.join(cfg) + '</config>')


SLOT = {'base': 'BLACK', 'ivory': 'IVORY', 'red': 'RED'}


def export_all(out):
    """STLs in print orientation with repo naming P4_<part>_<COLOUR>.stl (colour = AMS slot: BLACK 1, RED 2, IVORY 3)."""
    os.makedirs(out, exist_ok=True)
    stats = {}
    for cw in COLOURWAYS:
        parts, body = build_tile(cw)
        for k, m in parts.items():
            write_stl(to_print_orientation(m, TILE_H), f'{out}/P4_tile_{cw}_{SLOT[k]}.stl')
            stats[f'tile_{cw}_{k}'] = mesh_stats(m)
    parts, body = build_centre()
    for k, m in parts.items():
        write_stl(to_print_orientation(m, CENTRE), f'{out}/P4_centre_{SLOT[k]}.stl')
        stats[f'centre_{k}'] = mesh_stats(m)
    key = build_key()
    write_stl(key, f'{out}/P4_key_IVORY.stl')
    stats['key'] = mesh_stats(key)
    for cw in ('red', 'bone', 'night', 'tri'):
        parts, s_ = build_peg(cw)
        if cw == 'tri':
            for k, col in (('black', 'BLACK'), ('ivory', 'IVORY'), ('red', 'RED')):
                write_stl(parts[k], f'{out}/P4_peg_tri_{col}.stl')
        else:
            write_stl(s_, f'{out}/P4_peg_{cw}_{ {"red": "RED", "bone": "IVORY", "night": "BLACK"}[cw] }.stl')
        stats[f'peg_{cw}'] = mesh_stats(s_)
    json.dump(stats, open(f'{out}/stats.json', 'w'), indent=1)
    return stats


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'out'
    st = export_all(out)
    print(json.dumps({k: (round(v['g'], 2), v['wt']) for k, v in st.items()}, indent=0))
