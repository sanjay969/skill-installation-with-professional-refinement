"""Turn rendered frames into the finished, broadcast-ready video (any aspect): film grade, grain and vignette, word
captions burned in, and a mastered soundtrack (cleaned voiceover, music ducked under the voice, ambience beds, SFX,
loudness normalised to the platform target).

Usage:
  python finish.py FRAMES_DIR OUT.mp4 --vo vo.mp3 --timing vo_timing.json [--mix mix.json] [--sheet]
         [--grade cinematic|natural|punchy|none] [--grain 0-12] [--letterbox 2.39]
         [--cap-style pop|clean] [--no-captions] [--lufs -14] [--no-duck] [--scale 1080x1920]

mix.json (all optional):
  {"music":    [{"file": "music_a.mp3", "start": 0, "end": 29, "volume": 0.22, "from": 0, "fade_in": 1.2, "fade_out": 1.6},
                {"file": "music_b.mp3", "start": 28.6, "end": 49, "volume": 0.25, "loop": true}],
   "ambience": [{"file": "wind.mp3", "start": 0, "end": 49, "volume": 0.12, "loop": true}],
   "sfx":      [{"file": "whoosh.mp3", "t": 6.9, "volume": 0.7}, ...]}
Music is ducked automatically while the narrator speaks (sidechain compression) and comes back up in the gaps, so you
can set it louder than before (0.22-0.35). Ambience (wind, birds, city, crowd, room tone) is not ducked: a quiet
bed under every scene is what stops a 3D world from sounding empty. Paths are relative to mix.json.
"from" seeks into the music file; "loop" repeats a short file to fill start..end.

Grades: cinematic = teal shadows / warm highlights, gentle contrast, vignette, fine film grain (default);
natural = light vignette and grain only; punchy = saturated cartoon look, no grain; none = untouched.
--scale WxH upscales the frames first (e.g. a 540x960 preview render to 1080x1920) so captions and grain are drawn
at full resolution. --letterbox 2.39 adds cinema bars (landscape only). --lufs: -14 YouTube/Spotify/TikTok (default), -16 podcasts.
Needs ffmpeg on PATH. --sheet also writes OUT_sheet.jpg (one frame per second) for a quick review.
"""
import argparse, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
GRADES = {
    "cinematic": ["colorbalance=rs=-0.035:gs=-0.005:bs=0.04:rm=0.0:gm=0.0:bm=0.0:rh=0.035:gh=0.012:bh=-0.03",
                  "eq=contrast=1.05:saturation=1.04:gamma=0.99", "vignette=angle=PI/7:mode=forward"],
    "natural":   ["vignette=angle=PI/9:mode=forward"],
    "punchy":    ["eq=contrast=1.07:saturation=1.16", "vignette=angle=PI/8:mode=forward"],
    "none":      [],
}
GRAIN = {"cinematic": 5, "natural": 3, "punchy": 0, "none": 0}


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frames"); ap.add_argument("out")
    ap.add_argument("--vo", required=True); ap.add_argument("--timing", required=True)
    ap.add_argument("--mix"); ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--grade", default="cinematic", choices=list(GRADES))
    ap.add_argument("--grain", type=float, default=None, help="film grain strength (0 off, 3 subtle, 6 visible)")
    ap.add_argument("--letterbox", type=float, default=0.0, help="e.g. 2.39 for cinema bars on a 16:9 frame")
    ap.add_argument("--cap-style", default="pop", choices=["pop", "clean"])
    ap.add_argument("--lufs", type=float, default=-14.0); ap.add_argument("--no-duck", action="store_true")
    ap.add_argument("--crf", type=int, default=16)
    ap.add_argument("--scale", default="", help="upscale frames to WxH before grading and captions")
    ap.add_argument("--no-captions", action="store_true"); ap.add_argument("--sheet", action="store_true")
    a = ap.parse_args()
    frames = sorted(f for f in os.listdir(a.frames) if f.startswith("f_") and f.endswith((".jpg", ".png")))
    if not frames:
        sys.exit("no f_####.jpg frames in " + a.frames)
    ext = os.path.splitext(frames[0])[1]
    first = int(frames[0][2:-len(ext)])
    from_img = os.path.join(a.frames, "f_%04d" + ext)
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                            os.path.join(a.frames, frames[0])], capture_output=True, text=True).stdout.strip().split(",")
    w, h = int(probe[0]), int(probe[1])
    pre = []
    if a.scale:
        w, h = (int(x) for x in a.scale.lower().split("x"))
        pre = [f"scale={w}:{h}:flags=lanczos"]
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp_v, tmp_a = out + ".video.mp4", out + ".mix.wav"

    # ---------------------------------------------------------------- picture
    vf = pre + list(GRADES[a.grade])
    grain = GRAIN[a.grade] if a.grain is None else a.grain
    if grain > 0:
        vf.append(f"noise=c0s={grain:g}:c0f=t+u")          # luma-only temporal grain: filmic, hides banding
    if a.letterbox and w > h:
        bar = max(0, int(round((h - w / a.letterbox) / 2)))
        if bar:
            vf.append(f"drawbox=x=0:y=0:w=iw:h={bar}:color=black:t=fill,drawbox=x=0:y=ih-{bar}:w=iw:h={bar}:color=black:t=fill")
    cwd = None
    if not a.no_captions:
        cwd = os.path.dirname(out)
        cap_args = [sys.executable, os.path.join(HERE, "captions.py"), os.path.abspath(a.timing), os.path.join(cwd, "caps.ass"),
                    str(w), str(h), "--style", a.cap_style]
        if a.letterbox and w > h:
            cap_args += ["--letterbox", str(a.letterbox)]
        run(cap_args)
        vf.append("subtitles=caps.ass")                      # after grain/grade so captions stay crisp and pure white
    vf.append("format=yuv420p")
    run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(a.fps), "-start_number", str(first), "-i", os.path.abspath(from_img),
         "-vf", ",".join(vf), "-c:v", "libx264", "-preset", "slow", "-crf", str(a.crf), "-profile:v", "high",
         "-tune", "film" if grain > 0 else "animation", "-pix_fmt", "yuv420p",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", tmp_v], cwd=cwd)

    # ---------------------------------------------------------------- sound
    mix = json.load(open(a.mix)) if a.mix else {}
    base = os.path.dirname(os.path.abspath(a.mix)) if a.mix else "."
    fmt = "aformat=sample_rates=48000:channel_layouts=stereo"
    inputs = ["-i", os.path.abspath(a.vo)]
    music, amb, sfx = mix.get("music", []), mix.get("ambience", []), mix.get("sfx", [])
    duck = bool(music) and not a.no_duck
    # voice: remove rumble, gentle compression for an even, close "narrator" sound, a touch of presence
    fc = (f"[0:a]{fmt},highpass=f=75,acompressor=threshold=-21dB:ratio=2.5:attack=6:release=140:makeup=2,"
          f"equalizer=f=3500:t=q:w=1.2:g=1.5{',asplit=2[vo][key]' if duck else '[vo]'};")
    n = 1

    def bed(items, tag):
        nonlocal fc, n
        labels = []
        for i, m in enumerate(items):
            pre = ["-stream_loop", "-1"] if m.get("loop") else []
            seek = ["-ss", str(m["from"])] if m.get("from") else []
            inputs.extend(pre + seek + ["-i", os.path.join(base, m["file"])])
            st, en, vol = float(m.get("start", 0)), float(m["end"]), float(m.get("volume", 0.2))
            fi, fo = float(m.get("fade_in", 1.2)), float(m.get("fade_out", 1.6))
            dur = en - st; ms = int(st * 1000)
            fc += (f"[{n}:a]{fmt},atrim=0:{dur},asetpts=N/SR/TB,volume={vol},afade=t=in:st=0:d={fi},"
                   f"afade=t=out:st={max(0, dur - fo)}:d={fo},adelay={ms}|{ms}[{tag}{i}];")
            labels.append(f"[{tag}{i}]"); n += 1
        return labels

    final = ["[vo]"]
    ml = bed(music, "m")
    if ml:
        fc += "".join(ml) + (f"amix=inputs={len(ml)}:normalize=0[mus];" if len(ml) > 1 else "anull[mus];")
        if duck:
            # music dips ~8 dB under speech, recovers in ~0.4 s in the gaps
            fc += "[mus][key]sidechaincompress=threshold=0.025:ratio=7:attack=25:release=420:knee=4[mbed];"
            final.append("[mbed]")
        else:
            final.append("[mus]")
    final += bed(amb, "b")
    for i, s in enumerate(sfx):
        inputs += ["-i", os.path.join(base, s["file"])]
        ms = int(float(s["t"]) * 1000)
        fc += f"[{n}:a]{fmt},adelay={ms}|{ms},volume={float(s.get('volume', 0.6))}[s{i}];"
        final.append(f"[s{i}]"); n += 1
    fc += "".join(final) + f"amix=inputs={len(final)}:normalize=0:duration=first,apad=pad_dur=1.5[a]"
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "[a]", "-ar", "48000", "-c:a", "pcm_s24le", tmp_a])
    # two-pass EBU R128 loudness: measure, then normalise linearly (no pumping) to the platform target, -1.5 dBTP
    target = f"I={a.lufs}:TP=-1.5:LRA=11"
    meas = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", tmp_a, "-af", f"loudnorm={target}:print_format=json", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    js = json.loads(re.findall(r"\{[^{}]*\}", meas)[-1])
    ln = (f"loudnorm={target}:measured_I={js['input_i']}:measured_TP={js['input_tp']}:measured_LRA={js['input_lra']}:"
          f"measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true,aresample=48000")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp_v, "-i", tmp_a, "-map", "0:v", "-map", "1:a", "-af", ln,
         "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out])
    os.remove(tmp_v); os.remove(tmp_a)
    if a.sheet:
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", out, "-vf", "fps=1,scale=180:-1,tile=10x5", "-frames:v", "1",
             os.path.splitext(out)[0] + "_sheet.jpg"])
    print(f"wrote {out}  (grade {a.grade}, grain {grain:g}, loudness {a.lufs} LUFS, music ducking {'on' if duck else 'off'})")


if __name__ == "__main__":
    main()
