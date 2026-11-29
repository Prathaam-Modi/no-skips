"""
P7 "All Six" dice - No Skips Play line.

Every face removes the SAME volume of material:  n pips * cap_volume(n) = K
so a 1 is one big dimple and a 6 is six small ones, and the centre of mass
stays at the centre of the cube. Pips are spherical-cap dimples (tone on tone),
all with the same depth/radius ratio T, chosen so the rim never overhangs more
than ~39 degrees from vertical (no supports on side faces).

Print orientation: the 6 face is on the bed, the 1 face is on top.
Run:  EDGE=15 python3 build_p7_dice.py
"""
import sys, itertools, math
import numpy as np
import trimesh
import manifold3d as m3d
from manifold3d import Manifold

import os
EDGE = float(os.environ.get('EDGE', '15.0'))   # 3 dice = one 45 mm module
H = EDGE / 2.0
BEVEL = 0.6          # house bevel
T = 0.35             # pip depth / pip opening radius  (rim overhang 38.6 deg)
A1 = 2.9 * EDGE / 15.0   # opening radius of the 1-dimple (mm)
G = 3.9 * EDGE / 15.0    # pip grid pitch (mm)
SEG = 128


def a_of(n):                       # opening radius of one pip on face n
    return A1 * n ** (-1.0 / 3.0)


def cap_geom(a):
    d = T * a
    R = (a * a + d * d) / (2 * d)
    return d, R


def cap_volume(a):
    d, _ = cap_geom(a)
    return math.pi * d * (3 * a * a + d * d) / 6.0


def pip_layout(n):                 # (u, v) offsets on a face, mm
    g = G
    return {
        1: [(0, 0)],
        2: [(-g, -g), (g, g)],
        3: [(-g, -g), (0, 0), (g, g)],
        4: [(-g, -g), (-g, g), (g, -g), (g, g)],
        5: [(-g, -g), (-g, g), (g, -g), (g, g), (0, 0)],
        6: [(-g, -g), (-g, 0), (-g, g), (g, -g), (g, 0), (g, g)],
    }[n]


# face number -> (outward normal, u axis, v axis) with u x v = normal.
# +z=1 +x=2 +y=3 (counter-clockwise round a corner, Western / right-handed), opposites sum to 7.
FACES = {
    1: ((0, 0, 1), (1, 0, 0), (0, 1, 0)),
    2: ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    3: ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
    6: ((0, 0, -1), (0, 1, 0), (1, 0, 0)),
    5: ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
    4: ((0, -1, 0), (1, 0, 0), (0, 0, 1)),
}


def chamfered_cube():
    h, c = H, BEVEL
    pts = set()
    for s in itertools.product((-1, 1), repeat=3):
        for k in range(3):
            p = [s[0] * (h - c), s[1] * (h - c), s[2] * (h - c)]
            p[k] = s[k] * h
            pts.add(tuple(p))
    hull = trimesh.convex.convex_hull(np.array(sorted(pts)))
    mesh = m3d.Mesh(vert_properties=np.array(hull.vertices, dtype=np.float32),
                    tri_verts=np.array(hull.faces, dtype=np.uint32))
    return Manifold(mesh)


def build_die():
    die = chamfered_cube()
    cutters = []
    for n, (nrm, u, v) in FACES.items():
        a = a_of(n)
        d, R = cap_geom(a)
        nrm, u, v = map(np.array, (nrm, u, v))
        for (pu, pv) in pip_layout(n):
            c = nrm * (H + R - d) + u * pu + v * pv
            s = Manifold.sphere(R, SEG).translate(tuple(c))
            cutters.append(s)
    cut = Manifold.batch_boolean(cutters, m3d.OpType.Add)
    die = die - cut
    m = die.to_mesh()
    tm = trimesh.Trimesh(np.array(m.vert_properties[:, :3], dtype=float),
                         np.array(m.tri_verts, dtype=np.int64), process=True)
    # print orientation: 6 face (-z) sits on the bed
    tm.apply_translation([0, 0, H])
    return tm


if __name__ == "__main__":
    die = build_die()
    print("watertight", die.is_watertight, "volume mm3", round(die.volume, 2),
          "tris", len(die.faces))
    die.export("P7_die_single.stl")
    print("saved P7_die_single.stl")
