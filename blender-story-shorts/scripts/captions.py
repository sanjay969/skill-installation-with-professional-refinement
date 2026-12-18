"""Word-timed burned-in captions, written as an .ass file for ffmpeg/libass.

Styles:
  pop   (default) the viral Shorts look: 1-3 big bold uppercase words, the spoken word in yellow, thick black outline,
        a quick scale pop on each new chunk.
  clean premium documentary look: 2-4 words in sentence case, white with a soft shadow and thin outline, the spoken
        word slightly brighter/bolder, a short fade instead of a pop. Use for serious, emotional or cinematic stories.
Placement: vertical frames sit lower-middle (clear of the Shorts/TikTok UI); landscape/square sit in the lower third,
or inside the bottom bar with --letterbox.
Usage: python captions.py vo_timing.json out.ass [width height] [--style pop|clean] [--letterbox 2.39]
"""
import argparse, json, os

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("out")
ap.add_argument("size", nargs="*", type=int)
ap.add_argument("--style", default="pop", choices=["pop", "clean"])
ap.add_argument("--letterbox", type=float, default=0.0)
a = ap.parse_args()
W, H = (a.size[0], a.size[1]) if len(a.size) >= 2 else (1080, 1920)
k = min(W, H) / 1080                      # scale from the 1080-wide vertical design
vertical = H > W * 1.2
clean = a.style == "clean"
if clean:
    font = int((70 if vertical else 58) * k)
    maxw = 4
else:
    font = int(92 * k) if vertical else int(84 * k)
    maxw = 3
margin_v = int(H * 0.29) if vertical else int(H * 0.09)
if a.letterbox and not vertical:
    bar = max(0, (H - W / a.letterbox) / 2)
    margin_v = int(max(bar * 0.5 - font * 0.5, H * 0.02)) if bar > font * 1.2 else margin_v
lines = json.load(open(a.src, encoding="utf-8"))

# a font that exists on this machine (libass falls back silently, but heavy fonts matter for the pop look)
FONTS = ["Arial Black", "Montserrat ExtraBold", "Impact", "DejaVu Sans"] if not clean else \
        ["Montserrat SemiBold", "Inter SemiBold", "Helvetica Neue", "Arial", "DejaVu Sans"]
fontname = FONTS[0]


def ts(t):
    t = max(0.0, t)
    hh = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{hh}:{m:02d}:{s:05.2f}"


if clean:
    style = (f"Style: Cap,{fontname},{font},&H00FFFFFF,&H00FFFFFF,&H00101010,&H8C000000,-1,0,0,0,100,100,0.5,0,1,"
             f"{max(1, int(2.5 * k))},{max(1, int(3 * k))},2,{int(90 * k)},{int(90 * k)},{margin_v},1")
else:
    style = (f"Style: Cap,{fontname},{font},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,1,0,1,"
             f"{int(9 * k)},{int(4 * k)},2,{int(70 * k)},{int(70 * k)},{margin_v},1")
head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{style}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
YEL = r"{\c&H00D7FF&}"   # BGR: yellow
WHT = r"{\c&HFFFFFF&}"
DIM = r"{\c&HD8D8D8&\b0}"
HI = r"{\c&HFFFFFF&\b1}"
ev = []
for ln in lines:
    words = [(w.strip(), s, e) for w, s, e in ln["words"] if w.strip()]
    # chunk into groups of up to maxw words, break after punctuation, keep long words on their own
    chunks, cur = [], []
    for wd in words:
        cur.append(wd)
        chars = sum(len(x[0]) for x in cur)
        if len(cur) == maxw or wd[0][-1] in ",.!?;:" or (len(cur) >= 2 and chars > (22 if clean else 13)):
            chunks.append(cur); cur = []
    if cur:
        chunks.append(cur)
    for ci, ch in enumerate(chunks):
        end_chunk = chunks[ci + 1][0][1] if ci + 1 < len(chunks) else ch[-1][2] + 0.25
        for wi, (wd, s, e) in enumerate(ch):
            en = ch[wi + 1][1] if wi + 1 < len(ch) else end_chunk
            if clean:
                txt = " ".join((HI if j == wi else DIM) + x[0].strip() for j, x in enumerate(ch))
                fx = r"{\fad(80,0)}" if wi == 0 else ""
            else:
                txt = " ".join((YEL if j == wi else WHT) + x[0].upper().strip(",.") for j, x in enumerate(ch))
                fx = r"{\fscx112\fscy112\t(0,90,\fscx100\fscy100)}" if wi == 0 else ""
            ev.append(f"Dialogue: 0,{ts(s)},{ts(en)},Cap,,0,0,0,,{fx}{txt}")
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
open(a.out, "w", encoding="utf-8").write(head + "\n".join(ev) + "\n")
print("captions", len(ev), "style", a.style)
