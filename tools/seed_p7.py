"""Seed the P7 All Six dice projects and queue them for slicing (30 Nov 2026).
Slots: 1 black, 2 red, 3 ivory. The die prints 6 face down on the textured PEI; the visible faces are textured.

Dice are ALWAYS 100% zig-zag: a die with sparse infill is an unbalanced die, which defeats the whole product.
No brim (checked 30 Nov): first layer 150.5 mm2, aspect 1.00, against the P4 peg at 49.2 mm2 and aspect 1.93
which does need one. The bed face is a playing face, so a brim scar there would cost more than it buys.

Plates:
  P7_test_3colour  one ivory, one black and one red die on ONE plate (owner asked for it). Three filaments on one
                   plate means a tool change on every layer, so watch the purge figure in SLICED.json.
  P7_bone_x1 / P7_night_x1 / P7_red_x1   the same three dice as single colour plates, zero purge.
  P7_bone_x1_020 / _016                  layer height comparison against the 0.12 mm die above.
  P7_bone_x5                             production: five ivory dice, plus P7_red_x1 makes a set of six.
Run from the repo root: python3 tools/seed_p7.py [only]   (only = substring of a project name)."""
import os, sys, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "orders", "print-repo", "tools"))
import bambu3mf as b

S = os.path.join(ROOT, "print-files", "stl", "P7_dice")
A = os.path.join(ROOT, "print-files", "a1_ready")
DIE = os.path.join(S, "P7_die.stl")
SOLID = {"sparse_infill_density": "100%", "sparse_infill_pattern": "zig-zag", "wall_loops": "3"}
SLOT = {"night": 1, "red": 2, "bone": 3}

queue = []
ONLY = sys.argv[1] if len(sys.argv) > 1 else None


def seed(fname, objs, layer="0.12"):
    if ONLY and ONLY not in fname:
        return
    d = os.path.join(A, "P7_dice")
    os.makedirs(d, exist_ok=True)
    b.seed(os.path.join(d, fname), objs, layer, dict(SOLID))
    queue.append({"project": f"P7_dice/{fname}", "layer": layer, "over": dict(SOLID)})


def die(colour, i=1):
    """One die as its own object, assigned to that colour's AMS slot."""
    return dict(name=f"P7 die {colour} {i}", parts=[(DIE, SLOT[colour], f"die_{colour}")], settings=dict(SOLID))


b.GAP = 6.0
# the plate the owner asked for: one die of each colour, side by side
seed("P7_test_3colour.3mf", [die("bone"), die("night"), die("red")])
# the same three dice without any filament change
seed("P7_bone_x1.3mf", [die("bone")])
seed("P7_night_x1.3mf", [die("night")])
seed("P7_red_x1.3mf", [die("red")])
# layer height comparison, ivory
seed("P7_bone_x1_020.3mf", [die("bone")], layer="0.20")
seed("P7_bone_x1_016.3mf", [die("bone")], layer="0.16")
# production: five ivory dice (with P7_red_x1 that is one set of six)
seed("P7_bone_x5.3mf", [die("bone", i) for i in range(1, 6)])

json.dump({"jobs": queue}, open(os.path.join(A, "SLICE_QUEUE.json"), "w"), indent=1)
print("ok", len(queue), "jobs")
for q in queue:
    print("  ", q["project"], q["layer"])
