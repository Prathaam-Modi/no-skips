"""Studio renders of the P7 All Six dice (Blender, Cycles CPU). 1 Blender unit = 1 cm."""
import sys, math, numpy as np, trimesh, bpy
sys.path.insert(0, ".")
import build_p7_dice as B

BONE = (0.80, 0.76, 0.67, 1)
RED = (0.55, 0.045, 0.04, 1)
NIGHT = (0.028, 0.028, 0.030, 1)
FLOOR = (0.90, 0.875, 0.83, 1)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = int(__import__('os').environ.get('SAMPLES','64'))
    s.cycles.use_denoising = True
    s.render.resolution_x, s.render.resolution_y = int(__import__('os').environ.get('RX','1600')), int(__import__('os').environ.get('RY','1000'))
    s.render.image_settings.file_format = "PNG"
    s.view_settings.exposure = float(__import__("os").environ.get("EXPO","-0.25"))
    s.view_settings.view_transform = "Filmic" if "Filmic" in [v.identifier for v in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items] else "AgX"
    w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.93, 0.91, 0.87, 1); bg.inputs[1].default_value = float(__import__("os").environ.get("WORLD","0.36"))


def mat(name, col, rough=0.55):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = col
    p.inputs["Roughness"].default_value = rough
    for k in ("Specular IOR Level", "Specular"):
        if k in p.inputs: p.inputs[k].default_value = 0.35
    return m


def add_mesh(tm, material, name="die"):
    me = bpy.data.meshes.new(name)
    me.from_pydata((tm.vertices * 0.1).tolist(), [], tm.faces.tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(material)
    return ob


def die_with_face_up(base, n, yaw_deg=0.0):
    """base die has 1 up; rotate so face n is up, centred on the origin, resting on z=0."""
    nrm = np.array(B.FACES[n][0], float)
    T = trimesh.geometry.align_vectors(nrm, [0, 0, 1])
    d = base.copy()
    d.apply_translation([0, 0, -B.H])
    d.apply_transform(T)
    Rz = trimesh.transformations.rotation_matrix(math.radians(yaw_deg), [0, 0, 1])
    d.apply_transform(Rz)
    d.apply_translation([0, 0, B.H])
    return d


def place(d, x, y, z=0.0):
    d = d.copy(); d.apply_translation([x, y, z]); return d


def stage(cam_loc, look_at, lens=85, floor_size=60):
    bpy.ops.mesh.primitive_plane_add(size=floor_size, location=(0, 0, 0))
    fl = bpy.context.active_object
    fl.data.materials.append(mat("floor", FLOOR, 0.9))
    # key: large soft area light, upper left; fill: weak, right; rim from behind
    def area(loc, energy, size, target=(0, 0, 0)):
        bpy.ops.object.light_add(type="AREA", location=loc)
        L = bpy.context.active_object
        L.data.energy = energy; L.data.size = size
        d = (np.array(target) - np.array(loc))
        L.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), -d[2]) , 0, math.atan2(d[1], d[0]) - math.pi / 2)
        L.rotation_euler = bpy.context.active_object.rotation_euler
        # point at target
        c = bpy.data.objects.new("t", None); c.location = target; bpy.context.collection.objects.link(c)
        tc = L.constraints.new("TRACK_TO"); tc.target = c; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
    area((-22, -8, 11), 1500, 7)
    area((16, -10, 8), 140, 14)
    area((2, 18, 10), 260, 10)
    bpy.ops.object.camera_add(location=cam_loc)
    cam = bpy.context.active_object
    cam.data.lens = lens
    cam.data.sensor_width = 36
    t = bpy.data.objects.new("look", None); t.location = look_at; bpy.context.collection.objects.link(t)
    tc = cam.constraints.new("TRACK_TO"); tc.target = t; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
    bpy.context.scene.camera = cam


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def run(kind):
    reset()
    base = B.build_die()
    ivory, red, night = mat("bone", BONE, 0.6), mat("red", RED, 0.55), mat("night", NIGHT, 0.6)
    if kind == "faces":          # six dice, face 1..6 up, 3 x 2 on the 45 mm grid (15 mm dice)
        k = 0
        for r in range(2):
            for c in range(3):
                n = k + 1; k += 1
                d = die_with_face_up(base, n, yaw_deg=0)
                add_mesh(place(d, (c - 1) * 16.5, (0.5 - r) * 16.5), ivory if n != 1 else red, f"d{n}")
        stage((0, -11, 15), (0, 0, 0.5), lens=95)
        render("/home/claude/dice/render_faces.png")
    elif kind == "hero":         # casual scatter, 5 bone + 1 red
        pos = [(-24, 6, 1, 20), (-7, 14, 3, 75), (10, 4, 6, 40), (-14, -9, 2, 10), (5, -13, 5, 62), (24, -6, 4, 28)]
        for i, (x, y, n, yaw) in enumerate(pos):
            d = die_with_face_up(base, n, yaw)
            add_mesh(place(d, x * 1.6, y * 1.6), red if i == 2 else ivory, f"d{i}")
        stage((-4, -20, 17), (0, 0.3, 0.5), lens=85)
        render("/home/claude/dice/render_hero.png")
    elif kind == "night":
        pos = [(-24, 6, 1, 20), (-7, 14, 3, 75), (10, 4, 6, 40), (-14, -9, 2, 10), (5, -13, 5, 62), (24, -6, 4, 28)]
        for i, (x, y, n, yaw) in enumerate(pos):
            d = die_with_face_up(base, n, yaw)
            add_mesh(place(d, x * 1.6, y * 1.6), red if i == 2 else night, f"d{i}")
        stage((-4, -20, 17), (0, 0.3, 0.5), lens=85)
        render("/home/claude/dice/render_night.png")
    elif kind == "corner":       # one die, 1-2-3 visible, close
        d = die_with_face_up(base, 1, 35)
        add_mesh(place(d, 0, 0), ivory, "d")
        stage((-4.2, -7, 6.5), (0, 0, 0.7), lens=100, floor_size=40)
        render("/home/claude/dice/render_corner.png")


if __name__ == "__main__":
    run(sys.argv[1])
