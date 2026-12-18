"""Blender Story Shorts kit: everything a story script needs, so the story file only describes sets and shots.

Usage inside a story script (run with: blender -b --factory-startup -P story.py -- <out_dir> [build|preview|final]):

    import kit
    kit.setup(end_t=49.0, out_dir=OUT, mode=MODE)
    from kit import *                       # F, key, pose, act, shot, marker, burst, ...
    lib = load_library(UAL_GLB, extra=["my_clips/"])   # bundled CC0 pack + your own FBX/GLB clips (Mixamo etc.)
    add_character("Leo", "assets/leo.glb", height=1.45, clips=[...])
    ...sets, props, shots...
    finish()                                 # NLA, interpolation, render settings, save, render

Quality presets (kit.setup(..., quality=...)):
    "draft"      fast Eevee, no ray tracing / motion blur (layout checks)
    "cinematic"  (default) Eevee with ray-traced reflections + GI, soft shadows, volumetrics, motion blur, film glow
    "realistic"  Cycles path tracing + denoiser: the most photoreal light, ~4-8x slower than "cinematic"

All times are seconds on the voiceover timeline; F(t) converts to frames.
"""
import bpy, sys, os, math, random, glob
from mathutils import Vector, Euler, Matrix
from mathutils.bvhtree import BVHTree
import rig

FPS = 30
END_T = 10.0
MODE = "preview"
OUT = ""
sc = None
rnd = random.Random(7)
INTERP = {}
ARM, BODY, HIP, HEIGHT, HEAD_OFF = {}, {}, {}, {}, {}
SITCAL, PUSHCAL = {}, {}
STRIPS = {}
CLIPS = {}          # clip name -> (action, source armature)
SPEED_PER_HIP = {}  # clip name -> ground speed (m/s) per metre of pelvis height
AWAY = Vector((0, 0, -300))
cam = cam_d = target = None
MARKERS = {}
QUALITY = "cinematic"
SHAKES = []         # (f0, f1, amplitude, frequency) handheld camera noise per shot
SHOT_LIGHTS = []    # lights that only exist for one shot


# ------------------------------------------------------------------ setup / timing
ASPECTS = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}
RES = ASPECTS["9:16"]


def setup(end_t, out_dir, mode="preview", fps=30, seed=7, aspect="9:16", resolution=None, quality="cinematic"):
    """aspect: "9:16" (Shorts/TikTok/Reels, default), "16:9" (YouTube / long-form), "1:1", "4:5".
    resolution=(w, h) overrides the final size (e.g. (3840, 2160) for 4K). Preview renders at half size.
    quality: "draft", "cinematic" (default, Eevee ray tracing + motion blur) or "realistic" (Cycles).
    A `--quality <name>` on the command line overrides it."""
    global FPS, END_T, MODE, OUT, RES, QUALITY, sc, rnd
    FPS, END_T, MODE, OUT = fps, end_t, mode, os.path.abspath(out_dir)
    if "--quality" in sys.argv:
        quality = sys.argv[sys.argv.index("--quality") + 1]
    if quality not in ("draft", "cinematic", "realistic"):
        raise ValueError("quality must be draft, cinematic or realistic")
    QUALITY = quality
    del SHAKES[:]; del SHOT_LIGHTS[:]
    if resolution is None and aspect not in ASPECTS:
        raise ValueError("aspect must be one of %s, or pass resolution=(w, h)" % list(ASPECTS))
    RES = tuple(resolution) if resolution else ASPECTS[aspect]
    os.makedirs(OUT, exist_ok=True)
    rnd = random.Random(seed)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, F(END_T)
    _camera_rig()


def F(t):
    return int(round(t * FPS)) + 1


