# BGA Production Skill

A reusable Agent Skill for producing beat-synced, story-driven 3D rhythm-game PVs from audio supplied by the user.

中文 / English · Blender · FFmpeg · Python

## What is included

- `bga-production/SKILL.md` — workflow and creative direction.
- `scripts/analyze.py` — local audio onset, tempo candidate, energy and cue analysis.
- `scripts/blender_stage.py` — camera/keyframe bindings and selected-frame CPU rendering.
- `scripts/produce.py` — contact sheets, render benchmarks, resumable output and encoding.
- `scripts/verify.py` — decoded frames, timestamps, camera cues and audio verification.
- `scripts/selftest.py` — one-second silent, original test scene.
- `assets/` and `references/` — configurable job, example camera moves and detailed workflow.

The skill does not generate or retrieve music, include song files, or copy game artwork. The supplied geometry is a simple procedural test scene, not a finished BGA template.

## Use as a skill

Install or copy the entire `bga-production/` directory into the skills directory supported by your Agent Skills client. Keep the directory structure intact. Invoke `$bga-production`, then provide your own audio, visual references, runtime and target quality.

For a manual workflow, read [SKILL.md](bga-production/SKILL.md) and [pipeline reference](bga-production/references/pipeline.md).

## Local smoke test

Requirements: Python 3.10+, NumPy, SciPy, Pillow, Blender 4.3.2 or compatible (only 4.3.2 tested), FFmpeg and ffprobe with H.264/AAC support.

```bash
python3 -m pip install numpy scipy pillow
python3 bga-production/scripts/selftest.py test-bga
```

Use a new directory for the test. It creates a short abstract 3D scene and digital silence locally; no third-party media are downloaded. The test checks frame reuse, a camera cut, decoded video duration and AAC packet preservation.

Two one-second tests passed on Blender 4.3.2 with a 12 fps timeline. The measured target cut quantization was 13 ms in both. These smoke tests verify the pipeline, not the quality or rendering speed of a complex production.

## License

MIT. No third-party audio, illustrations or original PV assets included.
