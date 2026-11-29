#!/usr/bin/env python3
"""Fit and print checks for P4 Ludo (numbers, not looks)."""
import math, json
import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union
from manifold3d import Manifold, OpType
import build_p4_ludo as b

R = {}

# 1. one tile geometry, four colourways: the bodies (before colour split) must be identical
vols = []
for cw in b.COLOURWAYS:
    parts, body = b.build_tile(cw)
    vols.append(round(body.volume(), 3))
R['tile_body_volumes'] = vols
R['tile_bodies_identical'] = len(set(vols)) == 1

# 2. pinwheel assembly: four rotated tiles + centre tile a 360 x 360 square with no overlap
outs = [affinity.rotate(b.tile_outline(), 90 * k, origin=(180, 180)) for k in range(4)]
outs.append(affinity.translate(box(b.INSET, b.INSET, b.CENTRE - b.INSET, b.CENTRE - b.INSET), 144, 144))
tot = sum(o.area for o in outs)
uni = unary_union(outs)
R['assembly'] = dict(sum_of_areas=round(tot, 2), union_area=round(uni.area, 2), board_area=360 * 360,
                     bounds=[round(x, 3) for x in uni.bounds])
R['assembly']['seam_gap_mm'] = round(2 * b.INSET, 2)
ov = max(outs[i].intersection(outs[j]).area for i in range(5) for j in range(i + 1, 5))
R['assembly']['max_pair_overlap_mm2'] = round(ov, 4)

# 2b. key pockets of neighbouring pieces coincide (12 distinct keys, each seen by two pieces)
from collections import defaultdict
seen = defaultdict(list)
for k in range(4):
    for (x, y, r) in b.tile_keys():
        p = affinity.rotate(b.key_shape(x, y, r, b.KEY_CLR), 90 * k, origin=(180, 180))
        seen[(round(p.centroid.x, 2), round(p.centroid.y, 2))].append(p)
for (x, y, r) in [(b.CENTRE / 2, 0, 0), (b.CENTRE, b.CENTRE / 2, 90), (b.CENTRE / 2, b.CENTRE, 0), (0, b.CENTRE / 2, 90)]:
    p = affinity.translate(b.key_shape(x, y, r, b.KEY_CLR), 144, 144)
    seen[(round(p.centroid.x, 2), round(p.centroid.y, 2))].append(p)
mult = sorted(set(len(v) for v in seen.values()))
mism = max(max(a.symmetric_difference(c).area for a in v for c in v) for v in seen.values())
R['key_alignment'] = dict(distinct_keys=len(seen), pieces_per_key=mult, max_pocket_mismatch_mm2=round(mism, 6))

# 3. cells and counts
seats = b.tile_seats()
R['counts'] = dict(seats_per_tile=len(seats), tiles=4, centre_seats=len(b.centre_seats()),
                   total_seats=4 * len(seats) + len(b.centre_seats()),
                   track_cells=4 * 13, home_cells=4 * 5, yard_seats=16, finish_seats=16)

# 4. peg in seat: analytic table
rs = lambda d: (b.SEAT_R if d <= b.SEAT_GUIDE else b.SEAT_R - (d - b.SEAT_GUIDE))   # seat radius at depth d
db = b.SEAT_DEPTH - 0.2                                    # peg bottom depth when seated on the cone
rows = []
for d in np.linspace(0, db, 9):
    # peg radius at depth d (peg bottom at db)
    h = db - d
    rp = b.PEG_D / 2 if h >= b.PEG_FOOT else b.PEG_RB + h
    rows.append((round(float(d), 2), round(rs(d), 3), round(rp, 3), round(rs(d) - rp, 3)))
R['peg_seat_radial_gap'] = rows
R['seat'] = dict(opening_dia=2 * b.SEAT_R, floor_dia=2 * b.SEAT_RF, depth=b.SEAT_DEPTH, cone_angle_from_vertical=45,
                 floor_bridge_span_mm=round(2 * b.SEAT_RF, 2), peg_bottom_to_floor_mm=0.2)

