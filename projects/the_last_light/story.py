"""The Last Light - Blender story Short (9:16, 24 fps).

Run:  blender -b --factory-startup -P story.py -- out build|preview|final [--quality draft|cinematic|realistic] [--resume]
Cast: the bundled faceless mannequin, recoloured per character (no ForgeGUI models needed).
Sets: a village square (0, 0) and a forest clearing around (58, 38), built from primitives.
"""
import bpy, sys, os, math, json
from mathutils import Vector

SKILL = os.environ.get("STORY_SKILL", os.path.expanduser("~/.claude/skills/blender-story-shorts"))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import kit, rig

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT, MODE = (argv + ["out", "build"])[:2]
UAL = os.path.join(SKILL, "assets", "animations", "UAL1_Standard.glb")
VO = json.load(open(os.path.join(HERE, "vo_timing.json")))
T = [ln["start"] for ln in VO] + [VO[-1]["end"] + 1.3]
kit.setup(end_t=T[-1], out_dir=os.path.join(HERE, OUT), mode=MODE, aspect="9:16", fps=24, quality="cinematic")
from kit import *   # noqa

# ------------------------------------------------------------------ cast
load_library(UAL)
USED = ["Idle_Loop", "Idle_Talking_Loop", "Walk_Loop", "Dance_Loop", "Interact", "Crouch_Idle_Loop",
        "Crouch_Fwd_Loop", "Idle_Torch_Loop"]
CAST = {   # name: (height m, main colour, joint colour)  linear RGB
    "Theo": (1.5, (0.75, 0.28, 0.04), (0.12, 0.06, 0.03)),
    "Rook": (1.6, (0.55, 0.04, 0.03), (0.06, 0.05, 0.05)),
    "Ivy":  (1.5, (0.07, 0.3, 0.07), (0.05, 0.06, 0.05)),
    "Max":  (1.5, (0.22, 0.06, 0.42), (0.05, 0.05, 0.07)),
    "Juno": (1.45, (0.7, 0.5, 0.05), (0.07, 0.06, 0.04)),
    "Pip":  (1.05, (0.78, 0.78, 0.75), (0.25, 0.3, 0.4)),
}
for n, (h, col, jcol) in CAST.items():
    add_character(n, UAL, h, USED)
    body = BODY[n]
    main = mat(n + "_Main", col, rough=0.55); joint = mat(n + "_Joint", jcol, rough=0.4)
    for slot in body.material_slots:
        slot.material = joint if slot.material and "Joint" in slot.material.name else main

# the story's device: a small flame over every head, plus the light it throws
LIT = mat("FlameLit", (1.0, 0.45, 0.08), emit=(1.0, 0.42, 0.08), strength=14)
DEAD = mat("FlameDead", (0.06, 0.06, 0.07), rough=0.8)
HEADLIGHT = {}
for n in CAST:
    m = marker(n, {"lit": LIT, "dark": DEAD})
    off = m["lit"].location.z
    ld = bpy.data.lights.new(f"Glow_{n}", 'POINT'); ld.color = (1.0, 0.55, 0.22); ld.shadow_soft_size = 0.08; ld["step"] = True
    lo = bpy.data.objects.new(f"Glow_{n}", ld); sc.collection.objects.link(lo)
    c = lo.constraints.new('COPY_LOCATION'); c.target = ARM[n]; c.subtarget = rig.bone(ARM[n], "head")
    c.head_tail = 1.0; c.use_offset = True; lo.location = (0, 0, off)
    HEADLIGHT[n] = ld
    marker_state(n, 0, "dark")
    ld.energy = 0; ld.keyframe_insert("energy", frame=1)


def glow(n, t, energy):
    ld = HEADLIGHT[n]; ld.energy = energy; ld.keyframe_insert("energy", frame=F(t))


def light_up(n, t, energy=45):
    marker_state(n, t, "lit", pop=True); glow(n, t, energy)


def go_out(n, t0, t1):
    marker_flicker(n, t0, t1, "lit", "dark")
    tt, i = t0, 0
    while tt < t1:
        glow(n, tt, 45 if i % 2 else 8); tt += 0.12; i += 1
    glow(n, t1, 0)