# ------------------------------------------------------------------ import / place / materials
def import_any(path):
    """Import .glb/.gltf/.fbx; returns new objects. Removes glTF bone-shape spheres, switches to Euler rotation."""
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False)
    else:
        raise ValueError("unsupported file: " + path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in list(new):
        if o.type == 'MESH' and o.parent is None and o.name.startswith("Icosphere") and any(x.type == 'ARMATURE' for x in new):
            new.remove(o); bpy.data.objects.remove(o, do_unlink=True)
    for o in new:
        if o.rotation_mode == 'QUATERNION':
            e = o.rotation_quaternion.to_euler(); o.rotation_mode = 'XYZ'; o.rotation_euler = e
    return new


def bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == 'MESH' for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def place(objs, size, loc, rot_z=0.0, axis="z"):
    """Scale an imported prop so its extent along `axis` (before rotation) is `size` metres, rotate it by rot_z
    radians and stand it on loc. Returns root objects (key/clone these)."""
    roots = [o for o in objs if o.parent is None]
    bpy.context.view_layer.update()
    mn, mx = bbox(objs)
    ext = {"x": mx.x - mn.x, "y": mx.y - mn.y, "z": mx.z - mn.z}[axis]
    s = size / max(1e-6, ext)
    for r in roots:
        r.scale = r.scale * s
        r.rotation_euler.z += rot_z
    bpy.context.view_layer.update()
    mn, mx = bbox(objs)
    c = (mn + mx) / 2
    for r in roots:
        r.location += Vector((loc[0] - c.x, loc[1] - c.y, loc[2] - mn.z))
    return roots


def prop(path, size, loc, rot_deg=0.0, axis="z"):
    objs = import_any(path)
    return objs, place(objs, size, loc, math.radians(rot_deg), axis)


def clone(roots, loc, rot_z=0.0, scale=1.0):
    """Linked duplicate of an imported hierarchy (shares mesh data). rot_z in radians, added to the original."""
    out = []
    for r in roots:
        mp = {}
        for o in [r] + list(r.children_recursive):
            c = o.copy(); sc.collection.objects.link(c); mp[o] = c
        for o, c in mp.items():
            if o.parent in mp:
                c.parent = mp[o.parent]
        c = mp[r]
        c.location = Vector(loc) + (r.location - roots[0].location)
        c.rotation_euler.z = r.rotation_euler.z + rot_z
        c.scale = r.scale * scale
        out.append(c)
    return out


def scatter(roots, center, radius, count, scale=(0.8, 1.25), avoid=(), min_gap=1.5, seed=None):
    """Scatter linked clones of a prop (trees, rocks, bushes, grass tufts) in a disc, with random yaw and scale,
    keeping out of every (x, y, r) in `avoid` (sets, paths, camera positions). Natural clutter is what makes a
    set feel real: use 2-3 sizes of the same thing and leave clearings where the action happens."""
    r_ = random.Random(seed if seed is not None else len(bpy.data.objects))
    placed, out, tries = [], [], 0
    while len(placed) < count and tries < count * 40:
        tries += 1
        a = r_.uniform(0, 2 * math.pi); d = radius * math.sqrt(r_.random())
        p = Vector((center[0] + math.cos(a) * d, center[1] + math.sin(a) * d))
        if any((p - Vector((x, y))).length < r for (x, y, r) in avoid):
            continue
        if any((p - q).length < min_gap for q in placed):
            continue
        placed.append(p)
        out += clone(roots, (p.x, p.y, 0), r_.uniform(0, 2 * math.pi), r_.uniform(*scale))
    return out


def mat(name, color, rough=0.5, emit=None, strength=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    return m


def _surface(name, dark, light, rough=(0.55, 0.8), scale=6.0, detail_scale=40.0, bump=0.25, macro=0.6, sss=0.0,
             metallic=0.0, spec=0.5):
    """Procedural ground material with the three things that make a surface read as real: large-scale colour
    variation (macro), fine-grain detail and roughness variation, and bump. dark/light are linear RGB."""
    m = mat(name, dark, rough=rough[0])
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    big = nt.nodes.new("ShaderNodeTexNoise"); big.inputs["Scale"].default_value = scale * 0.08; big.inputs["Detail"].default_value = 4
    mid = nt.nodes.new("ShaderNodeTexNoise"); mid.inputs["Scale"].default_value = scale; mid.inputs["Detail"].default_value = 8
    fine = nt.nodes.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = detail_scale; fine.inputs["Detail"].default_value = 10
    for n in (big, mid, fine):
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    mixf = nt.nodes.new("ShaderNodeMix"); mixf.data_type = 'FLOAT'; mixf.inputs[0].default_value = macro
    nt.links.new(mid.outputs["Fac"], mixf.inputs[2]); nt.links.new(big.outputs["Fac"], mixf.inputs[3])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3; ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[0].color = (*dark, 1); ramp.color_ramp.elements[1].color = (*light, 1)
    nt.links.new(mixf.outputs[0], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    rr = nt.nodes.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = rough[0]; rr.inputs["To Max"].default_value = rough[1]
    nt.links.new(fine.outputs["Fac"], rr.inputs["Value"]); nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    bm = nt.nodes.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = bump; bm.inputs["Distance"].default_value = 0.02
    nt.links.new(fine.outputs["Fac"], bm.inputs["Height"]); nt.links.new(bm.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = metallic
    try:
        b.inputs["Specular IOR Level"].default_value = spec
    except Exception:
        pass
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.6, 0.7, 1.0)
    return m


def snow_material():
    """Fresh snow: blue-white, soft subsurface glow, sparkly fine grain."""
    return _surface("Snow", (0.78, 0.83, 0.92), (0.95, 0.96, 1.0), rough=(0.35, 0.7), scale=5, detail_scale=90, bump=0.18, sss=0.25)


def grass_material():
    """Lawn / meadow: patchy greens with dry yellow areas (flat-green ground is the #1 'CG' tell)."""
    return _surface("Grass", (0.07, 0.17, 0.035), (0.24, 0.36, 0.09), rough=(0.7, 0.95), scale=7, detail_scale=120, bump=0.35, macro=0.7)


def dirt_material():
    return _surface("Dirt", (0.09, 0.06, 0.04), (0.26, 0.19, 0.12), rough=(0.75, 0.95), scale=6, detail_scale=70, bump=0.45)


def sand_material():
    return _surface("Sand", (0.48, 0.38, 0.24), (0.78, 0.66, 0.46), rough=(0.7, 0.9), scale=4, detail_scale=160, bump=0.3)


def asphalt_material():
    return _surface("Asphalt", (0.025, 0.025, 0.028), (0.09, 0.09, 0.095), rough=(0.55, 0.9), scale=3, detail_scale=220, bump=0.3)


def stone_material():
    return _surface("Stone", (0.12, 0.115, 0.11), (0.36, 0.34, 0.31), rough=(0.5, 0.85), scale=5, detail_scale=50, bump=0.6)


def water_material(color=(0.02, 0.08, 0.1)):
    """Glossy water/ice surface (reads best with ray tracing on, i.e. quality cinematic or realistic)."""
    m = mat("Water", color, rough=0.04)
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 3; n.inputs["Detail"].default_value = 6
    bm = nt.nodes.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.08
    nt.links.new(n.outputs["Fac"], bm.inputs["Height"]); nt.links.new(bm.outputs["Normal"], b.inputs["Normal"])
    return m


def ground(material, size=260, center=(0, 0), flat_spots=(), bumps=0.35):
    """Big ground grid with gentle dunes, kept flat (radius r) around each (x, y, r) in flat_spots."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=160, y_subdivisions=160, size=size, location=(center[0], center[1], 0))
    g = bpy.context.object; g.name = "Ground"
    tex = bpy.data.textures.get("dunes") or bpy.data.textures.new("dunes", 'CLOUDS'); tex.noise_scale = 6.0
    if bumps > 0:
        dm = g.modifiers.new("dunes", 'DISPLACE'); dm.texture = tex; dm.strength = bumps; dm.mid_level = 0.6
        vg = g.vertex_groups.new(name="rough")
        for v in g.data.vertices:
            p = Vector((v.co.x + center[0], v.co.y + center[1])); w = 1.0
            for (x, y, r) in flat_spots:
                w = min(w, max(0.0, ((p - Vector((x, y))).length - r) / 8.0))
            vg.add([v.index], w, 'REPLACE')
        dm.vertex_group = "rough"
    g.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return g


# ------------------------------------------------------------------ sky and light
SKY = {}


TIME_OF_DAY = {
    # elevation, sun energy, sun colour, sky strength, fill energy, fill colour
    "golden":    (8,  5.0, (1.0, 0.72, 0.48), 0.30, 0.6, (0.6, 0.72, 1.0)),
    "morning":   (22, 4.5, (1.0, 0.88, 0.74), 0.35, 0.5, (0.65, 0.75, 1.0)),
    "noon":      (60, 4.0, (1.0, 0.97, 0.92), 0.40, 0.4, (0.7, 0.8, 1.0)),
    "overcast":  (40, 0.8, (0.9, 0.93, 1.0),  0.70, 1.2, (0.85, 0.9, 1.0)),
    "blue_hour": (-3, 0.0, (1.0, 0.6, 0.4),   0.55, 0.9, (0.45, 0.55, 1.0)),
    "night":     (-12, 0.0, (1.0, 0.6, 0.4),  0.08, 0.35, (0.35, 0.45, 0.9)),
}


def sky(sun_elevation=None, sun_heading=150, strength=None, sun_energy=None, sun_color=None, tint=None, time="golden",
        haze=0.0):
    """Physical sky + sun + cool sky fill. `time` picks a lighting preset (golden, morning, noon, overcast, blue_hour,
    night); any explicit value overrides the preset. haze > 0 adds aerial perspective (distant things fade into
    the sky colour, the strongest single 'this is a real place' cue); 0.002-0.008 is a good range, see atmosphere().
    Returns a dict with nodes you can key: SKY['mix'] blends to the tint colour (e.g. a purple magic sky),
    SKY['bg'] sky strength, SKY['sun'] the sun light."""
    pe, pen, pc, ps, fe, fc = TIME_OF_DAY[time]
    sun_elevation = pe if sun_elevation is None else sun_elevation
    sun_energy = pen if sun_energy is None else sun_energy
    sun_color = pc if sun_color is None else sun_color
    strength = ps if strength is None else strength
    world = bpy.data.worlds.new("Sky"); sc.world = world
    nt = world.node_tree; nt.nodes.clear()
    sk = nt.nodes.new("ShaderNodeTexSky")
    for st in ('MULTIPLE_SCATTERING', 'NISHITA'):      # Blender 5 renamed Nishita
        try:
            sk.sky_type = st; break
        except Exception:
            pass
    for attr, val in (("sun_elevation", math.radians(max(sun_elevation, -2))), ("sun_rotation", math.radians(sun_heading + 50)),
                      ("altitude", 100), ("air_density", 1.5), ("aerosol_density", 2.5), ("dust_density", 2.5),
                      ("sun_intensity", 0.6), ("ozone_density", 1.5)):
        if hasattr(sk, attr):
            setattr(sk, attr, val)
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    mix.inputs[7].default_value = (*(tint or (0.42, 0.08, 0.85)), 1)
    bg = nt.nodes.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = strength
    wo = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sk.outputs[0], mix.inputs[6]); nt.links.new(mix.outputs[2], bg.inputs[0]); nt.links.new(bg.outputs[0], wo.inputs[0])
    sd = bpy.data.lights.new("Sun", 'SUN'); sd.energy = sun_energy; sd.color = sun_color; sd.angle = math.radians(1.5 if sun_elevation > 15 else 3.0)
    so = bpy.data.objects.new("Sun", sd); sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(90 - max(sun_elevation, 1)), 0, math.radians(sun_heading))
    fd = bpy.data.lights.new("SkyFill", 'SUN'); fd.energy = fe; fd.color = fc; fd.angle = math.radians(40)
    try:
        fd.use_shadow = False                         # a fill that casts a second shadow looks like a stage light
    except Exception:
        pass
    fo = bpy.data.objects.new("SkyFill", fd); sc.collection.objects.link(fo)
    fo.rotation_euler = (math.radians(30), 0, math.radians(sun_heading - 180))
    SKY.update(mix=mix.inputs[0], bg=bg.inputs["Strength"], sun=sd, fill=fd, world=world)
    key_socket(SKY["mix"], 1, 0.0); key_socket(SKY["bg"], 1, strength)
    sd.keyframe_insert("color", frame=1)
    if haze:
        atmosphere(haze * (0.5 if QUALITY == "realistic" else 1.0))   # Cycles scatters more light per unit density
    return SKY


def atmosphere(density=0.004, color=(0.75, 0.82, 1.0), anisotropy=0.3, size=700, height=150, center=(0, 0)):
    """Volumetric haze over the whole set: aerial perspective, visible sun shafts through trees, depth separation
    between foreground and background. Keep it thin (0.002 clear day, 0.005 hazy, 0.015 misty morning); Cycles reads
    the same density brighter than Eevee, so check a still in the engine you will render with.
    Built as a big volume box, not a world volume: Eevee treats a world volume as infinite and it blocks the sun
    and sky completely (black frames)."""
    bpy.ops.mesh.primitive_cube_add(location=(center[0], center[1], height / 2 - 5))
    o = bpy.context.object; o.name = "Atmosphere"; o.scale = (size / 2, size / 2, height / 2)
    m = bpy.data.materials.new("AtmosphereM"); nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); vs = nt.nodes.new("ShaderNodeVolumePrincipled")
    vs.inputs["Color"].default_value = (*color, 1); vs.inputs["Density"].default_value = density
    vs.inputs["Anisotropy"].default_value = anisotropy
    nt.links.new(vs.outputs[0], out.inputs["Volume"])
    o.data.materials.append(m)
    _set(o, visible_shadow=False)
    SKY["haze"] = vs.inputs["Density"]
    return o


def fog_volume(center, size=(30, 30, 3), density=0.08, color=(0.85, 0.88, 0.95)):
    """Local low-lying fog/mist box (ground fog, a misty forest floor, a spooky graveyard). Fades softly at its edges."""
    bpy.ops.mesh.primitive_cube_add(location=(center[0], center[1], size[2] / 2 + (center[2] if len(center) > 2 else 0)))
    o = bpy.context.object; o.name = "Fog"; o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    m = bpy.data.materials.new("FogM"); nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); vs = nt.nodes.new("ShaderNodeVolumePrincipled")
    vs.inputs["Color"].default_value = (*color, 1)
    # density falls off with height and towards the box edges
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    hz = nt.nodes.new("ShaderNodeMapRange"); hz.inputs["From Min"].default_value = 0; hz.inputs["From Max"].default_value = 1
    hz.inputs["To Min"].default_value = density; hz.inputs["To Max"].default_value = 0
    nt.links.new(sep.outputs["Z"], hz.inputs["Value"])
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'
    nt.links.new(hz.outputs["Result"], mul.inputs[0]); nt.links.new(nz.outputs["Fac"], mul.inputs[1])
    nt.links.new(mul.outputs[0], vs.inputs["Density"]); nt.links.new(vs.outputs[0], out.inputs["Volume"])
    o.data.materials.append(m)
    _set(o, visible_shadow=False)
    return o


def key_socket(sock, f, v):
    sock.default_value = v; sock.keyframe_insert("default_value", frame=f)


def point_light(loc, energy=60, color=(1.0, 0.7, 0.4), name="Lamp", radius=0.3):
    """Practical light (lamp, lantern, window, fire). Pair it with an emissive prop so the source is visible."""
    ld = bpy.data.lights.new(name, 'POINT'); ld.energy = energy; ld.color = color; ld.shadow_soft_size = radius
    lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo); lo.location = loc
    return lo


def area_light(loc, look_at, energy=200, color=(1.0, 0.95, 0.9), size=2.0, name="Area", shadow=True):
    """Soft rectangular light aimed at a point (a film 'softbox'). Bigger size = softer shadows."""
    ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.color = color; ld.size = size
    try:
        ld.use_shadow = shadow
    except Exception:
        pass
    lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo); lo.location = loc
    d = Vector(look_at) - Vector(loc)
    lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return lo


def light_rig(subject, cam_from, t0=None, t1=None, key=250, rim=400, fill=60, key_color=(1.0, 0.9, 0.78),
              rim_color=(0.75, 0.85, 1.0), height=1.6):
    """Film three-point lighting on a subject for close-ups and mediums: soft key 45 deg off camera, a rim/back light
    that separates the silhouette from the background (the biggest 'professional' cue), and a weak fill. With t0/t1
    the rig only exists during that shot (keyed on/off), so each close-up can be lit for its own camera.
    subject: (x, y, z) of the face/chest; cam_from: camera position of the shot."""
    S = Vector(subject); C = Vector(cam_from)
    to_cam = Vector((C.x - S.x, C.y - S.y, 0)).normalized()
    side = Vector((-to_cam.y, to_cam.x, 0))
    k = area_light(S + (to_cam * 0.7 + side * 0.7).normalized() * 2.6 + Vector((0, 0, 1.0 * height / 1.6)), S, key, key_color, 1.8, "Key")
    r = area_light(S + (-to_cam * 0.85 - side * 0.5).normalized() * 2.4 + Vector((0, 0, 1.4 * height / 1.6)), S + Vector((0, 0, 0.1)),
                   rim, rim_color, 1.0, "Rim", shadow=False)
    f = area_light(S + (to_cam * 0.6 - side * 0.8).normalized() * 3.0 + Vector((0, 0, 0.3)), S, fill, (0.85, 0.9, 1.0), 3.0, "Fill", shadow=False)
    lights = [k, r, f]
    if t0 is not None:
        for lo in lights:
            ld = lo.data; ld["step"] = True; e = ld.energy
            for tt, v in ((0, 0.0), (t0, e), (t1 if t1 is not None else END_T, 0.0)):
                ld.energy = v; ld.keyframe_insert("energy", frame=max(1, F(tt)))
        SHOT_LIGHTS.extend(lights)
    return lights


# ------------------------------------------------------------------ keys
def key(o, f, loc=None, rot=None, scale=None, interp='LINEAR'):
    """Key an object at frame f. interp is the interpolation of the segment AFTER this key:
    LINEAR, CONSTANT, EASE (sine in-out), EASEIN, EASEOUT."""
    if loc is not None:
        o.location = loc; o.keyframe_insert("location", frame=f)
    if rot is not None:
        o.rotation_euler = rot; o.keyframe_insert("rotation_euler", frame=f)
    if scale is not None:
        o.scale = scale if hasattr(scale, "__len__") else (scale,) * 3; o.keyframe_insert("scale", frame=f)
    INTERP[(o.name, f)] = interp


def _fcurves(idb):
    from bpy_extras import anim_utils
    ad = idb.animation_data
    if not ad or not ad.action:
        return []
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return cb.fcurves if cb else []


def _finalize_interp():
    ramps = {f0 for f0, _ in LENS_RAMPS}
    for c in bpy.data.cameras:
        for fc in _fcurves(c):
            for k in fc.keyframe_points:
                if fc.data_path == "lens" and int(round(k.co.x)) in ramps:
                    k.interpolation = 'SINE'; k.easing = 'EASE_IN_OUT'
                else:
                    k.interpolation = 'CONSTANT'
    _apply_shake()
    for ld in bpy.data.lights:
        for fc in _fcurves(ld):
            for k in fc.keyframe_points:
                k.interpolation = 'CONSTANT' if ld.get("step") else 'LINEAR'
    for o in bpy.data.objects:
        for fc in _fcurves(o):
            if fc.data_path not in ("location", "rotation_euler", "scale"):
                continue
            for k in fc.keyframe_points:
                ip = INTERP.get((o.name, int(round(k.co.x))), 'CONSTANT')
                if ip == 'EASE':
                    k.interpolation = 'SINE'; k.easing = 'EASE_IN_OUT'
                elif ip == 'EASEOUT':
                    k.interpolation = 'QUAD'; k.easing = 'EASE_OUT'
                elif ip == 'EASEIN':
                    k.interpolation = 'QUAD'; k.easing = 'EASE_IN'
                else:
                    k.interpolation = ip


def _apply_shake():
    """Handheld camera: two layers of noise (slow drift + small jitter) on the look-at point and a little on the
    camera body, restricted to each shot's frame range so cuts stay clean."""
    if not SHAKES:
        return
    tf = {fc.array_index: fc for fc in _fcurves(target) if fc.data_path == "location"}
    cf = {fc.array_index: fc for fc in _fcurves(cam) if fc.data_path == "location"}
    r_ = random.Random(11)
    for f0, f1, amp in SHAKES:
        for fcs, mul in ((tf, 1.0), (cf, 0.35)):
            for i, fc in fcs.items():
                for scale, strength in ((22.0, 2.0), (4.0, 0.45)):
                    m = fc.modifiers.new('NOISE')
                    m.scale = scale; m.strength = amp * strength * mul * (0.6 if i == 2 else 1.0)
                    m.phase = r_.uniform(0, 100); m.offset = r_.uniform(0, 1000)
                    m.use_restricted_range = True; m.frame_start = f0; m.frame_end = f1
                    m.blend_in = 0; m.blend_out = 0


# ------------------------------------------------------------------ animation library
def load_library(ual_glb=None, extra=()):
    """Load animation clips. ual_glb: the bundled CC0 Universal Animation Library (in-place version).
    extra: files or folders of .fbx/.glb/.gltf clips (Mixamo 'Without Skin' + 'In Place' works). A file with one
    action becomes a clip named after the file; several actions become '<file>_<action>'."""
    def _register(objs, stem=None):
        arm = next(o for o in objs if o.type == 'ARMATURE')
        for o in objs:
            if o.type == 'MESH':
                bpy.data.objects.remove(o, do_unlink=True)
        arm.hide_render = True   # keep it visible to the depsgraph, or its pose never evaluates
        acts = [a for a in bpy.data.actions if a not in seen]
        for a in acts:
            seen.add(a)
            if stem is None:
                nm = a.name
            else:
                nm = stem if len(acts) == 1 else f"{stem}_{a.name.split('|')[-1]}"
            a.name = "SRC_" + nm
            CLIPS[nm] = (a, arm)
    seen = set(bpy.data.actions)
    if ual_glb:
        _register(import_any(ual_glb))
    files = []
    for e in extra:
        if os.path.isdir(e):
            for ext in ("*.fbx", "*.glb", "*.gltf"):
                files += glob.glob(os.path.join(e, ext))
        elif os.path.exists(e):
            files.append(e)
    for fpath in sorted(files):
        _register(import_any(fpath), os.path.splitext(os.path.basename(fpath))[0])
    for nm, (a, arm) in CLIPS.items():
        SPEED_PER_HIP[nm] = _measure_speed(arm, a)
    print("LIBRARY", len(CLIPS), "clips")
    return CLIPS


def _measure_speed(arm, action):
    """Ground speed of a locomotion clip from planted feet, per metre of pelvis height (0 for non-moving clips)."""
    try:
        bm = rig.bone_map(arm)
    except ValueError:
        return 0.0
    if "ball_l" not in bm or "pelvis" not in bm:
        return 0.0
    ad = arm.animation_data or arm.animation_data_create(); ad.action = action
    try:
        if ad.action_slot is None and len(action.slots):
            ad.action_slot = action.slots[0]
    except Exception:
        pass
    f0, f1 = (int(v) for v in action.frame_range)
    mw = arm.matrix_world
    hip_h = (mw @ arm.data.bones[bm["pelvis"]].matrix_local).translation.z
    sp = []
    for side in ("ball_l", "ball_r"):
        pts = []
        for f in range(f0, f1 + 1):
            sc.frame_set(f); pts.append(mw @ arm.pose.bones[bm[side]].matrix.translation)
        zmin = min(p.z for p in pts)
        for a_, b_ in zip(pts, pts[1:]):
            if a_.z < zmin + 0.015 * hip_h / 0.9 and b_.z < zmin + 0.015 * hip_h / 0.9:
                sp.append((Vector((b_.x - a_.x, b_.y - a_.y))).length * FPS)
    sp.sort()
    v = sp[len(sp) // 2] if sp else 0.0
    return v / max(1e-6, hip_h) if v > 0.08 * hip_h else 0.0


def speed(name, clip):
    """World ground speed (m/s) of `clip` on character `name`."""
    return SPEED_PER_HIP.get(clip, 0.0) * HIP[name]


# ------------------------------------------------------------------ characters
def add_character(name, path, height, clips):
    """Import a rigged character (.glb from Forge/Meshy, .fbx from Mixamo, ...), retarget `clips` onto it,
    scale it to `height` metres and measure sit/push contact points."""
    objs = import_any(path)
    arm = next(o for o in objs if o.type == 'ARMATURE')
    arm.name = name
    meshes = [o for o in objs if o.type == 'MESH']
    for i, o in enumerate(meshes):
        o.name = name + ("_body" if i == 0 else f"_part{i}")
    if arm.animation_data:
        arm.animation_data.action = None
    # bake object transforms (FBX imports come rotated 90 deg and scaled 0.01) so we can animate location/rotation
    if arm.rotation_euler[:] != (0, 0, 0) or tuple(arm.scale) != (1, 1, 1):
        bpy.ops.object.select_all(action='DESELECT')
        for o in [arm] + meshes:
            o.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for c in clips:
        a, src = CLIPS[c]
        rig.retarget(src, arm, a, sc, name=f"{name}|{c}")
    bpy.context.view_layer.update()
    mn, mx = bbox(meshes)
    s = height / (mx.z - mn.z)
    arm.scale = (s, s, s)
    arm.location = (0, 0, 0)
    bpy.context.view_layer.update()
    bm = rig.bone_map(arm)
    ARM[name] = arm; BODY[name] = meshes[0]; HEIGHT[name] = height
    HIP[name] = (arm.matrix_world @ arm.data.bones[bm["pelvis"]].head_local).z
    head_tail = (arm.matrix_world @ arm.data.bones[bm["head"]].tail_local).z
    HEAD_OFF[name] = bbox(meshes)[1].z - head_tail
    STRIPS[name] = []
    _calibrate(name, clips)
    return arm


def _eval_clip(name, clip, frac):
    arm = ARM[name]; a = bpy.data.actions[f"{name}|{clip}"]
    ad = arm.animation_data or arm.animation_data_create(); ad.action = a
    try:
        if ad.action_slot is None and len(a.slots):
            ad.action_slot = a.slots[0]
    except Exception:
        pass
    a0, a1 = a.frame_range
    sc.frame_set(int(round(a0 + frac * (a1 - a0))))
    bpy.context.view_layer.update()


def _calibrate(name, clips):
    arm = ARM[name]; body = BODY[name]; h = HEIGHT[name]; bm = rig.bone_map(arm)
    sit = next((c for c in clips if c.lower().startswith("sitting_idle") or "sit" in c.lower() and "loop" in c.lower()), None)
    if sit:
        _eval_clip(name, clips[0], 0.0); _eval_clip(name, sit, 0.3); _eval_clip(name, sit, 0.3)
        dg = bpy.context.evaluated_depsgraph_get()
        hips = arm.matrix_world @ arm.pose.bones[bm["pelvis"]].head
        head = arm.matrix_world @ arm.pose.bones[bm["head"]].tail
        ev = body.evaluated_get(dg); me = ev.to_mesh()
        pts = [ev.matrix_world @ v.co for v in me.vertices]; ev.to_mesh_clear()
        gi = body.vertex_groups[bm["pelvis"]].index if bm["pelvis"] in body.vertex_groups else -1
        near = [pts[v.index] for v in body.data.vertices if any(g.group == gi and g.weight > 0.2 for g in v.groups) and pts[v.index].z < hips.z]
        if len(near) < 20:
            near = [q for q in pts if math.hypot(q.x - hips.x, q.y - hips.y) < 0.09 * h and q.z < hips.z]
        butt = min(q.z for q in near)
        back = max(q.y for q in near if q.z < butt + 0.06 * h)
        SITCAL[name] = (Vector((hips.x, back, 0)), butt, head.copy())
    push = next((c for c in clips if c.lower().startswith("push")), None)
    if push:
        fs, hs = [], []
        for k in range(10):
            _eval_clip(name, push, k / 10)
            hm = (arm.matrix_world @ arm.pose.bones[bm["hand_l"]].tail + arm.matrix_world @ arm.pose.bones[bm["hand_r"]].tail) / 2
            fs.append(-hm.y); hs.append(hm.z)
        fs.sort(); hs.sort()
        PUSHCAL[name] = (fs[5], hs[5])
    arm.animation_data.action = None
    sc.frame_set(1)


# ------------------------------------------------------------------ acting on the timeline
def act(name, clip, t0, t1=None, blend=0.18, offset=0.0, scale=1.0):
    """Play `clip` on `name` from t0 (seconds). Loops (names ending _Loop or extra clips you mark) repeat until
    t1 or the next act(); one-shots hold their last frame. blend = crossfade seconds; offset = start into the clip;
    scale > 1 slows the clip down."""
    STRIPS[name].append((clip, t0, t1, blend, offset, scale))


def _build_nla():
    for name, items in STRIPS.items():
        arm = ARM[name]
        ad = arm.animation_data or arm.animation_data_create()
        items = sorted(items, key=lambda x: x[1])
        for i, (clip, t0, t1, blend, offset, scale) in enumerate(items):
            if t1 is None:
                t1 = items[i + 1][1] if i + 1 < len(items) else END_T
            a = bpy.data.actions[f"{name}|{clip}"]
            a0, a1 = a.frame_range
            tr = ad.nla_tracks.new(); tr.name = f"{i:02d}_{clip}"
            st = tr.strips.new(clip, F(t0), a)
            st.extrapolation = 'HOLD_FORWARD'
            st.action_frame_start = a0 + offset * FPS
            st.action_frame_end = a1
            st.scale = scale
            if "loop" in clip.lower():
                need = (F(t1) - F(t0) + 12) / scale
                st.repeat = max(1.0, need / max(1.0, a1 - st.action_frame_start))
            if i > 0 and blend > 0:
                st.blend_in = int(blend * FPS)


def pose(name, t, loc, yaw_deg=0.0, pitch_deg=0.0, roll_deg=0.0, interp='CONSTANT'):
    """Place character `name` at time t. yaw 0 faces -Y. interp is how it moves toward its NEXT pose."""
    loc = loc if len(loc) == 3 else (loc[0], loc[1], 0)
    key(ARM[name], F(t), loc=Vector(loc), rot=Euler((math.radians(pitch_deg), math.radians(roll_deg), math.radians(yaw_deg))), interp=interp)


def away(name, t):
    pose(name, t, AWAY)


def face(frm, to):
    """yaw (deg) that makes a character standing at frm face the point to."""
    return math.degrees(math.atan2(to[0] - frm[0], -(to[1] - frm[1])))


def fwd(yaw_deg):
    a = math.radians(yaw_deg)
    return Vector((math.sin(a), -math.cos(a), 0))


def rot2(v, yaw_deg):
    c, s_ = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    return Vector((v.x * c - v.y * s_, v.x * s_ + v.y * c, 0))


def walk_to(name, clip, t0, a, b, then="Idle_Loop", speed_scale=1.0):
    """Move from a to b with a locomotion clip at its measured speed; returns arrival time."""
    a, b = (Vector(p if len(p) == 3 else (p[0], p[1], 0)) for p in (a, b))
    v = speed(name, clip) * speed_scale or 1.0
    t1 = t0 + (b - a).length / v
    y = face(a, b)
    pose(name, t0, a, y, interp='LINEAR'); pose(name, t1, b, y)
    act(name, clip, t0, t1, scale=1 / speed_scale)
    if then:
        act(name, then, t1 - 0.1, blend=0.3)
    return t1


def head_pos(name, base, frac=0.93):
    return Vector(base) + Vector((0, 0, HEIGHT[name] * frac))


# ---- contact helpers: seats and pushing
def measure_seat(seat_objs, center, facing_deg):
    """Probe a bench/chair: returns (seat_top_z, back_edge_point). facing_deg = direction the seat faces (yaw)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get(); vs, fs = [], []
    for o in [o for o in seat_objs if o.type == 'MESH']:
        e = o.evaluated_get(dg); m_ = e.to_mesh(); base = len(vs)
        vs += [e.matrix_world @ v.co for v in m_.vertices]; fs += [[base + i for i in p.vertices] for p in m_.polygons]
        e.to_mesh_clear()
    bvh = BVHTree.FromPolygons(vs, fs)
    f = fwd(facing_deg); hits = []
    for i in range(-40, 41):
        p = Vector(center) - f * (i * 0.02)
        loc, nrm, _, _ = bvh.ray_cast(Vector((p.x, p.y, 3.0)), Vector((0, 0, -1)))
        if loc is not None and nrm.z > 0.7 and 0.2 < loc.z < 0.9:
            hits.append(loc)
    hits.sort(key=lambda q: q.z)
    top = hits[len(hits) // 2].z
    seat = [q for q in hits if abs(q.z - top) < 0.06]
    back = max(seat, key=lambda q: -(q - Vector(center)).dot(f))
    return top, Vector((back.x, back.y, 0))


def sit_root(name, seat, along=0.0, yaw_deg=0.0):
    """Root position so `name` sits on `seat` (from measure_seat), shifted `along` metres sideways on the bench."""
    top, back = seat
    backv, butt, _ = SITCAL[name]
    side = rot2(Vector((1, 0, 0)), yaw_deg)
    root = back + fwd(yaw_deg) * 0.05 + side * along - rot2(backv, yaw_deg)
    root.z = top - butt + 0.005
    return root


def sit_head(name, seat, along=0.0, yaw_deg=0.0):
    _, _, hd = SITCAL[name]
    return sit_root(name, seat, along, yaw_deg) + rot2(hd, yaw_deg) + Vector((0, 0, hd.z))


def pusher_root(name, yaw_deg, center, radius, ground_z=0.0):
    """Root so `name` (Push clip) has its hands on a ball of `radius` centred at `center`."""
    d_f, h_h = PUSHCAL[name]
    horiz = math.sqrt(max(0.0, radius * radius - (h_h - radius) ** 2))
    return Vector((center[0], center[1], ground_z)) - fwd(yaw_deg) * (horiz + d_f - 0.03)


# ------------------------------------------------------------------ head markers (numbers, sparks, hearts...)
def marker(owner, states, size=None, offset=None, light=None):
    """Something floating above a head. states: {"lit": material, "dark": material} or {"9": text...}.
    Each state is an object; switch with marker_state(). Text states: pass ("text", "9", material)."""
    h = HEIGHT[owner]; size = size or (0.045 * h / 1.45 + 0.012); off = offset if offset is not None else HEAD_OFF[owner] + 0.12 * h / 1.45 + 0.05
    arm = ARM[owner]; hb = rig.bone(arm, "head")
    out = {}
    for st, spec in states.items():
        if isinstance(spec, tuple) and spec[0] == "text":
            cu = bpy.data.curves.new(f"M_{owner}_{st}", 'FONT'); cu.body = spec[1]
            for fp in ("C:/Windows/Fonts/ariblk.ttf", "/System/Library/Fonts/Supplemental/Arial Black.ttf", "/usr/share/fonts/truetype/msttcorefonts/Arial_Black.ttf"):
                if os.path.exists(fp):
                    cu.font = bpy.data.fonts.load(fp, check_existing=True); break
            cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.size = size * 6; cu.extrude = 0.02
            o = bpy.data.objects.new(f"M_{owner}_{st}", cu); sc.collection.objects.link(o)
            o.data.materials.append(spec[2])
            t = o.constraints.new('TRACK_TO'); t.target = cam; t.track_axis = 'TRACK_Z'; t.up_axis = 'UP_Y'
        else:
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=size, location=(0, 0, 0))
            o = bpy.context.object; o.name = f"M_{owner}_{st}"; o.data.materials.append(spec)
            bpy.ops.object.shade_smooth()
        c = o.constraints.new('COPY_LOCATION'); c.target = arm; c.subtarget = hb; c.head_tail = 1.0; c.use_offset = True
        if o.constraints[0].type == 'TRACK_TO':
            o.constraints.move(1, 0)
        o.location = (0, 0, off)
        out[st] = o
    if light:
        ld = bpy.data.lights.new(f"MarkerLight_{owner}", 'POINT'); ld.color = light; ld.shadow_soft_size = 0.05; ld["step"] = True
        lo = bpy.data.objects.new(f"MarkerLight_{owner}", ld); sc.collection.objects.link(lo)
        c = lo.constraints.new('COPY_LOCATION'); c.target = arm; c.subtarget = hb; c.head_tail = 1.0; c.use_offset = True
        lo.location = (0, 0, off)
        out["_light"] = ld
    MARKERS[owner] = out
    return out


def marker_state(owner, t, state, pop=False, light_on=None):
    f = F(t); m = MARKERS[owner]
    for st, o in m.items():
        if st.startswith("_"):
            continue
        o.hide_render = (st != state); o.keyframe_insert("hide_render", frame=f)
    if "_light" in m:
        lit = light_on if light_on is not None else state in ("lit", "on")
        m["_light"].energy = 6.0 if lit else 0.0; m["_light"].keyframe_insert("energy", frame=f)
    if pop:
        o = m[state]
        key(o, f, scale=1.8, interp='EASEOUT'); key(o, f + 10, scale=1.0, interp='CONSTANT')


def marker_flicker(owner, t0, t1, a, b):
    """Flicker between states a and b, ending on b."""
    t, i = t0, 0
    while t < t1:
        marker_state(owner, t, a if i % 2 else b)
        t += 0.11 * rnd.uniform(0.6, 1.7); i += 1
    marker_state(owner, t1, b, pop=True)


# ------------------------------------------------------------------ effects
def burst(name, loc, t, count, size, speed_, color, life=40, gravity=1.0, radius=0.3, dur=0.15, normal=(0, 0, 1),
          glow=3.0, rand=0.6, brown=0.0):
    """One-off particle burst (sparkles, snow puffs, splashes...). glow = emission strength."""
    bpy.ops.mesh.primitive_circle_add(vertices=16, radius=radius, fill_type='NGON', location=loc)
    em = bpy.context.object; em.name = name
    em.rotation_euler = Vector((0, 0, 1)).rotation_difference(Vector(normal).normalized()).to_euler()
    m_ = mat(name + "M", color, rough=0.4, emit=color, strength=glow)
    ps = em.modifiers.new(name, 'PARTICLE_SYSTEM').particle_system.settings
    ps.count = count; ps.frame_start = F(t); ps.frame_end = max(F(t) + 1, F(t + dur)); ps.lifetime = life
    ps.normal_factor = speed_; ps.factor_random = speed_ * rand; ps.effector_weights.gravity = gravity
    ps.brownian_factor = brown; ps.particle_size = size; ps.size_random = 0.6; ps.render_type = 'OBJECT'
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1, location=(0, 0, -400))
    blob = bpy.context.object; blob.name = name + "_blob"; blob.data.materials.append(m_)
    ps.instance_object = blob
    em.show_instancer_for_render = False
    return em


def flash(name, loc, t, energy=3000, color=(1.0, 0.8, 0.5), decay=0.6, size=1.0):
    ld = bpy.data.lights.new(name, 'POINT'); ld.color = color; ld.shadow_soft_size = size
    lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo); lo.location = loc
    for tt, e in ((0, 0), (t - 0.04, 0), (t + 0.04, energy), (t + decay, 0)):
        ld.energy = e; ld.keyframe_insert("energy", frame=max(1, F(tt)))


def falling(name, center, size, height=16, density=8, flake=0.012, color=(1, 1, 1), glow=1.5, start=None, gravity=0.015, life=500):
    """Snow / glitter / petals falling over a square area. Pre-simulated from 10 s before the start."""
    bpy.ops.mesh.primitive_plane_add(size=size, location=(center[0], center[1], height))
    em = bpy.context.object; em.name = name
    ps = em.modifiers.new(name, 'PARTICLE_SYSTEM').particle_system.settings
    t0 = F(start) if start is not None else -300
    ps.count = int(size * size * density); ps.frame_start = t0; ps.frame_end = F(END_T); ps.lifetime = life
    ps.normal_factor = 0; ps.effector_weights.gravity = gravity
    ps.brownian_factor = 0.15; ps.particle_size = flake; ps.size_random = 0.5; ps.render_type = 'OBJECT'
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1, location=(0, 0, -400))
    fl = bpy.context.object; fl.name = name + "_flake"; fl.data.materials.append(mat(name + "M", color, emit=color, strength=glow))
    ps.instance_object = fl
    em.show_instancer_for_render = False
    pc = em.particle_systems[0].point_cache; pc.frame_start = t0; pc.frame_end = F(END_T)
    return em


# ------------------------------------------------------------------ camera
def _camera_rig():
    global cam, cam_d, target
    cam_d = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
    target = bpy.data.objects.new("CamTarget", None); sc.collection.objects.link(target)
    trk = cam.constraints.new('TRACK_TO'); trk.target = target; trk.track_axis = 'TRACK_NEGATIVE_Z'; trk.up_axis = 'UP_Y'
    cam_d.dof.use_dof = True; cam_d.dof.focus_object = target; cam_d.dof.aperture_fstop = 2.8
    # fit the sensor to the frame WIDTH for every aspect, so `lens` always means the same horizontal view
    # (otherwise a vertical 9:16 frame only sees a ~25 degree sliver)
    cam_d.sensor_fit = 'HORIZONTAL'; cam_d.sensor_width = 30; cam_d.clip_start = 0.05


def shot(t0, t1, c0, c1, l0, l1, lens=35, fstop=2.8, ease='EASE', shake=0.0, lens_to=None):
    """Camera moves c0->c1 while looking from l0->l1 between t0 and t1 (hard cut at t0).
    shake: handheld/documentary camera noise in metres at the look-at point (0.01 subtle, 0.03 tense, 0.08 impact).
    A tiny shake (0.006-0.012) on otherwise static shots removes the 'CG camera' feel.
    lens_to: animate the focal length during the shot (slow zoom; with a dolly the other way = vertigo shot)."""
    f0, f1 = F(t0), F(t1) - 1
    key(cam, f0, loc=Vector(c0), interp=ease); key(cam, f1, loc=Vector(c1), interp='CONSTANT')
    key(target, f0, loc=Vector(l0), interp=ease); key(target, f1, loc=Vector(l1), interp='CONSTANT')
    cam_d.lens = lens; cam_d.keyframe_insert("lens", frame=f0)
    if lens_to is not None:
        cam_d.lens = lens_to; cam_d.keyframe_insert("lens", frame=f1)
        LENS_RAMPS.append((f0, f1))
    cam_d.dof.aperture_fstop = fstop; cam_d.dof.keyframe_insert("aperture_fstop", frame=f0)
    if shake > 0:
        SHAKES.append((f0, f1, shake))


LENS_RAMPS = []
SIZES = {   # min framed height and min framed width (fractions of character height), look height, lens, f-stop
    "extreme_wide": (6.0, 4.0, 0.45, 24, 8.0),
    "wide":         (2.4, 1.6, 0.5, 28, 5.6),
    "full":         (1.3, 0.75, 0.55, 35, 4.0),
    "medium":       (0.65, 0.6, None, 40, 2.8),
    "medium_close": (0.42, 0.45, None, 50, 2.2),
    "close":        (0.28, 0.34, None, 65, 1.8),
    "extreme_close": (0.14, 0.17, None, 85, 1.6),
}
ANGLES = {"eye": 0.0, "low": -0.55, "worm": -0.85, "high": 0.6, "bird": 1.6}


def frame(name, t0, t1, at, yaw_deg, size="medium", side=25, angle="eye", move="push", lens=None, fstop=None, shake=0.008,
          height=None, lead=0.0, amount=None, look_z=None):
    """Film-grammar shot on one character, computed from shot size instead of hand-placed coordinates.
    at/yaw_deg: where the character stands and faces during the shot (same as pose()).
    size: extreme_wide, wide, full, medium, medium_close, close, extreme_close.
    side: degrees off the character's nose (0 = straight on, +/-25..45 = classic 3/4, 150 = over the back).
          Keep the sign consistent between two talking characters (180-degree rule).
    angle: eye, low (hero / threat), worm, high (small / weak), bird.
    move: static, push (slow dolly in), pull (dolly out / reveal), truck (slide sideways), orbit, crane_up, crane_down.
    lead: look-room, shifts the look-at toward where the character faces (0.1-0.3 of frame width) for rule of thirds.
    Returns (cam_from, cam_to, look_from, look_to) so you can reuse positions."""
    H = HEIGHT[name] if height is None else height
    fh, fw, lookh, dlens, dstop = SIZES[size]
    lens = lens or dlens; fstop = fstop or dstop
    w, h = RES
    # distance where the frame covers at least fh*H vertically and fw*H horizontally (sensor fitted horizontally,
    # 30 mm wide). In 9:16 the width decides (a close-up still shows the shoulders); in 16:9 the height does.
    hspan = 30.0 / lens
    d = max(fh * H / (hspan * h / w), fw * H / hspan)
    vis_h = d * hspan * h / w
    at = Vector((at[0], at[1], at[2] if len(at) > 2 else 0))
    if look_z is None:
        # rule of thirds headroom: eyes (~0.93 H) on the upper third line of the frame
        look_z = lookh * H if lookh is not None else max(0.93 * H - vis_h / 6, 0.45 * H)
    look = at + Vector((0, 0, look_z))
    dirv = rot2(fwd(yaw_deg), side)
    el = ANGLES.get(angle, angle if isinstance(angle, (int, float)) else 0.0)
    c = look + dirv * d * math.cos(math.atan(el)) + Vector((0, 0, d * math.sin(math.atan(el))))
    c.z = max(c.z, at.z + 0.15)
    if lead:
        # slide the look-at sideways in screen space only (toward where the character faces), so the focus
        # distance stays on the face
        view = (look - c).normalized(); right = view.cross(Vector((0, 0, 1))).normalized()
        sgn = 1 if fwd(yaw_deg).dot(right) >= 0 else -1
        look = look + right * sgn * (lead * vis_h * w / h)
    amt = amount if amount is not None else (0.12 if size in ("close", "extreme_close", "medium_close") else 0.18)
    c1, l1 = c.copy(), look.copy()
    if move == "push":
        c1 = look + (c - look) * (1 - amt)
    elif move == "pull":
        c1 = look + (c - look) * (1 + amt * 1.5)
    elif move == "truck":
        sidev = rot2(dirv, 90); c1 = c + sidev * d * amt; l1 = look + sidev * d * amt * 0.6
    elif move == "orbit":
        c1 = look + rot2(c - look, 12 if side >= 0 else -12); c1.z = c.z
    elif move == "crane_up":
        c1 = c + Vector((0, 0, d * amt * 2)); l1 = look + Vector((0, 0, d * amt * 0.3))
    elif move == "crane_down":
        c1 = c - Vector((0, 0, min(d * amt * 2, c.z - at.z - 0.2)))
    shot(t0, t1, c, c1, look, l1, lens=lens, fstop=fstop, shake=shake)
    return c, c1, look, l1


def two_shot(a, b, t0, t1, pa, pb, size="full", side=1, angle="eye", move="push", lens=None, shake=0.008):
    """Frame two characters together (a conversation, a confrontation). pa/pb are their (x, y) positions.
    side=+1/-1 picks which side of the line between them the camera stays on: keep it the same for the whole
    scene (180-degree rule); for over-the-shoulder singles use frame(..., side=+/-150)."""
    A, B = Vector((pa[0], pa[1], 0)), Vector((pb[0], pb[1], 0))
    mid = (A + B) / 2; gap = (B - A).length
    H = max(HEIGHT[a], HEIGHT[b])
    perp = Vector((-(B - A).y, (B - A).x, 0)).normalized() * side
    yaw = math.degrees(math.atan2(perp.x, -perp.y))
    fw = SIZES[size][1]
    # scale the "subject" so both characters plus a little air fit across the frame width
    eff = max(H, (gap + 0.9) / fw)
    lz = (SIZES[size][2] or 0.6) * H
    return frame(a, t0, t1, mid, yaw, size=size, side=0, angle=angle, move=move, lens=lens, shake=shake,
                 height=eff, look_z=lz)


# ------------------------------------------------------------------ finish / render
def _set(obj, **kw):
    """Set attributes that differ between Blender versions without failing."""
    for k, v in kw.items():
        try:
            setattr(obj, k, v)
        except Exception:
            pass


def _gpu_cycles():
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
            try:
                prefs.compute_device_type = dev; prefs.get_devices()
                if any(d.type == dev for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = d.type != 'CPU' or dev == "METAL"
                    sc.cycles.device = 'GPU'
                    print("Cycles on", dev); return True
            except Exception:
                continue
    except Exception:
        pass
    print("Cycles on CPU (slow: consider quality='cinematic')")
    return False


def finish(name="story", exposure=None, look=None, glow=True, motion_blur=None, samples=None):
    """Build NLA + interpolation, apply the quality preset, save the .blend and render (preview/final modes).
    look: AgX look. Default 'AgX - Punchy' for the stylized cartoon look; 'AgX - Medium High Contrast' or
    'AgX - Base Contrast' read more photographic. motion_blur: None = on for cinematic/realistic."""
    _build_nla()
    _finalize_interp()
    final = MODE == "final"
    q = QUALITY
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = look or ('AgX - Punchy' if q != "realistic" else 'AgX - Medium High Contrast')
    except Exception:
        pass
    sc.view_settings.exposure = exposure if exposure is not None else (-0.3 if q != "realistic" else -0.5)
    if q == "realistic":
        sc.render.engine = 'CYCLES'
        cy = sc.cycles
        _gpu_cycles()
        n = samples or (192 if final else 48)
        _set(cy, samples=n, preview_samples=32, use_adaptive_sampling=True, adaptive_threshold=0.02,
             use_denoising=True, denoiser='OPENIMAGEDENOISE', denoising_input_passes='RGB_ALBEDO_NORMAL',
             max_bounces=8, diffuse_bounces=3, glossy_bounces=4, transmission_bounces=8, volume_bounces=1,
             caustics_reflective=False, caustics_refractive=False, blur_glossy=1.0, sample_clamp_indirect=10.0,
             use_light_tree=True)
        try:
            cy.denoising_use_gpu = True
        except Exception:
            pass
    else:
        sc.render.engine = 'BLENDER_EEVEE'
        ee = sc.eevee
        _set(ee, shadow_pool_size='1024')
        if q == "cinematic":
            n = samples or (64 if final else 16)
            _set(ee, use_raytracing=True, ray_tracing_method='SCREEN', use_shadows=True, shadow_ray_count=2,
                 shadow_step_count=8, shadow_resolution_scale=1.0, use_fast_gi=True, fast_gi_method='GLOBAL_ILLUMINATION',
                 fast_gi_resolution='2', fast_gi_ray_count=4, fast_gi_distance=12.0, use_volumetric_shadows=True,
                 volumetric_tile_size='4' if final else '8', volumetric_samples=96 if final else 48,
                 volumetric_end=400.0, light_threshold=0.01, bokeh_max_size=60.0, use_bokeh_jittered=final,
                 gi_diffuse_bounces=3)
            try:
                ro = ee.ray_tracing_options
                _set(ro, resolution_scale='1' if final else '2', use_denoise=True, use_denoise_spatial=True,
                     use_denoise_temporal=True, use_denoise_bilateral=True, trace_max_roughness=0.6)
            except Exception:
                pass
        else:
            n = samples or (24 if final else 8)
            _set(ee, use_raytracing=False, use_shadows=True, shadow_ray_count=1, shadow_step_count=4, volumetric_tile_size='16')
        ee.taa_render_samples = n
    if motion_blur is None:
        motion_blur = q != "draft"
    # START position: each frame blurs forward in time only, so a hard cut (camera / character teleport on a
    # CONSTANT key) never smears the previous shot into the first frame of the next one
    _set(sc.render, use_motion_blur=motion_blur, motion_blur_shutter=0.5, motion_blur_position='START')
    _set(sc.render, filter_size=1.2)
    w, h = RES
    if final:
        sc.render.resolution_x, sc.render.resolution_y = w, h
    else:
        sc.render.resolution_x, sc.render.resolution_y = w // 2, h // 2
    sc.render.resolution_percentage = 100
    # resumable renders: frames already on disk are skipped, so a crashed or stopped long render continues where it
    # stopped, and several Blender processes can render the same sequence in parallel
    sc.render.use_overwrite = False; sc.render.use_placeholder = True
    sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 95 if final else 90
    sc.render.filepath = os.path.join(OUT, "f_")
    if glow:
        try:
            ng = bpy.data.node_groups.new("Comp", 'CompositorNodeTree'); sc.compositing_node_group = ng
            ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
            rl = ng.nodes.new('CompositorNodeRLayers'); gl = ng.nodes.new('CompositorNodeGlare'); go = ng.nodes.new('NodeGroupOutput')
            for typ in ("Bloom", "Fog Glow"):           # Bloom is the softer, more filmic one where available
                try:
                    gl.inputs["Type"].default_value = typ; break
                except Exception:
                    pass
            for k, v in (("Threshold", 1.0), ("Strength", 0.35 if q == "realistic" else 0.45), ("Size", 0.6),
                         ("Quality", "High" if final else "Medium")):
                try:
                    gl.inputs[k].default_value = v
                except Exception:
                    pass
            ng.links.new(rl.outputs["Image"], gl.inputs["Image"]); ng.links.new(gl.outputs[0], go.inputs[0])
        except Exception as e:
            print("glow skipped:", e)
    sc["final_res"] = list(RES); sc["final_samples"] = samples or ({"realistic": 192, "cinematic": 64}.get(q, 24))
    print("QUALITY", q, "engine", sc.render.engine, "samples", n, "motion blur", motion_blur)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + ".blend"))
    print("BUILD DONE")
    if MODE in ("preview", "final"):
        # fresh render by default: old frames would be skipped (use_overwrite off). Pass --resume on the command line
        # to continue a stopped render instead; empty placeholder files left by a crash are re-rendered.
        resume = "--resume" in sys.argv
        for fn in os.listdir(OUT):
            fp = os.path.join(OUT, fn)
            if fn.startswith("f_") and (not resume or os.path.getsize(fp) == 0):
                os.remove(fp)
        bpy.ops.render.render(animation=True)
        print("RENDER DONE")
