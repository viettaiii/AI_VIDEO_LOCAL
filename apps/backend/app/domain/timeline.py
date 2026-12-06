"""Scene-based timeline planning (pure logic, no I/O).

Logical tracks: V1 images, V2 overlays (planned), V3 subtitles, A1 voice, A2 music, A3 sfx (planned).
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class SubtitleCue:
    text: str
    start: float  # absolute seconds on the final timeline
    end: float


@dataclass(frozen=True)
class SceneClip:
    index: int
    duration: float
    start: float  # absolute start on the timeline (accounts for transition overlap)
    image_path: str | None
    voice_path: str | None
    subtitles: list[SubtitleCue] = field(default_factory=list)
    is_video: bool = False  # image_path points at a motion clip instead of a still


@dataclass(frozen=True)
class OverlayClip:  # V2
    path: str
    x: int
    y: int
    width: int
    height: int
    start: float
    end: float
    opacity: float


@dataclass(frozen=True)
class SfxClip:  # A3
    path: str
    start: float
    duration: float | None  # None = play the whole file
    volume: float


@dataclass(frozen=True)
class OverlayInput:
    path: str
    x: int
    y: int
    width: int
    height: int
    start: float
    end: float
    opacity: float


@dataclass(frozen=True)
class SfxInput:
    path: str
    start: float
    duration: float | None
    volume: float


@dataclass(frozen=True)
class Timeline:
    clips: list[SceneClip]
    total_duration: float
    transition: str
    transition_duration: float
    music_path: str | None
    music_volume: float
    overlays: list[OverlayClip] = field(default_factory=list)
    sfx: list[SfxClip] = field(default_factory=list)


@dataclass(frozen=True)
class SceneInput:
    duration: float
    image_path: str | None
    voice_path: str | None
    subtitles: list[tuple[str, int, int | None]]  # text, start_ms, end_ms|None
    is_video: bool = False


def split_dialogue(text: str, start_ms: int, window_ms: int) -> list[tuple[str, int, int]]:
    """Blank-line separated blocks become separate cues, timed by text length inside the window."""
    blocks = [b.strip() for b in text.replace("\r\n", "\n").split("\n\n") if b.strip()]
    if len(blocks) < 2:
        return []
    gap = 100
    usable = max(window_ms - gap * (len(blocks) - 1), 100 * len(blocks))
    weights = [max(len(b), 8) for b in blocks]
    out, cursor = [], start_ms
    for b, w in zip(blocks, weights, strict=True):
        length = round(usable * w / sum(weights))
        out.append((b, cursor, cursor + length))
        cursor += length + gap
    return out


def plan_timeline(
    scenes: list[SceneInput],
    transition: str,
    transition_duration: float,
    music_path: str | None,
    music_volume: float,
    subtitles_enabled: bool = True,
    overlays: list[OverlayInput] | None = None,
    sfx: list[SfxInput] | None = None,
) -> Timeline:
    if not scenes:
        raise ValueError("Project has no scenes")
    td = transition_duration if transition == "fade" and len(scenes) > 1 else 0.0
    if td:
        shortest = min(s.duration for s in scenes)
        if td * 2 > shortest + 1e-9:
            raise ValueError(
                f"Transition duration {td}s must be at most half the shortest scene ({shortest}s)"
            )
    clips: list[SceneClip] = []
    cursor = 0.0
    for i, s in enumerate(scenes):
        cues: list[SubtitleCue] = []
        if subtitles_enabled:
            expanded: list[tuple[str, int, int | None]] = []
            for text, start_ms, end_ms in s.subtitles:
                end_for_split = round(s.duration * 1000) if end_ms is None else end_ms
                parts = split_dialogue(text, start_ms, end_for_split - start_ms)
                expanded.extend(parts or [(text, start_ms, end_ms)])
            for text, start_ms, end_ms in expanded:
                if not text.strip():
                    continue
                start = cursor + start_ms / 1000
                end = cursor + (end_ms / 1000 if end_ms is not None else s.duration)
                end = min(end, cursor + s.duration)
                if end > start:
                    cues.append(SubtitleCue(text.strip(), start, end))
        clips.append(SceneClip(i, s.duration, cursor, s.image_path, s.voice_path, cues, s.is_video))
        cursor += s.duration - td
    total = cursor + td  # last scene has no overlap after it
    total = round(total, 3)
    ov_clips: list[OverlayClip] = []
    for o in overlays or []:
        if o.start >= total:
            raise ValueError(f"Overlay starts at {o.start}s, after the video ends ({total}s)")
        if o.end <= o.start:
            raise ValueError("Overlay end must be after its start")
        ov_clips.append(
            OverlayClip(o.path, o.x, o.y, o.width, o.height, o.start, min(o.end, total), o.opacity)
        )
    sfx_clips: list[SfxClip] = []
    for e in sfx or []:
        if e.start >= total:
            raise ValueError(f"Sound effect starts at {e.start}s, after the video ends ({total}s)")
        dur = None if e.duration is None else min(e.duration, total - e.start)
        sfx_clips.append(SfxClip(e.path, e.start, dur, e.volume))
    return Timeline(clips, total, "fade" if td else "none", td, music_path, music_volume, ov_clips, sfx_clips)
