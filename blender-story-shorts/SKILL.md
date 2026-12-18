---
name: blender-story-shorts
description: Make professional, cinematic narrated 3D animated story videos (Pixar / Zack D. Films look, or a more photoreal Cycles look) fully automatically in Blender: vertical Shorts/TikToks/Reels (9:16, the default), landscape YouTube videos and long-form stories (16:9), or square/4:5 posts. Pipeline - story script, voiceover with word timings, characters and props from ForgeGUI (optional) or the user's own models (Mixamo, Sketchfab...), a bundled free CC0 animation library retargeted onto any humanoid rig, sets, camera shots, magic/particle effects, captions, music and SFX, rendered to a finished, colour-graded, loudness-mastered MP4 with no screen recording. Includes film-grammar camera helpers (shot sizes, angles, moves, handheld shake), three-point lighting, volumetric haze and fog, realistic ground materials, motion blur and a Cycles "realistic" preset. Use whenever someone wants an animated story short or video, a 3D cartoon video or episode, an "In this world..." story, a faceless animated channel video, or asks Claude to animate characters or build a scene in Blender, even if they don't say "skill" or name the tools.
compatibility: Claude Code (or the Claude desktop app Code tab) with shell access. Needs Blender 4.4+ (tested on 5.0 and 5.2; a GPU for Eevee, or Cycles on CPU), ffmpeg, Python 3.10-3.12 for the free voice. ForgeGUI connector optional (characters/props/music); without it the user supplies models (e.g. Mixamo).
---

# Blender Story Shorts

You are the director, cinematographer, animator, sound designer and editor. Aim for work that looks like a small studio made it, not a script: every shot motivated, lit and framed with intent, the world dense and hazy enough to feel real, and the sound mastered. Read `references/cinematography.md` before writing the shot list; it is the difference between "a 3D render" and "a film". The output is a finished MP4 rendered by Blender (vertical 9:16 by default; 16:9 landscape, 1:1 or 4:5 on request): no OBS, no manual editing. Everything is a Python script that Blender runs headless, so it is repeatable: change a line, rebuild.

Skill folder layout:
- `scripts/kit.py`: the toolkit every story imports (setup, import/place props, animation library, characters + retargeting, timeline acting, camera shots, head markers, particles, sky, render). Read its docstrings.
- `scripts/rig.py`: skeleton detection (Forge/Meshy, Mixamo, UE/Quaternius) and retargeting.
- `scripts/voiceover.py` (free local Kokoro voice), `scripts/vo_elevenlabs.py` (optional paid voice), `scripts/captions.py`, `scripts/finish.py` (captions + audio mix + encode), `scripts/stills.py` (render chosen moments for checking).
- `assets/animations/UAL1_Standard.glb`: 43 CC0 animation clips (Quaternius Universal Animation Library, free tier).
- `templates/story_template.py`: start every new story from this.
- `examples/one_spell/story.py`: a complete 17-shot story built with the kit (read it before writing your own; it shows sitting on a bench, two characters pushing a ball, a sled flight, spell bursts, a glowing marker over every head, a sky colour change and a crane-up ending).
- `references/cinematography.md` (shot grammar, lighting recipes, realism checklist, sound design, final QA: read before steps 1 and 4).
- `references/clips.md` (what each clip is good for + adding Mixamo clips), `references/assets.md` (Forge route and bring-your-own route), `references/gotchas.md` (read before step 5).

Blender path: find it once (`where blender`, `C:\Program Files\Blender Foundation\Blender */blender.exe`, `/Applications/Blender.app/Contents/MacOS/Blender`). Run everything with `blender -b --factory-startup -P <script> -- <args>`.

## 1. Story and script (get approval before spending anything)

Write the story around what the animation library does well, not the other way round. Read `references/clips.md` first. Strong beats: walking, running, sprinting, sitting and talking, kneeling to build, pushing, flinching, falling over, rolling, dancing/celebrating, casting a spell, crouching in fear. Weak beats (avoid or keep tiny): swimming, diving, climbing, hugging, pointing, crying, anything needing hand contact you can't measure. Faces don't change expression, so emotion comes from bodies, framing, music and the narration.

Format that works: "In this world, [everyone has X]" → the rule and its cost → others waste it in quick funny beats → the hero is different and gets mocked → danger → the hero spends their one thing → a one-line moral that echoes the opening. Give the world a visible device that floats over every head (a number, a glowing spark, a heart) built with `marker()`.

Pick the format first and say it back to the user: **Short** (9:16, 45-60 s, the default), **landscape video** (16:9, 1-3 min), or **long-form** (16:9, 3+ min). Long-form = several Short-sized scenes back to back, each with its own set and its own hook; plan it as a list of scenes, then lines per scene.

Write `script.md` with numbered lines under `## Narration` (a Short: 15-18 lines, about 120 words, 45-55 s; longer videos: about 150 words and ~20 shots per minute), plus a cast list (name, age, look, one dominant colour each) and a shot list (one shot per line: who does which clip where, camera idea). Show the user the format, script, cast, asset list and the Forge credit estimate (characters cost model + rig each, props one each) and wait for approval.

