# Media Engine

- **FFprobe** inspects every upload (images must be png/mjpeg/webp/bmp with width & height; audio must have an audio stream) and is re-run as a pre-flight before rendering.
- **Timeline** (`domain/timeline.py`): scene-based. Scene start = sum of previous durations minus transition overlaps. `fade` transitions use `xfade`; max transition = half the shortest scene.
- **Filter graph** (`infrastructure/ffmpeg.py`): per scene `scale` + `pad` (contain) or `crop` (cover), `setsar=1`, `fps`; then `concat` or `xfade` chain; subtitles via `subtitles=filename=subs.ass` (ASS written by the app, FFmpeg runs with cwd = temp dir, so no user text or path is embedded in the graph). Audio: `anullsrc` base + each scene voice (`atrim`, `adelay`) + looped music (`volume`) mixed with `amix normalize=0`.
- **Output:** libx264 CRF 20, yuv420p, AAC 192k, `+faststart`, 30 fps default (configurable 1-60), width/height configurable (even, 160-3840).
- Scenes without an image render a black frame. Voice longer than its scene is trimmed.
- Not implemented: overlay track, SFX track, per-scene ken-burns/motion, hardware encoding, preview rendering.
