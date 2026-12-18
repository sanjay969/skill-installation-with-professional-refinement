# Cinematography, realism and sound: making it look professional

The kit can render anything; this file is about what to render. Use it when writing the shot list (step 1), when
writing `story.py` (step 4) and when judging stills (step 5).

## 1. Story structure and pacing (Shorts)

- **Hook in the first 1.5 s.** Open on motion or an impossible image, never an empty establishing shot. The first
  narration line should state the rule of the world or a question the viewer needs answered.
- **Shot length:** 1.5-3.5 s for a Short (cut on every line, split long lines), 3-6 s for landscape storytelling.
  Speed up the cutting into the climax, then hold the longest, stillest shot on the emotional beat.
- **Three-act arc in 50 s:** world + rule (0-10 s) → complication and stakes (10-30 s) → climax and cost (30-42 s)
  → resolution and a line that echoes the opening (42-50 s). A loopable last shot (ending where it began) helps
  replays.
- **Silence is a tool:** add 0.6-1.2 s gaps in the voiceover before the climax line and after the twist (SKILL.md
  step 2 shows how). Let the music or a single SFX carry those gaps.

## 2. Shot grammar

| Size (`frame(size=...)`) | Use it for |
|---|---|
| `extreme_wide` | opening a new location, the scale of the world, endings (crane up and away) |
| `wide` | geography: who is where, action across the set |
| `full` | body language, walks, physical comedy, pushes, falls |
| `medium` | talking, reactions in groups |
| `medium_close` | dialogue singles, decisions |
| `close` | emotion, realisation, the moment before the climax |
| `extreme_close` | an object, the head marker, eyes, a hand on a button |

- **Never cut between two shots of the same size and angle** (a jump cut). Change size by at least one step,
  or the angle by 30 degrees or more.
- **Pattern per scene:** establish (wide) → work in (full/medium) → peak (close) → release (wide/crane). Re-establish
  with a wide whenever the location or the geography changes.
- **180-degree rule:** in a conversation or confrontation the camera stays on one side of the line between the two
  characters. With `two_shot(..., side=+1)` keep `+1` for the whole scene; singles then use `frame(side=+35)` for
  one character and `frame(side=-35)` for the other (mirror angles), or over-the-shoulder with `side=±150`.
- **Screen direction:** a character travelling left-to-right keeps doing so across cuts, or the audience thinks they
  turned back. Pick the camera side for walks/chases from the direction of travel.
- **Angle = power:** `low` / `worm` makes a hero or a threat big; `high` / `bird` makes a character small, lost or
  defeated. Eye level is neutral; use it for most dialogue.
- **Look room / lead:** `lead=0.1-0.25` slides the subject off-centre so there is space in the direction they face.
  For a character walking, leave room in front of them; leaving room behind feels like something is following.
- **Headroom:** `frame()` puts the eyes on the upper third. In 9:16 that also keeps faces clear of the caption zone
  (lower middle) and the platform UI (right edge and bottom 20%). Keep key action out of the bottom fifth.
- **Lenses:** wide (24-28) for space and energy, used close to the subject only for comedy (distortion); normal
  (35-40) for most shots; long (65-85) to compress the background and isolate faces. Long lens + shallow f-stop
  (1.6-2.2) = cinematic close-up; wide f-stops (5.6-8) for landscapes so everything is sharp.

## 3. Camera movement

- Every shot has a reason to move; if it has none, it still breathes: `shake=0.006-0.01` on a static shot.
- `move="push"` (slow dolly in): building tension, realisation, importance. The default for dialogue.
- `move="pull"`: reveal (pull back to show what the character sees, or how alone they are).
- `move="truck"`: travelling with a walk or along a line of characters.
- `move="orbit"`: heroic moments, transformations, spell casting.
- `move="crane_up"`: endings, "the world goes on" moments; `crane_down`: arriving in a new place.
- Handheld `shake`: 0.006-0.012 subtle realism, 0.02-0.04 tension/chase, 0.06-0.1 for a single impact shot.
  Never shake an extreme wide much (it reads as earthquake) and never combine heavy shake with a long lens.
- Speed: move 5-15% of the subject distance per shot. Fast moves are for action beats only.
- `lens_to` slow zoom (e.g. 35 → 45 over a shot) feels documentary; a dolly in combined with a zoom out
  (`shot(...)` with the camera moving in and `lens_to` shorter) is the vertigo effect for shock beats.

## 4. Lighting

- **Pick a time of day per location** with `sky(time=...)`: `golden` (warm, emotional, the default), `morning`
  (fresh, hopeful), `noon` (flat, use sparingly), `overcast` (soft, sad, realistic), `blue_hour` (magic, calm,
  pair with warm practicals), `night` (needs practicals: lamps, windows, fire, the head markers).
- **Backlight wins.** Put the sun behind or beside the subject relative to the camera (`sun_heading`) for rim
  light and long shadows; front sun flattens everything. Check this per location from the main camera side.