## 2. Voiceover with word timings

- Free (default): `python scripts/voiceover.py script.md --out <project> --voice am_michael` (Kokoro, local, first run downloads ~350 MB; voices: am_michael, am_onyx, bm_george, af_heart).
- If the user has ElevenLabs: `python scripts/vo_elevenlabs.py script.md --out <project>` with `ELEVENLABS_API_KEY` set or `--key-file <file>` (never print keys). Long scripts are sent in chunks automatically and joined.

Both write `vo.mp3` and `vo_timing.json` (line starts/ends and word times). Read the line starts: every shot cuts on one. If the climax lines are crammed together, insert silence: split `vo.mp3` with ffmpeg `atrim` + `anullsrc` + `concat` at the gap times and add the same offsets to every timing after them.

## 3. Assets

**Default to ForgeGUI.** If the Forge connector is available, use Route A for every character and prop unless the user says they want to use their own files. Only fall back to Route B when Forge isn't connected, runs out of credits, or the user supplies models.
- **Route A, ForgeGUI (preferred)**: generate the cast in T-pose and rig them, generate props, and generate music and SFX too. Exact calls in `references/assets.md`. Launch all model jobs in parallel; show thumbnails before rigging.
- **Route B, own files (fallback)**: the user puts rigged characters (Mixamo FBX "With Skin", or any GLB/FBX with a Mixamo, Forge or UE skeleton) and props in `assets/`, and optional extra animations (Mixamo FBX "Without Skin", In Place) in `clips/`. Routes can be mixed (Forge cast + a user's own prop).

Music and SFX: Forge `generation_music` / `generation_sound_effect` first, otherwise files the user provides (YouTube Audio Library, Pixabay, Freesound). The render works without them.

## 4. Write the story script

Copy `templates/story_template.py` to `<project>/story.py`, set `SKILL` and `ASPECT` (`"9:16"`, `"16:9"`, `"1:1"`, `"4:5"`; or `resolution=(w, h)` in `kit.setup` for e.g. 4K), and build it up shot by shot, following `examples/one_spell/story.py`. The kit in one screen:

| Need | Call |
|---|---|
| format | `kit.setup(end_t, out_dir, mode, aspect="16:9")` (default `"9:16"`) |
| frames from seconds | `F(t)`; shot times come from `T[i]` (narration line starts) |
| props | `objs, roots = prop(path, size_m, (x,y,z), rot_deg, axis)`; `clone(roots, loc, rot_z_rad, scale)` |
| ground, sky, weather | `ground(snow_material() or grass_material(), flat_spots=[(x,y,r)])`, `sky(...)` (key `SKY['mix']` to tint it), `falling(...)` |
| cast | `load_library(UAL, extra=[clips_dir])`, then `add_character(name, path, height_m, clips)` |
| place / move | `pose(name, t, loc, yaw_deg, pitch, roll, interp)`, `walk_to(name, clip, t0, a, b)`, `away(name, t)`, `face(a, b)`, `fwd(yaw)` |
| animate | `act(name, clip, t0, t1=None, blend, offset, scale)` (loops fill until the next act) |
| contact | `seat = measure_seat(bench_objs, center, facing)` → `sit_root(name, seat, along, yaw)`; `pusher_root(name, yaw, ball_center, radius, ground_z)` |
| head device | `marker(name, {"lit": mat, "dark": mat}, light=color)`, `marker_state(name, t, "dark", pop=True)`, `marker_flicker(...)`; text states `("text", "9", mat)` |
| effects | `burst(...)` sparkles/puffs/splashes, `flash(...)` light pops, `key(obj, f, loc, rot, scale, interp)` for anything else |
| quality | `kit.setup(..., quality="cinematic")` (default: Eevee ray tracing, GI, soft shadows, volumetrics, motion blur), `"realistic"` (Cycles + denoiser, photoreal, slower), `"draft"`; or `--quality <name>` on the command line |
| camera (film grammar) | `frame(name, t0, t1, at, yaw, size="medium", side=25, angle="eye", move="push", lead=0.15, shake=0.008)`: sizes extreme_wide/wide/full/medium/medium_close/close/extreme_close, angles eye/low/worm/high/bird, moves static/push/pull/truck/orbit/crane_up/crane_down; `two_shot(a, b, t0, t1, pa, pb, size, side=±1)` |
| camera (manual) | `shot(t0, t1, cam_from, cam_to, look_from, look_to, lens, fstop, shake=0.0, lens_to=None)` (hard cut at t0; `shake` = handheld noise, `lens_to` = slow zoom) |
| light | `sky(time="golden"|"morning"|"noon"|"overcast"|"blue_hour"|"night", haze=0.004)`; `light_rig(face_pos, cam_pos, t0, t1)` key + rim + fill for one shot; `area_light(...)`, `point_light(...)` practicals |
| atmosphere | `atmosphere(density)` aerial-perspective haze, `fog_volume(center, size, density)` ground mist |
| realism | `grass_material() / snow_material() / dirt_material() / sand_material() / asphalt_material() / stone_material() / water_material()`; `scatter(roots, center, radius, count, avoid=[(x, y, r)])` natural clutter |
| done | `finish(name)` builds NLA, sets interpolation and the quality preset's render settings, saves, renders in preview/final mode |

Rules that save renders (details in `references/gotchas.md`; the craft rules are in `references/cinematography.md`):
- Prefer `frame()` / `two_shot()` over hand-placed `shot()` coordinates: they size the shot from the character's height and the frame's aspect, put the eyes on the upper third and keep focus on the face. Drop to `shot()` for special moves (flybys, POV, crane reveals).
- Vary shot sizes (never two cuts of the same size and angle in a row), keep one side of the line in a conversation (180-degree rule), give every shot a little motion (`move="push"` or `shake=0.006+`): a dead-static CG camera is the first thing that reads as amateur.
- Light every close-up with `light_rig()`; give every location `sky(..., haze=...)` and scattered clutter (trees, rocks, bushes) with clearings for the action.
- One shot per narration line (split long lines into two shots). `lens` is horizontal in every format (24 wide, 35 medium, 45+ close). In 9:16 keep the subject within ~20 degrees of the look-at point; in 16:9 the frame is short, so pull the camera back or lower the look-at point so heads aren't cropped, and use the width for two-shots and wide establishing shots.
- Landscape frames see the horizon: use `ground(size=600)` or more, and trees/hills/fog so the world's edge never shows.
- Never place a camera where another character stands. Park characters not in a set with `away()`.
- Use measured contact (`sit_root`, `pusher_root`) instead of guessed offsets. Build hills and terrain as solid shapes.
- Each story location can live in its own patch of the world; cut between them.

## 5. Check with stills, fix, repeat

1. Build only: `blender -b --factory-startup -P story.py -- out build` (seconds). Read any traceback and fix.
2. Stills: `blender -b out/<name>.blend -P <skill>/scripts/stills.py -- out/stills <t1> <t2> ...` with one time per shot (mid-shot) plus every contact moment (sitting, pushing, impacts). It writes `out/stills/sheet.jpg`, a contact sheet labelled with each time: look at it.
3. Judge each tile like a director of photography, not just "is it in frame": run the realism checklist and shot-grammar rules in `references/cinematography.md` (shot-size variety, eyes on the upper third, rim light separating the subject, haze giving depth, no empty horizon, no floating feet). Fix, rebuild, re-check only the changed shots. Expect 2-4 rounds. Zoom into crops when judging contact.
4. Before the final, render 2-3 key shots with `--full` (final size and samples) to judge lighting, depth of field and noise; for `quality="realistic"` this is where you tune samples and haze.

## 6. Render

- Optional preview: `-- out preview` (half size, about a third of the final time) to check motion and timing.
- Final: `-- out final` (1080x1920 for 9:16, 1920x1080 for 16:9; 30 fps). Time per minute of video on a modern GPU: `draft` ~8 min, `cinematic` ~20-30 min, `realistic` (Cycles) 1.5-4 h. Run it in the background. Pick the preset by the look the user wants: stylized Pixar-like = cinematic (default); "as real as possible" = realistic, warn about the render time first.
- Long renders: add `--resume` to continue a stopped or crashed render (finished frames are kept); without it the frames folder is cleared first. For long-form, render scene by scene (`blender -b out/<name>.blend -s <first> -e <last> -a`) and check each before the next.

## 7. Finish

`python <skill>/scripts/finish.py out/final <project>/<name>.mp4 --vo vo.mp3 --timing vo_timing.json --mix mix.json --sheet [--grade cinematic|natural|punchy] [--cap-style pop|clean] [--letterbox 2.39]`

It grades the picture (default `cinematic`: teal shadows, warm highlights, gentle contrast, vignette, fine grain), burns in captions (`pop` = bold yellow Shorts style; `clean` = premium documentary style), cleans and compresses the voice, ducks the music under the narration automatically, mixes ambience and SFX, and normalises to -14 LUFS / -1.5 dBTP (YouTube, TikTok, Reels), H.264 high profile, BT.709, faststart.

`mix.json` lists music pieces (start/end/volume, e.g. playful music until the turn, emotional after; with ducking on, 0.22-0.35 is right), an `ambience` bed for every location (wind, birds, city hum, room tone; 0.08-0.15), and SFX at story times (whoosh on casts and throws, a pop when a marker changes, impacts, a riser into the climax, a hit on the reveal). Sound-design rules are in `references/cinematography.md`.

Finally run the QA checklist at the end of `references/cinematography.md`, look at the `_sheet.jpg`, then hand over the MP4 with a one-paragraph summary of what's in it and anything you'd still improve.
