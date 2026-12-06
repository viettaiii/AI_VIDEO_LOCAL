"""Export presets and validation (pure logic)."""

ASPECT_PRESETS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
}
TRANSITIONS = ("none", "fade")
MIN_DIM, MAX_DIM = 160, 3840
MIN_FPS, MAX_FPS = 1, 60
MIN_SCENE_SECONDS, MAX_SCENE_SECONDS = 0.5, 600.0


def preset_resolution(aspect_ratio: str) -> tuple[int, int]:
    try:
        return ASPECT_PRESETS[aspect_ratio]
    except KeyError as exc:
        raise ValueError(f"Unsupported aspect ratio {aspect_ratio!r}") from exc