- **Close-ups get a light rig:** `light_rig(face_pos, cam_pos, t0, t1)` adds a soft key 45 degrees off camera, a
  cool rim that separates the silhouette from the background, and a weak fill, only for that shot. Warm key +
  cool rim (the default) is the classic film look; flip it (cool key, warm rim) for night scenes lit by fire.
- **Practicals:** every visible lamp, window, fire or screen should emit (`mat(..., emit=..., strength=...)`) and have
  a matching `point_light` nearby; otherwise the source looks painted on.
- **Colour contrast:** keep the hero's dominant colour away from the background colour (orange jacket vs. blue
  snow; red coat vs. green park). The cinematic grade pushes teal/orange, so warm characters on cool
  environments pop for free.
- **Motivated changes:** when the story turns, change the light (sun colour keyed toward red, `SKY['mix']` toward
  a tint, haze density up, a marker going dark). Viewers feel it before they notice it.

## 5. Realism checklist (run it on every contact sheet)

1. **Depth:** foreground element (branch, fence, out-of-focus prop) in some shots; midground action; background
   fading into haze. `sky(..., haze=0.003-0.006)` on every exterior.
2. **No empty world:** clutter with `scatter()` (trees, rocks, bushes in 2-3 sizes), leave clearings for the action
   and `avoid=` the camera paths. Landscape frames: `ground(size=600+)`, nothing ends at a visible edge.
3. **Surfaces:** never a flat single-colour ground; use the procedural materials (macro colour variation + fine
   roughness + bump). Props from Forge/Sketchfab should have roughness variation, not plastic shine.
4. **Contact:** feet on the ground (no floating, no sinking), hands on what they touch (`pusher_root`),
   bottoms on seats (`sit_root`). Shadows under every object; zoom into crops to check.
5. **Scale:** doors ~2.1 m, kids 1.0-1.6 m, adults 1.7-1.85 m, lamps 3.5 m. One wrong-scale prop breaks the world.
6. **Motion:** `act(..., offset=)` so groups never move in sync; blends of 0.2-0.35 s between clips; no character
   frozen in a T-pose or holding the last frame of a one-shot for seconds; idle characters keep breathing (Idle_Loop).
7. **Camera physics:** motion blur on (cinematic/realistic presets), depth of field on close-ups, small shake.
8. **Atmosphere and weather:** dust/snow/petals with `falling()`, ground mist with `fog_volume()` at dawn,
   sparks/embers near fire. Small particles (metres!) and few of them.
9. **Light continuity:** the sun comes from the same side within one location across all its shots.
10. **Grade and grain:** finish with `--grade cinematic` (or `natural` for realism, `punchy` for kids' cartoons).

## 6. Sound design (half of "professional")

- **Layers:** narration (clean, compressed: done by `finish.py`) > music (ducked automatically) > SFX > ambience bed.
- **Ambience under every location**, always (wind, birds, distant city, crowd murmur, room tone, crackling fire),
  0.08-0.15 in `mix.json` `ambience`. Swap it at location cuts.
- **SFX on every visible action:** footsteps on key walks, whooshes on fast camera moves and throws, impacts on
  falls and hits (0.7-0.9), a soft pop/chime when a marker changes, cloth rustle when a character sits.
  Put SFX 1-2 frames *before* the visual impact; it feels in sync that way.
- **Music arc:** a light, curious cue for the setup; cut or drop out entirely 0.5 s before the climax line; an
  emotional or epic cue for the payoff. A riser into the climax and a sub-boom / hit on the reveal.
- **Loudness:** `finish.py` masters to -14 LUFS integrated, -1.5 dBTP. Don't push volumes in `mix.json` above 1.0
  to make things "louder"; balance them relative to each other.

## 7. Captions

- `--cap-style pop` (bold yellow highlight, 1-3 words, uppercase): energetic Shorts, comedy, kids.
- `--cap-style clean` (sentence case, white, soft shadow, 2-4 words): emotional stories, documentary tone,
  landscape videos, anything that should feel premium.
- Mark emphasis words in `script.md` with `*asterisks*` (voiceover scripts read them) and keep lines short so
  caption chunks don't wrap.

## 8. Final QA before handing over

- [ ] Hook: something moves and the premise is clear within 1.5 s.
- [ ] Every shot: correct subject in focus, eyes on the upper third, nothing important under the captions or UI.
- [ ] No jump cuts, no 180-degree line crossing, screen direction consistent.
- [ ] No floating/sinking feet, no hands through props, no characters inside each other or the camera.
- [ ] No world edge, no empty sky band, haze on every exterior, clutter in every location.
- [ ] Lighting consistent per location; close-ups have rim light.
- [ ] Audio: voice always clearly on top, music ducked, ambience present, SFX on impacts, no clipping
      (`finish.py` prints the loudness), music ends on a phrase or fades, not mid-note.
- [ ] Captions in sync and readable; final MP4 plays from start to end without black or repeated frames.
- [ ] Hand over with a short summary and an honest list of what you'd still improve.
