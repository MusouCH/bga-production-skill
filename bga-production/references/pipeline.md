# Pipeline reference

## Project layout (example)
```
my-pv/
  input.wav          # only the audio supplied by the user
  scene.blend         # newly authored Blender scene, with real camera objects
  job.json           # copy from assets/job.json
  timing/            # analyze.py output; edit cues.csv before rendering
  moves.csv          # optional new camera tracks
  work/              # generated caches; not source assets
```

Run all commands from the project directory, using the absolute path to the skill scripts. Do not overwrite the user's source. Python dependencies: numpy, scipy, Pillow. Blender 4.3.2, ffmpeg and ffprobe (libx264, AAC support) must be available on PATH. The scripts are offline; install dependencies only in an authorized environment. Use a fresh empty directory for selftest.py.

## Config fields
`blend`, `audio`, `timing`, `output` and optional `moves` resolve relative to job.json. An absent audio key produces a silent picture; a timing.json is still mandatory. For a silent test use the bundled selftest (a second of digital silence) or generate timeline metadata from an authorized input. Set `demo:true` only for the abstract diagnostic scene, not production.

`width` and `height` are positive even pixels; `samples` is CPU Cycles samples; `denoise` toggles denoising, `threads` is Blender thread count (0 = automatic). `preview_size` is contact sheet render resolution; `keyframes` optionally lists 1-based preview frame numbers. `bench_starts` lists 1-based starting frames for short contiguous test bursts; `burst` is the number of frames per burst. Use diverse costly and ordinary segments, not just the opening.

`crf` and `preset` control H.264 quality/speed. `copy_aac:true` is only appropriate when the supplied audio already is AAC with compatible timeline/container and packet preservation is required; otherwise AAC encode. `pulse_light` optionally names an existing light object; `pulse_gain` scales its energy transient; use only where artistically motivated. Increment `revision` deliberately if local scene dependencies change in ways not reflected by the input blend checksum.

## CSV contracts
`cues.csv` columns: `second,camera,event`. Start at 0, increase by at least one output frame after rounding, and use actual camera object names. Each event is a short marker label. There is no duplicate final endpoint row; the last cue applies through the end of the clip.

`moves.csv` columns: `camera,second,x,y,z,aim_x,aim_y,aim_z,lens_mm,roll_deg`. Seconds are aligned to the timeline; coordinate units are scene units, lens mm, roll degrees. Choose fresh camera names not present in the input .blend. Each camera needs intentional keyframes around its shot, including the beginning/end of continuous movements, and a target distinct from its position. Edit Blender animation curves for more advanced motion. The bundled moves.csv is for the one-second diagnostic only.

## Rendering & cache
`contact` makes a low-resolution contact sheet; `bench` renders selected full-quality frames, assembles a short test and writes a JSON estimated full clip time/disk requirement; `bake` saves a derived timeline.blend and camera bindings; `render` produces full H.264 picture and optional master with the supplied audio. The bench estimate is a guide, not a deadline. The cache directory derives from config, scene and script hashes, so bench and render share compatible frames. PNG frames and render.csv record completed frames. Never delete the only good cache on interruption. Changing scene or inputs causes new cache entries. Inspect the logged camera switches and decoded video, not just the script exit code.

The baked timeline contains visual animation, not a promise of packaged audio; maintain the original user-provided audio and cue files next to the project for the mux workflow. Verify all relative paths, pack any allowed external visual dependencies yourself, and exclude unauthorized assets, absolute paths, old media and intermediate frames from delivery.

## Delivery
```
python3 "$SKILL/scripts/verify.py" final.mp4 timing --audio input.wav --log work/HASH/render.csv
```
Use `--copy-aac` only when the original compatible AAC audio was stream-copied. This validates decoded frame count, timestamp drift, cut quantization, camera records, audio duration, optional AAC packet identity and full decoding. It does not certify aesthetics or licensing.

Keep the master unchanged. If asked for lightweight online playback, transcode separately, e.g.:
```
ffmpeg -i final.mp4 -vf scale=-2:720 -c:v libx264 -crf 25 -preset fast -maxrate 1050k -bufsize 2100k -pix_fmt yuv420p -c:a copy -movflags +faststart preview-720p.mp4
```
Check size, duration, encoding and playback before returning a file. Choose quality and size for the platform, and never publish or change sharing without user authorization.
