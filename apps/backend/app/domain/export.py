"""Export presets and quality checks for a finished render (pure logic)."""

from dataclasses import dataclass

# Technical targets of the channel's vertical short format. recommended_max_seconds is the channel's own
# guideline (45-90 s experiments), not a claim about any platform's limit.
EXPORT_PRESETS: dict[str, dict] = {
    "vertical_short": {
        "label": "Vertical short (TikTok / Reels / Shorts)",
        "aspect_ratio": "9:16",
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "recommended_max_seconds": 90,
    },
    "horizontal": {
        "label": "Horizontal (YouTube / Facebook)",
        "aspect_ratio": "16:9",
        "width": 1920,
        "height": 1080,
        "fps": 30,
        "recommended_max_seconds": 600,
    },
}


@dataclass(frozen=True)
class Check:
    key: str
    label: str
    ok: bool
    detail: str = ""


def qc_checks(
    *,
    width: int | None,
    height: int | None,
    fps: float | None,
    duration: float | None,
    video_codec: str | None,
    audio_codec: str | None,
    pix_fmt: str | None,
    expected_w: int,
    expected_h: int,
    expected_fps: int,
    expected_duration: float,
    max_seconds: float | None,
) -> list[Check]:
    dur_ok = duration is not None and abs(duration - expected_duration) <= max(0.3, expected_duration * 0.02)
    return [
        Check(
            "size",
            "Resolution matches project",
            (width, height) == (expected_w, expected_h),
            f"{width}x{height}",
        ),
        Check(
            "fps", "Frame rate matches project", fps is not None and abs(fps - expected_fps) < 0.5, f"{fps}"
        ),
        Check("video", "Video is H.264", video_codec == "h264", str(video_codec)),
        Check("pix", "Pixel format is yuv420p (plays everywhere)", pix_fmt == "yuv420p", str(pix_fmt)),
        Check("audio", "Audio track is AAC", audio_codec == "aac", str(audio_codec)),
        Check("duration", "Length matches the timeline", dur_ok, f"{duration}s vs {expected_duration}s"),
        Check(
            "length_guideline",
            "Within recommended length",
            max_seconds is None or (duration is not None and duration <= max_seconds),
            f"max {max_seconds}s" if max_seconds else "",
        ),
    ]