# ------------------------------------------------------------------ world
SK = sky(time="blue_hour", sun_heading=200, haze=0.004)
moon_d = bpy.data.lights.new("Moon", 'SUN'); moon_d.energy = 1.4; moon_d.color = (0.55, 0.66, 1.0); moon_d.angle = math.radians(1.0)
moon = bpy.data.objects.new("Moon", moon_d); sc.collection.objects.link(moon)
moon.rotation_euler = (math.radians(55), 0, math.radians(215))
ground(dirt_material(), size=260, center=(30, 20), flat_spots=[(0, 0, 16), (56, 37, 12), (46, 26, 7)])
bpy.ops.mesh.primitive_cylinder_add(vertices=72, radius=13, depth=0.04, location=(0, 0, 0.02))
bpy.context.object.name = "Square"; bpy.context.object.data.materials.append(stone_material())

PLASTER = mat("Plaster", (0.42, 0.38, 0.33), rough=0.85)
ROOF = mat("Roof", (0.16, 0.05, 0.035), rough=0.7)
WOOD = mat("Wood", (0.07, 0.04, 0.02), rough=0.8)
GLASS = mat("Glass", (0.02, 0.025, 0.04), rough=0.1)


def house(x, y, rot_deg, w=6.0, d=5.0, h=4.6):
    r = math.radians(rot_deg)
    bpy.ops.mesh.primitive_cube_add(location=(x, y, h / 2)); b = bpy.context.object
    b.scale = (w / 2, d / 2, h / 2); b.rotation_euler.z = r; b.data.materials.append(PLASTER)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=max(w, d) * 0.78, depth=3.0, location=(x, y, h + 1.5))
    roof = bpy.context.object; roof.rotation_euler.z = r + math.radians(45); roof.scale = (1.0, d / w, 1.0)
    roof.data.materials.append(ROOF)
    fwdv = Vector((-math.sin(r), math.cos(r), 0)) * -1          # the side facing the square
    side = Vector((math.cos(r), math.sin(r), 0))
    front = Vector((x, y, 0)) + fwdv * (d / 2 + 0.02)
    bpy.ops.mesh.primitive_cube_add(location=front + Vector((0, 0, 1.05))); door = bpy.context.object
    door.scale = (0.55, 0.06, 1.05); door.rotation_euler.z = r; door.data.materials.append(WOOD)
    for s in (-1.8, 1.8):
        bpy.ops.mesh.primitive_cube_add(location=front + side * s + Vector((0, 0, 2.6))); win = bpy.context.object
        win.scale = (0.5, 0.06, 0.6); win.rotation_euler.z = r; win.data.materials.append(GLASS)


for ang in (15, 62, 108, 155, 205, 245):
    a = math.radians(ang)
    x, y = math.cos(a) * 15.5, math.sin(a) * 15.5
    house(x, y, math.degrees(math.atan2(y, x)) - 90 + 180)

# a tree = trunk + three cones, under one empty so it can be scattered
TRUNK = mat("Trunk", (0.05, 0.03, 0.018), rough=0.9)
NEEDLES = mat("Needles", (0.012, 0.045, 0.02), rough=0.75)
tree_root = bpy.data.objects.new("TreeRoot", None); sc.collection.objects.link(tree_root)
bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.22, depth=2.6, location=(0, 0, 1.3))
tr = bpy.context.object; tr.data.materials.append(TRUNK); tr.parent = tree_root
for z, rad, dep in ((2.4, 2.0, 2.8), (3.9, 1.5, 2.4), (5.2, 0.95, 2.0)):
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=rad, depth=dep, location=(0, 0, z))
    cn = bpy.context.object; cn.data.materials.append(NEEDLES); cn.parent = tree_root
    bpy.ops.object.shade_smooth()
tree_root.location = (95, 75, 0)
PATH = [(46, 26, 4.5), (50, 30, 4.0), (53, 33, 4.0), (56, 36.5, 4.5), (59, 39.5, 4.0), (61, 42.3, 3.5)]
scatter([tree_root], (60, 42), 30, 110, scale=(0.8, 1.6), avoid=PATH + [(0, 0, 25)], min_gap=2.6, seed=3)
scatter([tree_root], (20, 45), 22, 40, scale=(0.9, 1.7), avoid=[(0, 0, 25)], min_gap=3.0, seed=5)
fog = fog_volume((57, 38, 0), (46, 46, 2.6), density=0.0, color=(0.7, 0.78, 1.0))
fog_in = fog.data.materials[0].node_tree.nodes["Map Range"].inputs["To Min"]

