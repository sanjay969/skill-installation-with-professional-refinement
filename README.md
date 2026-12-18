# skill-installation-with-professional-refinement

**blender-story-shorts (Pro edition)**: a Claude Code skill that makes narrated 3D animated story videos (YouTube Shorts, TikTok, Reels, landscape YouTube) automatically in Blender. It covers the whole pipeline: script → voiceover with word timings → characters, sets and animation → camera → render → colour grade, captions and a mastered soundtrack.

This version upgrades the original skill for a more professional, realistic result. See [`blender-story-shorts/CHANGELOG.md`](blender-story-shorts/CHANGELOG.md) for the full list:

- Render presets: `cinematic` (Eevee ray tracing, motion blur; the default), `realistic` (Cycles, photoreal) and `draft`.
- Film-grammar camera helpers (`frame()`, `two_shot()`), handheld shake, slow zooms.
- Time-of-day lighting, three-point light rigs for close-ups, distance haze, ground fog.
- Realistic ground materials and natural scattering of trees, rocks and bushes.
- Finishing: colour grades, film grain, music that dips under the narration, background ambience, -14 LUFS loudness, two caption styles.
- A cinematography, realism and sound-design guide in `references/cinematography.md`.

## Install

Copy the `blender-story-shorts` folder into your skills folder (`~/.claude/skills/`), or zip it and upload the zip in Claude's skills settings. Then ask Claude for an animated story short.

Requirements: Blender 4.4+ (tested on 5.0), ffmpeg, Python 3.10–3.12 for the free local voice. Eevee needs a GPU; on a machine without one, use `--quality realistic` (Cycles on CPU, slow).

The bundled animations (`assets/animations/UAL1_Standard.glb`) are the CC0 Quaternius Universal Animation Library; see `UAL_LICENSE.txt`.
