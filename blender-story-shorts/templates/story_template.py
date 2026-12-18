"""<TITLE> - Blender story Short. Copy this file into the project folder as story.py and fill in the TODOs.

Run:  blender -b --factory-startup -P story.py -- out build|preview|final [--quality draft|cinematic|realistic] [--resume]
Before writing shots read <skill>/references/cinematography.md (shot grammar, lighting, realism checklist).
Project folder layout:
  story.py  script.md  vo.mp3  vo_timing.json  mix.json
  assets/   rigged characters (.glb from Forge, or .fbx/.glb of your own) + props
  clips/    optional extra animations (Mixamo FBX 'Without Skin', In Place) - each file = one clip named after it
"""
import bpy, sys, os, math, json
from mathutils import Vector, Euler

SKILL = r"<SKILL_DIR>"                      # TODO: absolute path of the installed skill folder
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import kit

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT, MODE = (argv + ["out", "build"])[:2]
ASPECT = "9:16"        # TODO: "9:16" Short (default), "16:9" landscape / long-form, "1:1", "4:5"
A = lambda f: os.path.join(HERE, "assets", f)
VO = json.load(open(os.path.join(HERE, "vo_timing.json")))
T = [ln["start"] for ln in VO] + [VO[-1]["end"] + 1.3]     # T[i] = start of narration line i (shot cuts land here)
QUALITY = "cinematic"  # TODO: "cinematic" (Eevee RT, default), "realistic" (Cycles, photoreal, slow), "draft"
kit.setup(end_t=T[-1], out_dir=os.path.join(HERE, OUT), mode=MODE, aspect=ASPECT, quality=QUALITY)
from kit import *   # noqa

# ---- animation library: bundled CC0 pack + anything in ./clips
load_library(os.path.join(SKILL, "assets", "animations", "UAL1_Standard.glb"), extra=[os.path.join(HERE, "clips")])
USED = ["Idle_Loop", "Idle_Talking_Loop", "Walk_Loop"]          # TODO: every clip any character plays (see references/clips.md)
CAST = {"Hero": ("hero.glb", 1.45)}                               # TODO: name -> (file in assets/, height in metres)
for n, (fn, h) in CAST.items():
    add_character(n, A(fn), h, USED)

# ---- world: time of day + haze + textured ground + clutter = a place that feels real
sky(time="golden", sun_heading=150, haze=0.004)                   # golden/morning/noon/overcast/blue_hour/night; backlight the main camera side
G = grass_material()                                              # snow_ / dirt_ / sand_ / asphalt_ / stone_ / water_material()
ground(G, size=600 if ASPECT == "16:9" else 260, flat_spots=[(0, 0, 10)])
# props: objs, roots = prop(A("house.glb"), 8.5, (x, y, 0), rot_deg=20); clone(roots, (x2, y2, 0), rot_z=math.radians(-30))
# _, tree = prop(A("tree.glb"), 7, (0, 60, 0)); scatter(tree, (0, 0), 70, 60, avoid=[(0, 0, 12)])   # forest with a clearing
# fog_volume((0, 0, 0), (40, 40, 2.5), density=0.06)              # low morning mist
# falling("Snow", (0, 0), 36)                                     # weather over a set
# marker(n, {"lit": mat(...emit...), "dark": mat(...)})            # a glowing thing over every head (the story's device)

# ---- shots: one block per narration line. Vary sizes (wide -> full -> medium -> close), keep the 180-degree line,
# give every shot motion (push/pull/truck/orbit or a little shake), light close-ups with light_rig().
P = {"Hero": (0, 0, 0)}
Y = {"Hero": face(P["Hero"], (0, -6))}
# 1  hook: something moving, the premise in one image
pose("Hero", T[0], P["Hero"], Y["Hero"])
act("Hero", "Idle_Loop", T[0])
frame("Hero", T[0], T[1], P["Hero"], Y["Hero"], size="wide", side=30, angle="low", move="push")
# 2  closer: who this is
# frame("Hero", T[1], T[2], P["Hero"], Y["Hero"], size="medium_close", side=-25, move="push", lead=0.15)
# light_rig(head_pos("Hero", P["Hero"], 0.9), cam_from=<cam pos returned by frame()>, t0=T[1], t1=T[2])
# manual camera when needed: shot(t0, t1, cam_from, cam_to, look_from, look_to, lens=35, fstop=2.8, shake=0.01)

finish("story")
