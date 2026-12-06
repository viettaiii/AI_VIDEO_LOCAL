"""Channel ecosystem: brand, pillars, series, characters, world, episodes (Master Task 03)."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import UTCDateTime, new_id, utcnow
from app.models.entities import Timestamped


def _id() -> Mapped[str]:
    return mapped_column(String(36), primary_key=True, default=new_id)


def _fk(table: str, *, nullable: bool = False, ondelete: str = "CASCADE", index: bool = True):
    return mapped_column(ForeignKey(f"{table}.id", ondelete=ondelete), nullable=nullable, index=index)


class ChannelBrandIdentity(Base):
    """Versioned: every update inserts a new row; exactly one row per channel has is_current."""

    __tablename__ = "channel_brand_identities"
    __table_args__ = (UniqueConstraint("channel_id", "version"),)
    id: Mapped[str] = _id()
    channel_id: Mapped[str] = _fk("channels")
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)
    positioning: Mapped[str] = mapped_column(Text, default="")
    personality: Mapped[list] = mapped_column(JSON, default=list)
    brand_voice: Mapped[str] = mapped_column(Text, default="")
    tone_of_voice: Mapped[str] = mapped_column(Text, default="")
    brand_story: Mapped[str] = mapped_column(Text, default="")
    color_palette: Mapped[list] = mapped_column(JSON, default=list)  # [{name, hex, role}]
    typography: Mapped[str] = mapped_column(Text, default="")
    visual_rules: Mapped[str] = mapped_column(Text, default="")
    logo_direction: Mapped[str] = mapped_column(Text, default="")
    avatar_direction: Mapped[str] = mapped_column(Text, default="")
    banner_direction: Mapped[str] = mapped_column(Text, default="")
    intro_outro_direction: Mapped[str] = mapped_column(Text, default="")
    logo_status: Mapped[str] = mapped_column(String(16), default="draft")  # draft | in_review | approved
    avatar_status: Mapped[str] = mapped_column(String(16), default="draft")
    banner_status: Mapped[str] = mapped_column(String(16), default="draft")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ContentPillar(Base, Timestamped):
    __tablename__ = "content_pillars"
    __table_args__ = (UniqueConstraint("channel_id", "slug"),)
    id: Mapped[str] = _id()
    channel_id: Mapped[str] = _fk("channels")
    slug: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    objective: Mapped[str] = mapped_column(Text, default="")
    audience: Mapped[str] = mapped_column(Text, default="")
    themes: Mapped[list] = mapped_column(JSON, default=list)
    storytelling_formula: Mapped[str] = mapped_column(Text, default="")
    examples: Mapped[list] = mapped_column(JSON, default=list)
    frequency: Mapped[str] = mapped_column(String(200), default="")
    series_potential: Mapped[str] = mapped_column(Text, default="")
    position: Mapped[int] = mapped_column(Integer, default=0)
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class ChannelPlatformAccount(Base, Timestamped):
    __tablename__ = "channel_platform_accounts"
    __table_args__ = (UniqueConstraint("channel_id", "platform"),)
    id: Mapped[str] = _id()
    channel_id: Mapped[str] = _fk("channels")
    platform: Mapped[str] = mapped_column(String(32))  # tiktok | youtube | facebook | other
    username: Mapped[str] = mapped_column(String(100), default="")
    platform_user_id: Mapped[str | None] = mapped_column(String(100), nullable=True)  # never invented
    profile_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default="proposed"
    )  # proposed | claimed | verified | unavailable


class Series(Base, Timestamped):
    __tablename__ = "series"
    __table_args__ = (UniqueConstraint("channel_id", "slug"),)
    id: Mapped[str] = _id()
    channel_id: Mapped[str] = _fk("channels")
    slug: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    tagline: Mapped[str] = mapped_column(String(300), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    world_setting: Mapped[str] = mapped_column(Text, default="")
    target_audience: Mapped[str] = mapped_column(Text, default="")
    format: Mapped[str] = mapped_column(String(16), default="short")  # short | mid | long
    status: Mapped[str] = mapped_column(String(16), default="active")
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class Character(Base, Timestamped):
    __tablename__ = "characters"
    __table_args__ = (UniqueConstraint("channel_id", "code"),)
    id: Mapped[str] = _id()
    channel_id: Mapped[str] = _fk("channels")
    code: Mapped[str] = mapped_column(String(64))  # e.g. ua_hay_host
    display_name: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(Text, default="")
    gender: Mapped[str] = mapped_column(String(16), default="")
    age_range: Mapped[str] = mapped_column(String(32), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    personality: Mapped[str] = mapped_column(Text, default="")
    appearance: Mapped[str] = mapped_column(Text, default="")
    outfit: Mapped[str] = mapped_column(Text, default="")
    voice_profile: Mapped[str] = mapped_column(Text, default="")
    behavior: Mapped[str] = mapped_column(Text, default="")
    facial_expressions: Mapped[str] = mapped_column(Text, default="")
    body_language: Mapped[str] = mapped_column(Text, default="")
    positive_traits: Mapped[list] = mapped_column(JSON, default=list)
    flaws: Mapped[list] = mapped_column(JSON, default=list)
    catchphrases: Mapped[list] = mapped_column(JSON, default=list)  # proposals, not locked
    prompt_template: Mapped[str] = mapped_column(Text, default="")
    negative_prompt: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    approval_status: Mapped[str] = mapped_column(String(16), default="draft")  # draft | in_review | approved
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    references: Mapped[list["CharacterReferenceAsset"]] = relationship(
        cascade="all, delete-orphan", order_by="CharacterReferenceAsset.created_at"
    )


class CharacterRelationship(Base, Timestamped):
    __tablename__ = "character_relationships"
    __table_args__ = (UniqueConstraint("from_character_id", "to_character_id", "relation_type"),)
    id: Mapped[str] = _id()
    channel_id: Mapped[str] = _fk("channels")
    from_character_id: Mapped[str] = _fk("characters")
    to_character_id: Mapped[str] = _fk("characters")
    relation_type: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text, default="")
    dynamics: Mapped[str] = mapped_column(Text, default="")  # comedic dynamic / conflict source


class CharacterReferenceAsset(Base):
    """Channel-scoped reference image (stored in workspace/channels/{channel_id}/references/)."""

    __tablename__ = "character_reference_assets"
    id: Mapped[str] = _id()
    character_id: Mapped[str] = _fk("characters")
    kind: Mapped[str] = mapped_column(
        String(24), default="face"
    )  # face|full_body|expression|turnaround|outfit|other
    label: Mapped[str] = mapped_column(String(200), default="")
    original_name: Mapped[str] = mapped_column(String(255))
    relative_path: Mapped[str] = mapped_column(String(512))
    size_bytes: Mapped[int] = mapped_column(Integer)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approval_status: Mapped[str] = mapped_column(String(16), default="draft")  # draft | approved | rejected
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    character_version: Mapped[int] = mapped_column(
        Integer, default=1
    )  # character version this reference belongs to
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class WorldLocation(Base, Timestamped):
    __tablename__ = "world_locations"
    __table_args__ = (UniqueConstraint("channel_id", "code"),)
    id: Mapped[str] = _id()
    channel_id: Mapped[str] = _fk("channels")
    series_id: Mapped[str | None] = _fk("series", nullable=True, ondelete="SET NULL")
    code: Mapped[str] = mapped_column(String(64))  # LOC_ALLEY
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    architecture: Mapped[str] = mapped_column(Text, default="")
    colors: Mapped[str] = mapped_column(Text, default="")
    props: Mapped[list] = mapped_column(JSON, default=list)
    lighting: Mapped[str] = mapped_column(Text, default="")
    camera_angles: Mapped[str] = mapped_column(Text, default="")
    typical_characters: Mapped[list] = mapped_column(JSON, default=list)  # character codes
    consistency_rules: Mapped[str] = mapped_column(Text, default="")
    position: Mapped[int] = mapped_column(Integer, default=0)
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


episode_characters = Table(
    "episode_characters",
    Base.metadata,
    Column("episode_id", ForeignKey("episodes.id", ondelete="CASCADE"), primary_key=True),
    Column("character_id", ForeignKey("characters.id", ondelete="CASCADE"), primary_key=True),
)
episode_locations = Table(
    "episode_locations",
    Base.metadata,
    Column("episode_id", ForeignKey("episodes.id", ondelete="CASCADE"), primary_key=True),
    Column("location_id", ForeignKey("world_locations.id", ondelete="CASCADE"), primary_key=True),
)


class Episode(Base, Timestamped):
    __tablename__ = "episodes"
    __table_args__ = (Index("ix_episodes_series_number", "series_id", "number"),)
    id: Mapped[str] = _id()
    channel_id: Mapped[str] = _fk("channels")
    series_id: Mapped[str] = _fk("series")
    number: Mapped[int] = mapped_column(Integer, default=1)
    title: Mapped[str] = mapped_column(String(300))
    logline: Mapped[str] = mapped_column(Text, default="")
    premise: Mapped[str] = mapped_column(Text, default="")
    pillar_id: Mapped[str | None] = _fk("content_pillars", nullable=True, ondelete="SET NULL")
    main_conflict: Mapped[str] = mapped_column(Text, default="")
    platform: Mapped[str] = mapped_column(String(32), default="tiktok")
    format: Mapped[str] = mapped_column(String(16), default="short")
    target_duration_seconds: Mapped[int] = mapped_column(Integer, default=75)
    # story structure (nine mandatory beats)
    hook: Mapped[str] = mapped_column(Text, default="")
    context: Mapped[str] = mapped_column(Text, default="")
    conflict: Mapped[str] = mapped_column(Text, default="")
    escalation: Mapped[str] = mapped_column(Text, default="")
    climax: Mapped[str] = mapped_column(Text, default="")
    payoff: Mapped[str] = mapped_column(Text, default="")
    ending: Mapped[str] = mapped_column(Text, default="")
    next_tease: Mapped[str] = mapped_column(Text, default="")
    script: Mapped[str] = mapped_column(Text, default="")
    storyboard_notes: Mapped[str] = mapped_column(Text, default="")
    asset_requirements: Mapped[str] = mapped_column(Text, default="")
    voice_requirements: Mapped[str] = mapped_column(Text, default="")
    sound_requirements: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(24), default="idea", index=True)
    review_status: Mapped[str] = mapped_column(
        String(16), default="none"
    )  # none | requested | changes | approved
    export_status: Mapped[str] = mapped_column(String(16), default="none")  # none | rendered | exported
    project_id: Mapped[str | None] = _fk("projects", nullable=True, ondelete="SET NULL")  # video project
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    characters: Mapped[list[Character]] = relationship(secondary=episode_characters)
    locations: Mapped[list[WorldLocation]] = relationship(secondary=episode_locations)
    scenes: Mapped[list["EpisodeScene"]] = relationship(
        cascade="all, delete-orphan", order_by="EpisodeScene.position"
    )
    status_events: Mapped[list["EpisodeStatusEvent"]] = relationship(
        cascade="all, delete-orphan", order_by="EpisodeStatusEvent.at"
    )


class EpisodeScene(Base, Timestamped):
    __tablename__ = "episode_scenes"
    __table_args__ = (Index("ix_episode_scenes_episode_position", "episode_id", "position"),)
    id: Mapped[str] = _id()
    episode_id: Mapped[str] = _fk("episodes")
    position: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(300), default="")
    location_id: Mapped[str | None] = _fk("world_locations", nullable=True, ondelete="SET NULL")
    summary: Mapped[str] = mapped_column(Text, default="")
    action: Mapped[str] = mapped_column(Text, default="")
    duration_seconds: Mapped[float] = mapped_column(Float, default=10.0)
    storyboard: Mapped[str] = mapped_column(Text, default="")
    shots: Mapped[list] = mapped_column(JSON, default=list)  # [{shot_type, camera, description, duration}]
    sound_notes: Mapped[str] = mapped_column(Text, default="")
    dialogue: Mapped[list["DialogueLine"]] = relationship(
        cascade="all, delete-orphan", order_by="DialogueLine.position"
    )


class DialogueLine(Base):
    __tablename__ = "dialogue_lines"
    id: Mapped[str] = _id()
    scene_id: Mapped[str] = _fk("episode_scenes")
    position: Mapped[int] = mapped_column(Integer, default=0)
    character_id: Mapped[str | None] = _fk("characters", nullable=True, ondelete="SET NULL")
    speaker_label: Mapped[str] = mapped_column(String(100), default="")  # for guests / voice-over
    line: Mapped[str] = mapped_column(Text, default="")
    emotion: Mapped[str] = mapped_column(String(200), default="")
    action_note: Mapped[str] = mapped_column(Text, default="")


class EpisodeStatusEvent(Base):
    __tablename__ = "episode_status_events"
    id: Mapped[str] = _id()
    episode_id: Mapped[str] = _fk("episodes")
    from_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    to_status: Mapped[str] = mapped_column(String(24))
    note: Mapped[str] = mapped_column(Text, default="")
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
