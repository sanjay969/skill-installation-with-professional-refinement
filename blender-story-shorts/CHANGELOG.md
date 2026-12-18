# Changelog

## Pro edition
- Quality presets: `draft`, `cinematic` (default: Eevee ray tracing, GI, soft shadows, volumetrics, motion blur, bloom), `realistic` (Cycles + OpenImageDenoise, GPU auto-detected). `--quality` on the command line.
- Film-grammar camera: `frame()` (shot sizes, angles, moves, rule-of-thirds headroom, look room) and `two_shot()`; `shot()` gains handheld `shake` and `lens_to` zooms.
- Lighting: `sky(time=...)` presets (golden, morning, noon, overcast, blue_hour, night), shadowless sky fill, `light_rig()` three-point lighting per shot, `area_light()`.
- Atmosphere: `atmosphere()` aerial-perspective haze (volume box, Eevee-safe), `fog_volume()` ground mist.
- Realistic procedural ground materials (grass, snow, dirt, sand, asphalt, stone, water) and `scatter()` for natural clutter.
- Motion blur that never smears across hard cuts.
- `finish.py`: cinematic/natural/punchy grades, film grain, vignette, letterbox, music ducking under narration, ambience beds, looping music, two-pass -14 LUFS loudness mastering, BT.709 tags, faststart.
- `captions.py`: new `clean` documentary caption style; letterbox-aware placement.
- `stills.py`: labelled contact sheet, `--full` final-quality stills.
- Fixes: Blender 5 sky type, 2D positions accepted by `pose()` / `walk_to()`.
- New `references/cinematography.md`: shot grammar, lighting, realism checklist, sound design, final QA.
