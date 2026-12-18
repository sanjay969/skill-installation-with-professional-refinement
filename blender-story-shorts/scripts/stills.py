"""Render chosen moments of a built story for checking, then tile them into a labelled contact sheet.
Usage: blender -b out/<name>.blend -P stills.py -- OUT_DIR t1 t2 ... [--full] [--cols N]   (times in seconds)
  --full   render at the final size and sample count (judge lighting, depth of field, motion blur, fine detail)
  --cols   columns in sheet.jpg (default: up to 9 for vertical, 4 for landscape)
Writes OUT_DIR/s_<time>.jpg per moment and OUT_DIR/sheet.jpg (needs ffmpeg), each tile labelled with its time."""
import bpy, sys, os, glob, shutil, subprocess
a = sys.argv[sys.argv.index("--") + 1:]
full = "--full" in a
cols = None
if "--cols" in a:
    i = a.index("--cols"); cols = int(a[i + 1]); del a[i:i + 2]
a = [x for x in a if x != "--full"]
out = os.path.abspath(a[0]); times = [float(x) for x in a[1:]]
os.makedirs(out, exist_ok=True)
for old in glob.glob(os.path.join(out, "s_*.jpg")):
    os.remove(old)
sc = bpy.context.scene
w, h = sc.render.resolution_x, sc.render.resolution_y
if full and "final_res" in sc:
    sc.render.resolution_x, sc.render.resolution_y = sc["final_res"][0], sc["final_res"][1]
    if "final_samples" in sc:
        if sc.render.engine == 'CYCLES':
            sc.cycles.samples = sc["final_samples"]
        else:
            sc.eevee.taa_render_samples = sc["final_samples"]
elif not full:
    # half the final size, capped at 960 px on the long side, few samples: fast framing checks
    s = min(1.0, 960 / max(w, h))
    sc.render.resolution_x, sc.render.resolution_y = max(2, int(w * s) // 2 * 2), max(2, int(h * s) // 2 * 2)
    if sc.render.engine == 'CYCLES':
        sc.cycles.samples = min(sc.cycles.samples, 24)
    else:
        sc.eevee.taa_render_samples = min(sc.eevee.taa_render_samples, 12)
sc.render.use_overwrite = True; sc.render.use_placeholder = False
sc.render.image_settings.file_format = 'JPEG'
fps = sc.render.fps / sc.render.fps_base
for t in sorted(times):
    f = int(round(t * fps)) + 1
    sc.frame_set(f)
    sc.render.filepath = os.path.join(out, f"s_{t:06.2f}.jpg")
    bpy.ops.render.render(write_still=True)
    print("STILL", t)

if shutil.which("ffmpeg") and times:
    rw, rh = sc.render.resolution_x, sc.render.resolution_y
    vertical = rh > rw
    n = len(times)
    cols = cols or (min(9, n) if vertical else min(4, n))
    rows = (n + cols - 1) // cols
    tw = 240 if vertical else 480
    sheet = os.path.join(out, "sheet.jpg")
    label = ("drawtext=text='%{metadata\\:lavf.image2dec.source_basename}':x=6:y=6:fontsize=18:"
             "fontcolor=white:box=1:boxcolor=black@0.6,")
    base = ["ffmpeg", "-y", "-loglevel", "error", "-pattern_type", "glob"]
    tail = ["-i", os.path.join(out, "s_*.jpg"), "-frames:v", "1", sheet]
    tile = f"scale={tw}:-2,{{}}tile={cols}x{rows}:padding=4:color=black"
    r = subprocess.run(base + ["-export_path_metadata", "1"] + tail[:2] + ["-vf", tile.format(label)] + tail[2:],
                       capture_output=True, text=True)
    if r.returncode:   # drawtext needs a font; fall back to an unlabelled sheet (tiles are in time order)
        subprocess.run(base + tail[:2] + ["-vf", tile.format("")] + tail[2:], check=False)
    print("SHEET", sheet)
