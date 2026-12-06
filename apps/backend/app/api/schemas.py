from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- channels
class ChannelIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")
    tagline: str = ""
    language: str = "vi"
    market: str = ""
    description: str = ""
    audience: str = ""
    platforms: list[str] = []
    content_pillars: list[str] = []
    visual_style: str = ""
    publishing_settings: str = ""
    notes: str = ""


class ChannelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    tagline: str | None = None
    language: str | None = None
    market: str | None = None
    description: str | None = None
    audience: str | None = None
    platforms: list[str] | None = None
    content_pillars: list[str] | None = None
    visual_style: str | None = None
    publishing_settings: str | None = None
    notes: str | None = None


class ChannelOut(ORM, ChannelIn):
    id: str
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


# ---- projects
class ProjectIn(BaseModel):
    channel_id: str
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    aspect_ratio: Literal["9:16", "16:9", "1:1"] = "9:16"
    width: int | None = None
    height: int | None = None
    fps: int = 30


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    aspect_ratio: Literal["9:16", "16:9", "1:1"] | None = None
    width: int | None = None
    height: int | None = None
    fps: int | None = None
    image_fit: Literal["contain", "cover"] | None = None
    transition: Literal["none", "fade"] | None = None
    transition_duration: float | None = Field(default=None, ge=0.1, le=5)
    subtitles_enabled: bool | None = None
    music_asset_id: str | None = None
    music_volume: float | None = Field(default=None, ge=0, le=2)
    publish_title: str | None = Field(default=None, max_length=300)
    publish_caption: str | None = Field(default=None, max_length=4000)
    publish_hashtags: list[str] | None = None


class SceneOut(ORM):
    id: str
    position: int
    title: str
    duration_seconds: float
    image_asset_id: str | None
    voice_asset_id: str | None
    subtitle_text: str = ""
    review_status: str = "draft"
    review_note: str = ""
    revision: int = 1


class AssetOut(ORM):
    id: str
    kind: str
    original_name: str
    size_bytes: int
    duration_seconds: float | None
    width: int | None
    height: int | None
    created_at: datetime
    missing: bool = False


class ProjectOut(ORM):
    id: str
    channel_id: str
    name: str
    description: str
    aspect_ratio: str
    width: int
    height: int
    fps: int
    image_fit: str
    transition: str
    transition_duration: float
    subtitles_enabled: bool
    music_asset_id: str | None
    music_volume: float
    publish_title: str = ""
    publish_caption: str = ""
    publish_hashtags: list[str] = []
    created_at: datetime
    updated_at: datetime


class PresetIn(BaseModel):
    preset: str


class OverlayIn(BaseModel):
    asset_id: str
    x: int = 0
    y: int = 0
    width: int = Field(default=200, ge=1, le=7680)
    height: int = Field(default=200, ge=1, le=7680)
    start_seconds: float = Field(default=0.0, ge=0)
    end_seconds: float = 3.0
    opacity: float = Field(default=1.0, ge=0, le=1)


class OverlayUpdate(BaseModel):
    asset_id: str | None = None
    x: int | None = None
    y: int | None = None
    width: int | None = Field(default=None, ge=1, le=7680)
    height: int | None = Field(default=None, ge=1, le=7680)
    start_seconds: float | None = Field(default=None, ge=0)
    end_seconds: float | None = None
    opacity: float | None = Field(default=None, ge=0, le=1)


class OverlayOut(ORM, OverlayIn):
    id: str


class SfxIn(BaseModel):
    asset_id: str
    start_seconds: float = Field(default=0.0, ge=0)
    duration_seconds: float | None = None
    volume: float = Field(default=1.0, ge=0, le=4)


class SfxUpdate(BaseModel):
    asset_id: str | None = None
    start_seconds: float | None = Field(default=None, ge=0)
    duration_seconds: float | None = None
    volume: float | None = Field(default=None, ge=0, le=4)


class SfxOut(ORM, SfxIn):
    id: str


class ProjectDetail(ProjectOut):
    scenes: list[SceneOut]
    assets: list[AssetOut]
    overlays: list[OverlayOut] = []
    sound_effects: list[SfxOut] = []


# ---- scenes
class SceneIn(BaseModel):
    title: str = Field(default="", max_length=200)
    duration_seconds: float = 3.0
    image_asset_id: str | None = None
    voice_asset_id: str | None = None
    subtitle_text: str | None = None


class SceneUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    duration_seconds: float | None = None
    image_asset_id: str | None = None
    voice_asset_id: str | None = None
    subtitle_text: str | None = None
    position: int | None = Field(default=None, ge=0)


class SceneReview(BaseModel):
    status: Literal["approved", "rejected", "draft"]
    note: str = Field(default="", max_length=2000)


# ---- tasks
class TaskOut(ORM):
    id: str
    task_type: str
    project_id: str
    status: str
    progress: float
    current_step: str
    message: str
    error: str | None
    output_relative_path: str | None
    settings_snapshot: dict
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class SettingValue(BaseModel):
    value: str = Field(max_length=500)
