# The Last Light

A 46-second 9:16 animated Short made with the `blender-story-shorts` skill: in a world where every lantern holds one night of light, Theo saves his, and it's the only light left when a child is lost in the fog.

- `script.md`: narration, cast, shot list.
- `vo.mp3`, `vo_timing.json`: free Kokoro voice (bm_george) with a 0.8 s pause before the climax line.
- `story.py`: the whole film as a Blender script (14 shots).
- `mix.json` + `audio/make_audio.sh`: synthesized ambience, SFX and music pads (run the script to regenerate the .wav files).

Build and render (draft quality, half size, as used here on a 4-core CPU without GPU, about 10 s per frame):

```bash
blender -b --factory-startup -P story.py -- out_draft preview --quality draft
```

Finish (upscale, grade, captions, mastered audio):

```bash
python ../../blender-story-shorts/scripts/finish.py out_draft the_last_light.mp4 --vo vo.mp3 --timing vo_timing.json --mix mix.json --fps 24 --scale 1080x1920 --sheet
```

With a GPU, render `final --quality cinematic` (full 1080x1920) instead.