# ------------------------------------------------------------------ shots
PS = {"Rook": (-1.8, 0.8), "Ivy": (1.6, 1.3), "Max": (-1.3, -1.8), "Juno": (2.0, -1.1), "Pip": (0.2, 2.2)}
THEO0 = (6.5, -6.5)
for n, p in PS.items():
    pose(n, T[0], p, face(p, (0, 0)))
    act(n, "Idle_Loop", T[0], offset=0.37 * len(n))
pose("Theo", T[0], THEO0, face(THEO0, (0, 0))); act("Theo", "Idle_Loop", T[0])

# 1  the village at blue hour, crane down; every flame dark
shot(T[0], T[1], (0, -36, 17), (0, -27, 7.5), (0, 0, 2.5), (0, 0, 1.3), lens=28, fstop=8, shake=0.004)

# 2  Rook lights his flame
act("Rook", "Interact", T[1] + 0.2, blend=0.25); act("Rook", "Idle_Loop", T[1] + 2.3, blend=0.35)
light_up("Rook", T[1] + 1.0)
r_yaw = face(PS["Rook"], (0, 0))
c2, _, _, _ = frame("Rook", T[1], T[2], PS["Rook"], r_yaw, size="medium_close", side=30, move="push", lead=0.1)
light_rig((PS["Rook"][0], PS["Rook"][1], 1.45), c2, t0=T[1], t1=T[2], key=60, rim=300, fill=15,
          key_color=(1.0, 0.6, 0.3), rim_color=(0.5, 0.65, 1.0))

# 3  everyone lights theirs at once (except Theo)
for i, n in enumerate(["Ivy", "Max", "Juno", "Pip"]):
    act(n, "Interact", T[2] + 0.15 + 0.35 * i, blend=0.25)
    light_up(n, T[2] + 0.85 + 0.35 * i)
shot(T[2], T[3], (9, -12, 6.5), (8, -10.5, 5.6), (0, 0, 1.0), (0, 0, 1.2), lens=30, fstop=5.6, shake=0.006)

# 4  they dance; orbit
for i, n in enumerate(PS):
    act(n, "Dance_Loop", T[3] + 0.08 * i, blend=0.3, offset=0.23 * i)
frame("Ivy", T[3], T[4], (0.2, 0, 0), 0, size="wide", side=0, angle="low", move="orbit", height=3.3, shake=0.008)

# 5  everyone except Theo: from behind him, the glowing party beyond
t_yaw = face(THEO0, (0, 0))
frame("Theo", T[4], T[5], THEO0, t_yaw, size="medium", side=150, move="push", lead=0.0, fstop=2.4)

# 6  he walks home in the dark
THEO1 = (11.5, -13.0)
t_arr = walk_to("Theo", "Walk_Loop", T[5], THEO0, THEO1)
shot(T[5], T[6], (4.2, -3.6, 2.3), (5.0, -4.6, 2.2), (8.0, -9.0, 1.0), (10.0, -11.4, 0.9), lens=35, fstop=4, shake=0.01)

# 7  "Scared of the dark?" - Rook and Ivy laugh after him
RK, IV = (-0.6, -1.3), (0.7, -1.05)
pose("Rook", T[6], RK, face(RK, (8, -10))); pose("Ivy", T[6], IV, face(IV, (8, -10)))
act("Rook", "Idle_Talking_Loop", T[6], blend=0.2); act("Ivy", "Idle_Talking_Loop", T[6], blend=0.2, offset=0.6)
two_shot("Rook", "Ivy", T[6], T[7], RK, IV, size="full", side=-1, angle="low", move="push")
away("Theo", min(t_arr + 0.05, T[10]))

# 8  midnight: every flame flickers out, the dancing stops, the sky goes to night
for i, n in enumerate(["Juno", "Max", "Pip", "Ivy", "Rook"]):
    a = T[7] + 0.25 + 0.42 * i
    go_out(n, a, a + 0.55)
    act(n, "Idle_Loop", a + 0.3, blend=0.4, offset=0.2 * i)
key_socket(SKY["bg"], F(T[7]), 0.55); key_socket(SKY["bg"], F(T[8]), 0.26)
SKY["fill"].energy = 0.9; SKY["fill"].keyframe_insert("energy", frame=F(T[7]))
SKY["fill"].energy = 0.45; SKY["fill"].keyframe_insert("energy", frame=F(T[8]))
shot(T[7], T[8], (0.5, -3.5, 21), (0.4, -2.6, 17), (0, 0, 0), (0, 0, 0.2), lens=30, fstop=8)

