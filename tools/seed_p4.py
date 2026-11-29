"""Seed the P4 Ludo projects (four board tiles, centre piece, keys, pegs, fit coupons) and queue only them for slicing (30 Nov 2026).
Slots: 1 black, 2 red, 3 ivory. Tiles and centre print face down on the textured PEI plate, colour inlay in the first 1.2 mm.
Run from the repo root: python3 tools/seed_p4.py [only]  (only = substring of a project name to seed just that one)."""
import os, sys, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "orders", "print-repo", "tools"))
import bambu3mf as b
S = os.path.join(ROOT, "print-files", "stl", "P4_ludo"); A = os.path.join(ROOT, "print-files", "a1_ready")
t = lambda f: os.path.join(S, f)
ST = {"sparse_infill_density": "15%", "wall_loops": "3"}
SOLID = {"sparse_infill_density": "100%", "sparse_infill_pattern": "zig-zag", "wall_loops": "3"}
BRIM = {"brim_type": "outer_only", "brim_width": "3", "brim_object_gap": "0.1"}
queue = []
ONLY = sys.argv[1] if len(sys.argv) > 1 else None
def seed(fname, objs, over, layer="0.20", proj=None):
    if ONLY and ONLY not in fname: return
    d = os.path.join(A, "P4_ludo"); os.makedirs(d, exist_ok=True)
    b.seed(os.path.join(d, fname), objs, layer, dict(proj or {}))
    queue.append({"project": f"P4_ludo/{fname}", "layer": layer, "over": dict(over)})
SLOT = {"BLACK": 1, "RED": 2, "IVORY": 3}
def parts(prefix, cols, tag):
    return [(t(f"{prefix}_{c}.stl"), SLOT[c], f"{tag}_{c.lower()}") for c in cols if os.path.exists(t(f"{prefix}_{c}.stl"))]
b.GAP = 2.0   # a 216 x 144 tile fills most of the bed, keep the jump small
for cw in ("red", "bone", "night", "tri"):
    seed(f"P4_tile_{cw}.3mf", [dict(name=f"P4 tile {cw}", parts=parts(f"P4_tile_{cw}", ("BLACK", "RED", "IVORY"), f"tile_{cw}"), settings=ST)], ST)
seed("P4_centre.3mf", [dict(name="P4 centre", parts=parts("P4_centre", ("BLACK", "RED", "IVORY"), "centre"), settings=ST)], ST)
b.GAP = 6.0
seed("P4_keys_x12.3mf", [dict(name=f"P4 key {i}", parts=[(t("P4_key_IVORY.stl"), 3, "key")], settings=ST) for i in range(1, 13)], ST)
# pegs: solid, 0.12 mm layers, small brim against lifting (13 mm tall-ish cylinders)
for cw in ("red", "bone", "night", "tri"):
    cols = ("BLACK", "RED", "IVORY") if cw == "tri" else ({"red": ("RED",), "bone": ("IVORY",), "night": ("BLACK",)}[cw])
    objs = []
    for i in range(1, 5):
        objs.append(dict(name=f"P4 peg {cw} {i}", parts=parts(f"P4_peg_{cw}", cols, f"peg_{cw}"), settings=dict(SOLID)))
    seed(f"P4_pegs_{cw}_x4.3mf", objs, dict(SOLID, **BRIM), layer="0.12", proj=BRIM)
# fit coupons: print before the first board
seed("P4_coupon_seat.3mf", [dict(name="P4 seat coupon", parts=[(t("P4_coupon_seat_BLACK.stl"), 1, "seat_coupon")], settings=ST)], ST)
seed("P4_coupon_joint.3mf", [dict(name="P4 joint left", parts=[(t("P4_coupon_joint_left_BLACK.stl"), 1, "joint_left")], settings=ST),
                             dict(name="P4 joint right", parts=[(t("P4_coupon_joint_right_BLACK.stl"), 1, "joint_right")], settings=ST),
                             dict(name="P4 joint key", parts=[(t("P4_key_IVORY.stl"), 3, "key")], settings=ST)], ST)
json.dump({"jobs": queue}, open(os.path.join(A, "SLICE_QUEUE.json"), "w"), indent=1)
print("ok", len(queue), "jobs")
