"""FFmpeg / FFprobe adapter. Only argument arrays are used; no shell is ever involved."""

import json
import logging
import subprocess
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.core.errors import MediaToolError, ValidationFailed
from app.domain.timeline import OverlayClip, SfxClip, Timeline
from app.infrastructure import processes

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProbeResult:
    duration: float | None
    width: int | None
    height: int | None
    has_video: bool
    has_audio: bool
    codec: str | None
    fps: float | None = None
    audio_codec: str | None = None
    pix_fmt: str | None = None


@dataclass(frozen=True)
class RenderSpec:
    timeline: Timeline
    width: int
    height: int
    fps: int
    image_fit: str
    has_subtitles: bool
    ass_filename: str  # relative to the ffmpeg working directory


def _parse_rate(raw: str | None) -> float | None:
    try:
        num, _, den = (raw or "").partition("/")
        return float(num) / float(den or 1) if float(den or 1) else None
    except ValueError:
        return None


class RenderCancelled(Exception):
    pass


class FFmpegAdapter:
    def __init__(self, ffmpeg_path: str = "ffmpeg", ffprobe_path: str = "ffprobe"):
        self.ffmpeg = ffmpeg_path
        self.ffprobe = ffprobe_path

    # ---- environment -------------------------------------------------
    def check(self) -> dict[str, str]:
        info = {}
        for name, exe in (("ffmpeg", self.ffmpeg), ("ffprobe", self.ffprobe)):
            try:
                out = subprocess.run(
                    [exe, "-version"], capture_output=True, text=True, timeout=10, check=True
                )
            except (FileNotFoundError, subprocess.SubprocessError) as exc:
                raise MediaToolError(f"{name} is not available ({exe!r}): {exc}") from exc
            info[name] = out.stdout.splitlines()[0] if out.stdout else "unknown"
        return info

    # ---- probing -----------------------------------------------------
    def probe(self, path: Path) -> ProbeResult:
        args = [
            self.ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            "--",
            str(path),
        ]
        try:
            proc = subprocess.run(args, capture_output=True, text=True, timeout=60)
        except FileNotFoundError as exc:
            raise MediaToolError(f"ffprobe not found ({self.ffprobe!r}). Install FFmpeg.") from exc
        except subprocess.TimeoutExpired as exc:
            raise ValidationFailed("ffprobe timed out inspecting file") from exc
        if proc.returncode != 0:
            raise ValidationFailed(f"Not a readable media file: {proc.stderr.strip()[:300]}")
        data = json.loads(proc.stdout or "{}")
        streams = data.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), None)
        audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
        dur_raw = data.get("format", {}).get("duration")
        try:
            duration = float(dur_raw) if dur_raw not in (None, "N/A") else None
        except ValueError:
            duration = None
        return ProbeResult(
            duration=duration,
            width=video.get("width") if video else None,
            height=video.get("height") if video else None,
            has_video=video is not None,
            has_audio=audio is not None,
            codec=(video or audio or {}).get("codec_name"),
            fps=_parse_rate(video.get("avg_frame_rate")) if video else None,
            audio_codec=audio.get("codec_name") if audio else None,
            pix_fmt=video.get("pix_fmt") if video else None,
        )

    # ---- argument building (pure) -----------------------------------
    def build_render_args(self, spec: RenderSpec, output: Path) -> list[str]:
        tl, w, h, fps = spec.timeline, spec.width, spec.height, spec.fps
        args: list[str] = [self.ffmpeg, "-y", "-hide_banner", "-nostdin", "-loglevel", "error", "-nostats"]
        args += ["-progress", "pipe:1"]
        n = len(tl.clips)

        # video inputs
        for clip in tl.clips:
            if clip.image_path and clip.is_video:
                # motion clip: decoded as-is; the filter graph trims or holds the last frame to fit the scene
                args += ["-i", clip.image_path]
            elif clip.image_path:
                args += [
                    "-loop",
                    "1",
                    "-framerate",
                    str(fps),
                    "-t",
                    f"{clip.duration:.3f}",
                    "-i",
                    clip.image_path,
                ]
            else:
                args += [
                    "-f",
                    "lavfi",
                    "-t",
                    f"{clip.duration:.3f}",
                    "-i",
                    f"color=c=black:s={w}x{h}:r={fps}",
                ]
        next_input = n

        # audio inputs
        args += ["-f", "lavfi", "-t", f"{tl.total_duration:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
        base_idx = next_input
        next_input += 1
        voice_inputs: list[tuple[int, float, float]] = []  # input index, start, duration
        for clip in tl.clips:
            if clip.voice_path:
                args += ["-i", clip.voice_path]
                voice_inputs.append((next_input, clip.start, clip.duration))
                next_input += 1
        music_idx = None
        if tl.music_path:
            args += ["-stream_loop", "-1", "-i", tl.music_path]
            music_idx = next_input
            next_input += 1
        sfx_inputs: list[tuple[int, SfxClip]] = []
        for e in tl.sfx:
            args += ["-i", e.path]
            sfx_inputs.append((next_input, e))
            next_input += 1
        overlay_inputs: list[tuple[int, OverlayClip]] = []
        for o in tl.overlays:
            args += ["-loop", "1", "-framerate", str(fps), "-t", f"{tl.total_duration:.3f}", "-i", o.path]
            overlay_inputs.append((next_input, o))
            next_input += 1

        # filter graph
        f: list[str] = []
        for i, clip in enumerate(tl.clips):
            if spec.image_fit == "cover":
                fit = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
            else:
                fit = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black"
            if clip.is_video:  # constant fps, hold the last frame if shorter than the scene, cut if longer
                pre = f"fps={fps},tpad=stop_mode=clone:stop_duration={clip.duration:.3f},trim=duration={clip.duration:.3f},setpts=PTS-STARTPTS,"
                f.append(f"[{i}:v]{pre}{fit},setsar=1,format=yuv420p[v{i}]")
            else:
                f.append(f"[{i}:v]{fit},setsar=1,fps={fps},format=yuv420p[v{i}]")
        if n == 1:
            last = "v0"
        elif tl.transition == "fade":
            prev = "v0"
            elapsed = tl.clips[0].duration
            for i in range(1, n):
                offset = elapsed - tl.transition_duration
                out = f"x{i}"
                f.append(
                    f"[{prev}][v{i}]xfade=transition=fade:duration={tl.transition_duration:.3f}:offset={offset:.3f}[{out}]"
                )
                elapsed += tl.clips[i].duration - tl.transition_duration
                prev = out
            last = prev
        else:
            joined = "".join(f"[v{i}]" for i in range(n))
            f.append(f"{joined}concat=n={n}:v=1:a=0[vcat]")
            last = "vcat"
        for j, (idx, o) in enumerate(overlay_inputs):  # V2 sits above V1, below subtitles (V3)
            alpha = f",colorchannelmixer=aa={o.opacity:.3f}" if o.opacity < 1 else ""
            f.append(f"[{idx}:v]scale={o.width}:{o.height},format=rgba{alpha}[ov{j}]")
            f.append(
                f"[{last}][ov{j}]overlay=x={o.x}:y={o.y}:format=auto:"
                f"enable='between(t,{o.start:.3f},{o.end:.3f})'[o{j}]"
            )
            last = f"o{j}"
        if spec.has_subtitles:
            f.append(f"[{last}]subtitles=filename={spec.ass_filename}[vout]")
            last = "vout"

        mix_labels = ["[abase]"]
        f.append(f"[{base_idx}:a]aresample=44100,aformat=channel_layouts=stereo[abase]")
        for k, (idx, start, dur) in enumerate(voice_inputs):
            ms = round(start * 1000)
            f.append(
                f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{dur:.3f},"
                f"asetpts=PTS-STARTPTS,adelay={ms}:all=1[av{k}]"
            )
            mix_labels.append(f"[av{k}]")
        if music_idx is not None:
            f.append(
                f"[{music_idx}:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{tl.total_duration:.3f},"
                f"asetpts=PTS-STARTPTS,volume={tl.music_volume:.3f}[amusic]"
            )
            mix_labels.append("[amusic]")
        for k, (idx, e) in enumerate(sfx_inputs):
            trim = f"atrim=0:{e.duration:.3f}," if e.duration is not None else ""
            f.append(
                f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,{trim}"
                f"asetpts=PTS-STARTPTS,volume={e.volume:.3f},adelay={round(e.start * 1000)}:all=1[asfx{k}]"
            )
            mix_labels.append(f"[asfx{k}]")
        # normalize=0 keeps relative levels; the limiter prevents clipping when tracks add up
        f.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
            "alimiter=limit=0.95[aout]"
        )

        args += ["-filter_complex", ";".join(f), "-map", f"[{last}]", "-map", "[aout]"]
        args += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(fps)]
        args += ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{tl.total_duration:.3f}"]
        args += ["-f", "mp4", str(output)]
        self._validate_args(args)
        return args

    @staticmethod
    def _validate_args(args: list[str]) -> None:
        if not all(isinstance(a, str) and "\x00" not in a for a in args):
            raise ValidationFailed("Invalid FFmpeg arguments")

    # ---- execution ---------------------------------------------------
    def run_render(
        self,
        args: list[str],
        total_duration: float,
        cwd: Path,
        on_progress: Callable[[float], None],
        cancel: threading.Event,
        stall_timeout: float = 120.0,
    ) -> None:
        self._validate_args(args)
        try:
            proc = subprocess.Popen(  # noqa: S603 - argument list, shell=False
                args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, shell=False
            )
        except FileNotFoundError as exc:
            raise MediaToolError(f"ffmpeg not found ({self.ffmpeg!r}). Install FFmpeg.") from exc
        processes.register(proc)

        err_tail: deque[str] = deque(maxlen=40)

        def _drain_stderr() -> None:
            assert proc.stderr is not None
            for line in proc.stderr:
                err_tail.append(line.rstrip())

        t = threading.Thread(target=_drain_stderr, daemon=True)
        t.start()
        last_activity = [time.monotonic()]
        stalled = threading.Event()
        done = threading.Event()

        def _watchdog() -> None:  # a decoder stuck on corrupt input emits no progress at all
            while not done.wait(1.0):
                if cancel.is_set() or time.monotonic() - last_activity[0] > stall_timeout:
                    if not cancel.is_set():
                        stalled.set()
                    proc.kill()
                    return

        threading.Thread(target=_watchdog, daemon=True).start()
        assert proc.stdout is not None
        try:
            for line in proc.stdout:
                last_activity[0] = time.monotonic()
                if cancel.is_set():
                    proc.terminate()
                    break
                key, _, value = line.strip().partition("=")
                if key == "out_time_us" and value.lstrip("-").isdigit() and total_duration > 0:
                    on_progress(min(99.0, max(0.0, int(value) / 1_000_000 / total_duration * 100)))
            try:
                proc.wait(timeout=30 if cancel.is_set() else None)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        finally:
            done.set()
            if proc.poll() is None:
                proc.kill()
            processes.unregister(proc)
            t.join(timeout=2)
        if cancel.is_set():
            raise RenderCancelled()
        if stalled.is_set():
            raise MediaToolError(
                f"FFmpeg stalled (no progress for {stall_timeout:.0f}s); an input file is probably corrupt. "
                + " | ".join(list(err_tail)[-3:])
            )
        if proc.returncode != 0:
            raise MediaToolError("FFmpeg failed: " + " | ".join(list(err_tail)[-8:]))
