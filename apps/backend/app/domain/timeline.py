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
            for text, start_ms, end_ms in s.subtitles:
                if not text.strip():
                    continue
                start = cursor + start_ms / 1000
                end = cursor + (end_ms / 1000 if end_ms is not None else s.duration)
                end = min(end, cursor + s.duration)
                if end > start:
                    cues.append(SubtitleCue(text.strip(), start, end))
        clips.append(SceneClip(i, s.duration, cursor, s.image_path, s.voice_path, cues))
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