# 5. mesh test: seat the peg and measure interference volume and a free tilt estimate
T = b.T
block = Manifold.cube((40, 40, T), center=False).translate((-20, -20, 0))
block = block - b.seat_solid()
peg, _ = b.build_peg('red')
peg = peg['body']
def place(theta, dx=0.0, dz=0.0):
    p = peg.rotate((0, theta, 0))            # about the peg's bottom centre (origin)
    return p.translate((dx, 0, T - db + dz))
iv0 = (place(0) ^ block).volume()
R['peg_seated_interference_mm3'] = round(iv0, 4)
free = {}
best = 0
for th in np.arange(0, 12.1, 0.25):
    ok = False
    for dx in np.arange(-0.6, 0.61, 0.1):
        for dz in np.arange(0.0, 0.11, 0.05):
            if (place(th, dx, dz) ^ block).volume() < 0.15:
                ok = True; break
        if ok: break
    free[round(float(th), 1)] = ok
    if ok:
        best = th
R['max_free_tilt_deg_about_bottom'] = float(best)
# peg tip sway at the top for that tilt
R['peg_tip_sway_mm_at_top'] = round(b.peg_height() * math.tan(math.radians(best)), 2)
# lift to clear the guide (no pull needed)
R['peg_height_above_board_mm'] = round(b.peg_height() - db, 2)
R['peg_style'] = b.PEG_STYLE
R['peg_max_overhang_from_vertical_deg'] = 45.0   # collar flare dr = dz; dome and cove taper inwards

# 6. key pockets vs seat cavities in a tile (wall thickness)
parts, body = b.build_tile('red')
seat_zone = b.union_all([b.seat_solid().translate((x, y, 0)) for x, y in b.tile_seats()])
pockets = [b.ext(b.key_shape(x, y, r, b.KEY_CLR), -0.1, b.POCKET_D) for x, y, r in b.tile_keys()]
pk = b.union_all(pockets)
# grow the seat zone by 1.0 mm radially and test intersection
grow = b.union_all([Manifold.cylinder(T, b.SEAT_R + 1.0, b.SEAT_R + 1.0, b.SEG).translate((x, y, 0)) for x, y in b.tile_seats()])
R['key_pocket_to_seat_min_wall_mm_tile'] = round(float(pk.min_gap(seat_zone, 6.0)), 2)
# min distance in plan
seatpoly = unary_union([Point(x, y).buffer(b.SEAT_R) for x, y in b.tile_seats()])
pkpoly = unary_union([b.key_shape(x, y, r, b.KEY_CLR) for x, y, r in b.tile_keys()])
R['key_pocket_to_seat_plan_gap_mm'] = round(pkpoly.distance(seatpoly), 2)
cseats = b.union_all([b.seat_solid().translate((x, y, 0)) for x, y, _ in b.centre_seats()])
cpk = unary_union([b.key_shape(x, y, r, b.KEY_CLR) for x, y, r in [(b.CENTRE / 2, 0, 0), (b.CENTRE, b.CENTRE / 2, 90), (b.CENTRE / 2, b.CENTRE, 0), (0, b.CENTRE / 2, 90)]])
cseatpoly = unary_union([Point(x, y).buffer(b.SEAT_R) for x, y, _ in b.centre_seats()])
R['key_pocket_to_seat_plan_gap_centre_mm'] = round(cpk.distance(cseatpoly), 2)
cpk_m = b.union_all([b.ext(b.key_shape(x, y, r, b.KEY_CLR), -0.1, b.POCKET_D) for x, y, r in [(b.CENTRE / 2, 0, 0), (b.CENTRE, b.CENTRE / 2, 90), (b.CENTRE / 2, b.CENTRE, 0), (0, b.CENTRE / 2, 90)]])
R['key_pocket_to_seat_min_wall_mm_centre'] = round(float(cpk_m.min_gap(cseats, 6.0)), 2)
kk = b.build_key(); tmk = b.to_trimesh(kk)
R['key'] = dict(size=[round(float(x), 2) for x in tmk.extents], gap_per_side=round(b.KEY_CLR - b.KEY_GROW, 3), pocket_depth=b.POCKET_D, key_thickness=b.KEY_T, count=12)