# 9  the fog rolls in over the forest
for n in PS:
    away(n, T[8])
key_socket(fog_in, F(T[8]), 0.0); key_socket(fog_in, F(T[8] + 2.2), 0.06)
shot(T[8], T[9], (47.5, 25.5, 2.2), (48.6, 26.8, 2.0), (57, 37, 2.2), (57, 37, 1.6), lens=28, fstop=5.6, shake=0.005)

# 10 little Pip, lost
PIP = (61.0, 42.3)
pose("Pip", T[9], PIP, face(PIP, (52, 31))); act("Pip", "Crouch_Idle_Loop", T[9])
frame("Pip", T[9], T[10], PIP, face(PIP, (52, 31)), size="full", side=25, angle="high", move="push", shake=0.008)

# 11 nobody can see a thing
GROPE = {"Rook": ((55.5, 35.2), (56.4, 36.9)), "Ivy": ((57.8, 35.6), (57.2, 37.4)),
         "Max": ((54.6, 37.6), (55.9, 38.6)), "Juno": ((57.0, 38.8), (58.2, 37.6))}
for n, (a, b) in GROPE.items():
    y = face(a, b)
    pose(n, T[10], a, y, interp='LINEAR'); pose(n, T[11] - 0.05, b, y)
    act(n, "Crouch_Fwd_Loop", T[10], offset=0.3 * len(n), scale=1.4)
    away(n, T[11])
shot(T[10], T[11], (53.6, 34.3, 1.25), (53.9, 34.7, 1.3), (56.4, 37.4, 0.75), (56.6, 37.6, 0.7), lens=30, fstop=4, shake=0.025)

# 12 Theo lights the last light in the world
THEO2 = (51.2, 31.2)
t2_yaw = face(THEO2, PIP)
pose("Theo", T[11], THEO2, t2_yaw); act("Theo", "Idle_Torch_Loop", T[11])
t_lit = T[11] + 0.95
light_up("Theo", t_lit, energy=380)
flash("TheoFlash", (THEO2[0], THEO2[1], 2.0), t_lit, energy=900, color=(1.0, 0.6, 0.25), decay=0.7)
burst("TheoSparks", (THEO2[0], THEO2[1], 1.75), t_lit, 60, 0.012, 1.2, (1.0, 0.5, 0.12), life=24, gravity=0.3, radius=0.05, glow=25)
cam12, _, _, _ = frame("Theo", T[11], T[12], THEO2, t2_yaw, size="close", side=20, angle="low", move="push", lead=0.1)
light_rig((THEO2[0], THEO2[1], 1.35), cam12, t0=t_lit, t1=T[12], key=140, rim=220, fill=20,
          key_color=(1.0, 0.55, 0.22), rim_color=(0.45, 0.6, 1.0))

# 13 he finds Pip
TA, TB = (58.2, 39.0), (60.4, 41.4)
walk_to("Theo", "Walk_Loop", T[12], TA, TB, then="Idle_Torch_Loop")
act("Pip", "Idle_Loop", T[12] + 2.2, blend=0.5)
shot(T[12], T[13], (54.8, 41.6, 1.7), (55.9, 42.6, 1.7), (58.6, 39.6, 1.0), (60.6, 41.6, 0.9), lens=30, fstop=3.5, shake=0.01)

# 14 and leads everyone home; crane up and away
HOME = Vector((44.0, 23.5))
line = [("Theo", (59.0, 39.6), 0.0), ("Pip", (60.0, 40.6), 0.25), ("Rook", (60.6, 42.0), 0.5),
        ("Ivy", (61.8, 41.0), 0.7), ("Max", (62.0, 42.8), 0.9), ("Juno", (63.1, 41.9), 1.1)]
for n, p, lag in line:
    p = Vector(p); d = (HOME - p).normalized()
    walk_to(n, "Walk_Loop", T[13], p, p + d * 8.0 - d * lag, then="Idle_Loop")
shot(T[13], T[14], (55.0, 35.4, 1.4), (53.2, 33.0, 9.0), (58.2, 38.9, 1.2), (57.0, 37.5, 0.4), lens=28, fstop=6, shake=0.004)

finish("the_last_light", exposure=0.25, motion_blur=True)
