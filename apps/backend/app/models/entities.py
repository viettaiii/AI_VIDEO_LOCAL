from datetime import datetime

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import UTCDateTime, new_id, utcnow


class Timestamped:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class Channel(Base, Timestamped):
    __tablename__ = "channels"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    audience: Mapped[str] = mapped_column(Text, default="")
    platforms: Mapped[list] = mapped_column(JSON, default=list)
    content_pillars: Mapped[list] = mapped_column(JSON, default=list)
    visual_style: Mapped[str] = mapped_column(Text, default="")
    publishing_settings: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")  # channel-specific documentation
    slug: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    tagline: Mapped[str] = mapped_column(String(300), default="")
    language: Mapped[str] = mapped_column(String(16), default="vi")
    market: Mapped[str] = mapped_column(String(64), default="")
    avatar_reference_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    projects: Mapped[list["Project"]] = relationship(back_populates="channel")


class Project(Base, Timestamped):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    channel_id: Mapped[str] = mapped_column(ForeignKey("channels.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    aspect_ratio: Mapped[str] = mapped_column(String(8), default="9:16")
    width: Mapped[int] = mapped_column(Integer, default=1080)
    height: Mapped[int] = mapped_column(Integer, default=1920)
    fps: Mapped[int] = mapped_column(Integer, default=30)
    image_fit: Mapped[str] = mapped_column(String(8), default="contain")  # contain | cover
    transition: Mapped[str] = mapped_column(String(16), default="none")  # none | fade
    transition_duration: Mapped[float] = mapped_column(Float, default=0.5)
    subtitles_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    # Plain column (no FK) to avoid a projects<->media_assets FK cycle; validated in the service layer.
    music_asset_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    music_volume: Mapped[float] = mapped_column(Float, default=0.25)
    publish_title: Mapped[str] = mapped_column(String(300), default="", server_default="")
    publish_caption: Mapped[str] = mapped_column(Text, default="", server_default="")
    publish_hashtags: Mapped[list] = mapped_column(JSON, default=list)
    channel: Mapped[Channel] = relationship(back_populates="projects")
    scenes: Mapped[list["Scene"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", order_by="Scene.position"
    )
    assets: Mapped[list["MediaAsset"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", foreign_keys="MediaAsset.project_id"
    )
    overlays: Mapped[list["Overlay"]] = relationship(
        cascade="all, delete-orphan", order_by="Overlay.start_seconds"
    )
    sound_effects: Mapped[list["SoundEffect"]] = relationship(
        cascade="all, delete-orphan", order_by="SoundEffect.start_seconds"
    )


class MediaAsset(Base):
    __tablename__ = "media_assets"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))  # image | audio
    original_name: Mapped[str] = mapped_column(String(255))
    stored_name: Mapped[str] = mapped_column(String(255))
    relative_path: Mapped[str] = mapped_column(String(512))  # relative to workspace root
    size_bytes: Mapped[int] = mapped_column(Integer)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    project: Mapped[Project] = relationship(back_populates="assets", foreign_keys=[project_id])


class Scene(Base, Timestamped):
    __tablename__ = "scenes"
    __table_args__ = (Index("ix_scenes_project_position", "project_id", "position"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200), default="")
    duration_seconds: Mapped[float] = mapped_column(Float, default=3.0)
    image_asset_id: Mapped[str | None] = mapped_column(
        ForeignKey("media_assets.id", ondelete="SET NULL"), nullable=True
    )
    voice_asset_id: Mapped[str | None] = mapped_column(
        ForeignKey("media_assets.id", ondelete="SET NULL"), nullable=True
    )
    review_status: Mapped[str] = mapped_column(String(16), default="draft", server_default="draft")
    review_note: Mapped[str] = mapped_column(Text, default="", server_default="")
    revision: Mapped[int] = mapped_column(
        Integer, default=1, server_default="1"
    )  # bumps when the visual changes
    project: Mapped[Project] = relationship(back_populates="scenes")
    subtitles: Mapped[list["Subtitle"]] = relationship(
        back_populates="scene", cascade="all, delete-orphan", order_by="Subtitle.start_ms"
    )


class Overlay(Base):
    """V2 track: an image placed over the video for a time range."""

    __tablename__ = "overlays"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("media_assets.id", ondelete="RESTRICT"))
    x: Mapped[int] = mapped_column(Integer, default=0)
    y: Mapped[int] = mapped_column(Integer, default=0)
    width: Mapped[int] = mapped_column(Integer, default=200)
    height: Mapped[int] = mapped_column(Integer, default=200)
    start_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    end_seconds: Mapped[float] = mapped_column(Float, default=3.0)
    opacity: Mapped[float] = mapped_column(Float, default=1.0)


class SoundEffect(Base):
    """A3 track: an audio clip triggered at a point on the timeline."""

    __tablename__ = "sound_effects"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("media_assets.id", ondelete="RESTRICT"))
    start_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)  # null = whole file
    volume: Mapped[float] = mapped_column(Float, default=1.0)


class Subtitle(Base):
    __tablename__ = "subtitles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    scene_id: Mapped[str] = mapped_column(ForeignKey("scenes.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)
    start_ms: Mapped[int] = mapped_column(Integer, default=0)  # offset within scene
    end_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)  # null = until scene end
    scene: Mapped[Scene] = relationship(back_populates="subtitles")


class RenderTask(Base):
    __tablename__ = "render_tasks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_type: Mapped[str] = mapped_column(String(32), default="render")
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="PENDING", index=True)
    progress: Mapped[float] = mapped_column(Float, default=0.0)  # 0..100
    current_step: Mapped[str] = mapped_column(String(200), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_relative_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    settings_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class AppSetting(Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)
