#!/usr/bin/env python3
"""Plan view render of the assembled P4 Ludo board (display orientation, face up)."""
import sys, math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly, Circle
from shapely import affinity
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
import build_p4_ludo as b

BLACK = '#1b1a18'; IVORY = '#ece4d2'; RED = '#c4372c'; SEAT = '#0e0d0c'; CONE = '#2b2926'


def draw_poly(ax, poly, color, z=2):
    from matplotlib.path import Path
    from matplotlib.patches import PathPatch
    from shapely.geometry.polygon import orient
    polys = [poly] if isinstance(poly, Polygon) else list(poly.geoms)
    for p in polys:
        if p.is_empty or not isinstance(p, Polygon):
            continue
        p = orient(p, 1.0)
        rings = [np.array(p.exterior.coords)] + [np.array(h.coords) for h in p.interiors]
        verts = np.concatenate(rings)
        codes = []
        for r in rings:
            codes += [Path.MOVETO] + [Path.LINETO] * (len(r) - 2) + [Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(verts, codes), fc=color, ec='none', zorder=z))


def tile_geometry(cw):
    red, ivo = b.tile_regions(cw)
    return b.tile_outline(), red, ivo, b.tile_seats()


def centre_geometry():
    seats = b.centre_seats()
    owner = {l: b.COLOURWAYS['ABCD'.index(l)] for l in 'ABCD'}
    red, ivo, holes = [], [], []
    for (x, y, l) in seats:
        r_, i_ = b.fill(b.rsq(x, y, 7.6, 0.8), owner[l], (x, y), 5.0)
        red.append(r_); ivo.append(i_)
    cs = {'A': (b.CENTRE / 2 - 16.4, b.CENTRE / 2 - 16.4), 'B': (b.CENTRE / 2 + 16.4, b.CENTRE / 2 - 16.4),
          'C': (b.CENTRE / 2 + 16.4, b.CENTRE / 2 + 16.4), 'D': (b.CENTRE / 2 - 16.4, b.CENTRE / 2 + 16.4)}
    for l, (gx, gy) in cs.items():
        g = b.glyph(b.GLYPH[owner[l]], gx, gy, 0.5)
        if owner[l] == 'bone':
            holes.append(g)
        else:
            ivo.append(g)
    sc = unary_union([b.seat_poly(x, y) for x, y, _ in seats])
    redp = unary_union(red).difference(sc)
    ivop = unary_union(ivo).difference(sc)
    if holes:
        ivop = ivop.difference(unary_union(holes))
    return b.box(0, 0, b.CENTRE, b.CENTRE), redp, ivop, [(x, y) for x, y, _ in seats]


def main(out):
    fig, ax = plt.subplots(figsize=(11, 11), dpi=170)
    fig.patch.set_facecolor('#d8d2c4')
    ax.set_facecolor('#d8d2c4')
    pieces = []
    for k, cw in enumerate(b.COLOURWAYS):
        o, r, i, s = tile_geometry(cw)
        ang = 90 * k
        f = lambda g: affinity.rotate(g, ang, origin=(180, 180))
        pieces.append((f(o), f(r), f(i), [affinity.rotate(__import__('shapely.geometry', fromlist=['Point']).Point(x, y), ang, origin=(180, 180)).coords[0] for x, y in s]))
    o, r, i, s = centre_geometry()
    o = affinity.translate(o, 144, 144); r = affinity.translate(r, 144, 144); i = affinity.translate(i, 144, 144)
    s = [(x + 144, y + 144) for x, y in s]
    pieces.append((o, r, i, s))
    # board body
    for (po, pr, pi, ps) in pieces:
        draw_poly(ax, po.buffer(-0.3), BLACK, 1)
    for (po, pr, pi, ps) in pieces:
        draw_poly(ax, pi, IVORY, 2)
        draw_poly(ax, pr, RED, 2)
        for (x, y) in ps:
            for poly, fc, z in ((b.seat_poly(x, y), CONE, 4), (b.rsq(x, y, b.SEAT_RF, 0.0), SEAT, 5)):
                px, py = poly.exterior.xy
                ax.fill(px, py, fc=fc, ec='#000' if z == 4 else 'none', lw=0.4, zorder=z)
    # seams
    for (po, *_rest) in pieces:
        x, y = po.exterior.xy
        ax.plot(x, y, color='#000', lw=0.5, zorder=6)
    ax.set_xlim(-6, 366); ax.set_ylim(-6, 366)
    ax.set_aspect('equal'); ax.axis('off')
    fig.savefig(out, bbox_inches='tight', facecolor=fig.get_facecolor())


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '/home/claude/out/P4_ludo/P4_plan.png')