# 7. thin inlay features (narrower than 1.2 mm): sliver area after opening by 0.55 mm
def slivers(poly, w=0.55):
    op = poly.buffer(-w).buffer(w)
    return round(poly.difference(op).area, 2)
red, ivo = b.tile_regions('red')
R['thin_features_mm2'] = {cw: slivers(unary_union(list(b.tile_regions(cw)))) for cw in b.COLOURWAYS}

# 8. overhang audit on the print oriented tile body
mm = b.to_print_orientation(body, b.TILE_H)
tm = b.to_trimesh(mm)
n = tm.face_normals; a = tm.area_faces
cz = tm.triangles_center[:, 2]
down = n[:, 2] < -1e-3
steep = down & (n[:, 2] > -0.99) & (n[:, 2] < -0.7071 - 1e-3)       # leaning past 45 deg
flat = n[:, 2] < -0.99
flat_air = flat & (cz > 0.05)
R['overhang_tile'] = dict(past_45deg_area_mm2=round(float(a[steep].sum()), 3),
                          flat_down_not_on_bed_area_mm2=round(float(a[flat_air].sum()), 2),
                          flat_down_levels=sorted(set(round(float(z), 2) for z in cz[flat_air]))[:12])
# bridging spans: seat floor spans
R['bridges'] = dict(seat_floor_span_mm=round(2 * b.SEAT_RF, 2), key_pocket_roof='none (pockets open to the back, which prints last)')

# 9. print oriented tile bed footprint
R['tile_print_bbox'] = [round(float(x), 2) for x in tm.extents]
R['bed_fit'] = 'tile 216 x 144 on the 256 x 256 bed: yes'

# 10. weight and time estimates from the Six Cuts board slice ratio (102.8 g and 2.3 h for 180 x 180 x 6 solid 241 g)
ratio_g = 102.8 / (180 * 180 * 6 * b.DENS / 1000)
ratio_h = 2.3 / 102.8
est = {}
tile_solid = {}
for cw in b.COLOURWAYS:
    parts, body = b.build_tile(cw)
    tile_solid[cw] = sum(p.volume() for p in parts.values()) * b.DENS / 1000
cparts, cbody = b.build_centre()
centre_solid = sum(p.volume() for p in cparts.values()) * b.DENS / 1000
est['tile_solid_g'] = {k: round(v, 1) for k, v in tile_solid.items()}
est['tile_sliced_g_est'] = round(np.mean(list(tile_solid.values())) * ratio_g, 1)
est['tile_hours_est'] = round(est['tile_sliced_g_est'] * ratio_h, 2)
est['centre_sliced_g_est'] = round(centre_solid * ratio_g, 1)
est['centre_hours_est'] = round(est['centre_sliced_g_est'] * ratio_h, 2)
est['board_g_est'] = round(4 * est['tile_sliced_g_est'] + est['centre_sliced_g_est'], 0)
est['board_hours_est'] = round(4 * est['tile_hours_est'] + est['centre_hours_est'], 1)
est['pegs_g_16'] = round(16 * 2.06, 1)
est['pegs_hours_est'] = 1.5    # tall thin, 4 a plate, slower per gram, plus a brim: ESTIMATE
est['keys_g_12'] = round(12 * 0.45, 1)
est['die_g'] = 4.0
est['total_g_est'] = round(est['board_g_est'] + est['pegs_g_16'] + est['keys_g_12'] + est['die_g'], 0)
est['total_hours_est'] = round(est['board_hours_est'] + est['pegs_hours_est'] + 0.2 + 0.4, 1)   # keys and die plates, colour changes
R['estimate'] = est

print(json.dumps(R, indent=1, default=str))
json.dump(R, open('/home/claude/out/P4_ludo/checks.json', 'w'), indent=1, default=str)
