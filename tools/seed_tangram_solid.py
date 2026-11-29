"""Reseed the P2 tangram PIECE and RED plates solid (100% zig-zag, 3 walls) with a 5 mm outer brim, and queue them (29 Nov 2026, owner: sparse fill can be 100%).
The infill must be set per object in the project: a queue override on its own is ignored when the object already carries its own infill. Frames stay at 20% (tools/seed_tangram_corners.py).
Slots: 1 black, 2 red, 3 ivory. Run from the repo root."""
import os, sys, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "orders", "print-repo", "tools"))
import bambu3mf as b
S = os.path.join(ROOT, "print-files", "stl", "P2_tangram"); A = os.path.join(ROOT, "print-files", "a1_ready", "P2_tangram")
t = lambda f: os.path.join(S, f)
SOLID = {"sparse_infill_density": "100%", "sparse_infill_pattern": "zig-zag", "wall_loops": "3"}
BRIM = {"brim_type": "outer_only", "brim_width": "5", "brim_object_gap": "0.1"}
pieces = [("large_a", "P2_1_large_a_IVORY.stl"), ("large_b", "P2_2_large_b_IVORY.stl"), ("medium", "P2_3_medium_IVORY.stl"),
          ("small_a", "P2_4_small_a_IVORY.stl"), ("square", "P2_5_square_IVORY.stl"), ("small_b", "P2_7_small_b_IVORY.stl")]
jobs = []
def seed(fname, objs):
    b.seed(os.path.join(A, fname), objs, "0.20", dict(BRIM))
    jobs.append({"project": f"P2_tangram/{fname}", "layer": "0.20", "over": dict(SOLID, **BRIM)})
seed("P2_pieces_ivory.3mf", [dict(name=f"P2 {n}", parts=[(t(f), 3, n)], settings=dict(SOLID)) for n, f in pieces])
seed("P2_pieces_black.3mf", [dict(name=f"P2 {n} black", parts=[(t(f), 1, n)], settings=dict(SOLID)) for n, f in pieces])
seed("P2_piece_red.3mf", [dict(name="P2 para red", parts=[(t("P2_6_para_RED.stl"), 2, "para")], settings=dict(SOLID))])
seed("P2_piece_red_x2.3mf", [dict(name=f"P2 para red {i}", parts=[(t("P2_6_para_RED.stl"), 2, "para")], settings=dict(SOLID)) for i in (1, 2)])
json.dump({"jobs": jobs}, open(os.path.join(ROOT, "print-files", "a1_ready", "SLICE_QUEUE.json"), "w"), indent=1)
print("ok", len(jobs), "jobs")
