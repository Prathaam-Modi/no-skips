#!/usr/bin/env python3
"""Painter's algorithm renders of the P4 Ludo board with pegs, and a peg line up."""
import sys, math
import numpy as np
import trimesh
from PIL import Image, ImageDraw
import build_p4_ludo as b

COL = {'black': (38, 36, 33), 'ivory': (233, 225, 207), 'red': (196, 55, 44)}


def look_at(eye, target, up=(0, 0, 1)):
    f = np.array(target, float) - np.array(eye, float); f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return r, u, f


def render(items, eye, target, size=(1800, 1300), fov=32, bg=(216, 210, 196), light=(-0.45, -0.55, 0.75), ss=2):
    """items: (mesh, colour, layer). Layers drawn in order, depth sorted inside each layer."""
    W, H = size[0] * ss, size[1] * ss
    img = Image.new('RGB', (W, H), bg)
    dr = ImageDraw.Draw(img)
    r, u, f = look_at(eye, target)
    eye = np.array(eye, float)
    L = np.array(light, float); L /= np.linalg.norm(L)
    focal = (H / 2) / math.tan(math.radians(fov / 2))
    bylayer = {}
    for tm, colr, layer in items:
        if layer < 2:
            v0, f0 = trimesh.remesh.subdivide_to_size(np.asarray(tm.vertices), np.asarray(tm.faces), max_edge=5.0)
            tm = trimesh.Trimesh(v0, f0, process=False)
        v = np.asarray(tm.vertices); fc = np.asarray(tm.faces)
        n = np.asarray(tm.face_normals)
        tri = v[fc]
        cen = tri.mean(axis=1)
        front = (n * (cen - eye)).sum(axis=1) < 0
        rel = tri - eye
        x = rel @ r; y = rel @ u; z = rel @ f
        ok = (z > 1).all(axis=1) & front
        sx = W / 2 + focal * x / z; sy = H / 2 - focal * y / z
        depth = z.mean(axis=1)
        lam = np.clip(n @ L, 0, 1) * 0.62 + 0.38
        lst = bylayer.setdefault(layer, [])
        for i in np.nonzero(ok)[0]:
            c = tuple(int(min(255, ch * lam[i])) for ch in colr)
            lst.append((depth[i], [(sx[i, 0], sy[i, 0]), (sx[i, 1], sy[i, 1]), (sx[i, 2], sy[i, 2])], c))
    for layer in sorted(bylayer):
        lst = bylayer[layer]
        lst.sort(key=lambda t: -t[0])
        for _, p, c in lst:
            dr.polygon(p, fill=c)
    img = img.resize(size, Image.LANCZOS)
    return img


def tm_of(m, rot=0.0, shift=(0, 0, 0), about=(180, 180)):
    t = b.to_trimesh(m).copy()
    if rot:
        M = trimesh.transformations.rotation_matrix(math.radians(rot), [0, 0, 1], [about[0], about[1], 0])
        t.apply_transform(M)
    t.apply_translation(shift)
    return t


def peg_items(cw, x, y, ang, zbase):
    parts, s = b.build_peg(cw)
    out = []
    def put(m, c):
        t = b.to_trimesh(m).copy()
        t.apply_transform(trimesh.transformations.rotation_matrix(math.radians(ang), [0, 0, 1], [0, 0, 0]))
        t.apply_translation((x, y, zbase))
        out.append((t, c, 2))
    if cw == 'tri':
        put(parts['black'], COL['black']); put(parts['ivory'], COL['ivory']); put(parts['red'], COL['red'])
    else:
        put(parts['body'], {'red': COL['red'], 'bone': COL['ivory'], 'night': COL['black']}[cw])
    return out


def board_items():
    items = []
    for k, cw in enumerate(b.COLOURWAYS):
        parts, _ = b.build_tile(cw)
        for name, m in parts.items():
            items.append((tm_of(m, 90 * k), COL[{'base': 'black', 'ivory': 'ivory', 'red': 'red'}[name]], 0 if name == 'base' else 1))
    parts, _ = b.build_centre()
    for name, m in parts.items():
        items.append((tm_of(m, 0, (144, 144, 0)), COL[{'base': 'black', 'ivory': 'ivory', 'red': 'red'}[name]], 0 if name == 'base' else 1))
    return items


def rot_pt(x, y, k):
    a = math.radians(90 * k)
    dx, dy = x - 180, y - 180
    return 180 + dx * math.cos(a) - dy * math.sin(a), 180 + dx * math.sin(a) + dy * math.cos(a)


def main(out_dir):
    zb = b.T - (b.SEAT_DEPTH - 0.2)
    items = board_items()
    # yard pegs: 4 each, standing in their seats; a few on the track
    for k, cw in enumerate(b.COLOURWAYS):
        for dx in (-17, 17):
            for dy in (-17, 17):
                x, y = rot_pt(72 + dx, 72 + dy, k)
                items += peg_items(cw, x, y, -35, zb)
    # some track pegs: one of each colour on arm cells, and a red one on its runway
    extra = [('red', (7.5 * 24, 3.5 * 24), 0), ('bone', (6.5 * 24, 2.5 * 24), 1), ('night', (8.5 * 24, 4.5 * 24), 2), ('tri', (6.5 * 24, 4.5 * 24), 3)]
    for cw, (x0, y0), k in extra:
        x, y = rot_pt(x0, y0, k)
        items += peg_items(cw, x, y, -35, zb)
    img = render(items, eye=(470, -300, 380), target=(180, 178, 6), size=(1800, 1250), fov=27)
    img.save(f'{out_dir}/P4_board_3d.png')
    # peg line up
    items = []
    for i, cw in enumerate(('red', 'bone', 'night', 'tri')):
        items += peg_items(cw, i * 22, 0, -30, 0)
    img = render(items, eye=(33, -150, 52), target=(33, 0, 15), size=(1600, 900), fov=22)
    img.save(f'{out_dir}/P4_pegs.png')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '/home/claude/out/P4_ludo')
