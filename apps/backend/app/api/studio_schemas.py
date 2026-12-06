from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Approval = Literal["draft", "in_review", "approved"]
RefApproval = Literal["draft", "approved", "rejected"]
Platform = Literal["tiktok", "youtube", "facebook", "other"]
Format = Literal["short", "mid", "long"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- brand ---------------------------------------------------------------------
class ColorSwatch(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    role: str = ""


class BrandUpdate(BaseModel):
    positioning: str | None = None
    personality: list[str] | None = None
    brand_voice: str | None = None
    tone_of_voice: str | None = None
    brand_story: str | None = None
    color_palette: list[ColorSwatch] | None = None
    typography: str | None = None
    visual_rules: str | None = None
    logo_direction: str | None = None
    avatar_direction: str | None = None
    banner_direction: str | None = None
    intro_outro_direction: str | None = None
    logo_status: Approval | None = None
    avatar_status: Approval | None = None
    banner_status: Approval | None = None


class BrandOut(ORM):
    id: str
    channel_id: str
    version: int
    is_current: bool
    positioning: str
    personality: list[str]
    brand_voice: str
    tone_of_voice: str
    brand_story: str
    color_palette: list[ColorSwatch]
    typography: str
    visual_rules: str
    logo_direction: str
    avatar_direction: str
    banner_direction: str
    intro_outro_direction: str
    logo_status: str
    avatar_status: str
    banner_status: str
    created_at: datetime


# ---- pillars / accounts ----------------------------------------------------------
class PillarIn(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")
    name: str = Field(min_length=1, max_length=200)
    objective: str = ""
    audience: str = ""
    themes: list[str] = []
    storytelling_formula: str = ""
    examples: list[str] = []
    frequency: str = ""
    series_potential: str = ""
    position: int = 0


class PillarUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    objective: str | None = None
    audience: str | None = None
    themes: list[str] | None = None
    storytelling_formula: str | None = None
    examples: list[str] | None = None
    frequency: str | None = None
    series_potential: str | None = None
    position: int | None = None


class PillarOut(ORM, PillarIn):
    id: str
    channel_id: str
    archived_at: datetime | None


class AccountIn(BaseModel):
    platform: Platform
    username: str = Field(default="", max_length=100)
    platform_user_id: str | None = None
    profile_url: str | None = None
    status: Literal["proposed", "claimed", "verified", "unavailable"] = "proposed"


class AccountUpdate(BaseModel):
    username: str | None = Field(default=None, max_length=100)
    platform_user_id: str | None = None
    profile_url: str | None = None
    status: Literal["proposed", "claimed", "verified", "unavailable"] | None = None


class AccountOut(ORM, AccountIn):
    id: str
    channel_id: str


# ---- series -------------------------------------------------------------------------
class SeriesIn(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")
    name: str = Field(min_length=1, max_length=200)
    tagline: str = ""
    description: str = ""
    world_setting: str = ""
    target_audience: str = ""
    format: Format = "short"
    status: Literal["active", "paused", "ended"] = "active"


class SeriesUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    tagline: str | None = None
    description: str | None = None
    world_setting: str | None = None
    target_audience: str | None = None
    format: Format | None = None
    status: Literal["active", "paused", "ended"] | None = None


class SeriesOut(ORM, SeriesIn):
    id: str
    channel_id: str
    archived_at: datetime | None
    episode_count: int = 0


# ---- characters ---------------------------------------------------------------------
class CharacterFields(BaseModel):
    display_name: str = Field(min_length=1, max_length=200)
    role: str = ""
    gender: str = ""
    age_range: str = ""
    description: str = ""
    personality: str = ""
    appearance: str = ""
    outfit: str = ""
    voice_profile: str = ""
    behavior: str = ""
    facial_expressions: str = ""
    body_language: str = ""
    positive_traits: list[str] = []
    flaws: list[str] = []
    catchphrases: list[str] = []
    prompt_template: str = ""
    negative_prompt: str = ""


class CharacterIn(CharacterFields):
    code: str = Field(pattern=r"^[a-z0-9][a-z0-9_]{0,62}$")


class CharacterUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    role: str | None = None
    gender: str | None = None
    age_range: str | None = None
    description: str | None = None
    personality: str | None = None
    appearance: str | None = None
    outfit: str | None = None
    voice_profile: str | None = None
    behavior: str | None = None
    facial_expressions: str | None = None
    body_language: str | None = None
    positive_traits: list[str] | None = None
    flaws: list[str] | None = None
    catchphrases: list[str] | None = None
    prompt_template: str | None = None
    negative_prompt: str | None = None
    approval_status: Approval | None = None


class ReferenceOut(ORM):
    id: str
    character_id: str
    kind: str
    label: str
    original_name: str
    size_bytes: int
    width: int | None
    height: int | None
    approval_status: str
    is_primary: bool
    character_version: int
    notes: str
    created_at: datetime
    missing: bool = False


class ReferenceUpdate(BaseModel):
    kind: Literal["face", "full_body", "expression", "turnaround", "outfit", "other"] | None = None
    label: str | None = Field(default=None, max_length=200)
    notes: str | None = None
    approval_status: RefApproval | None = None
    is_primary: bool | None = None


class CharacterOut(ORM, CharacterFields):
    id: str
    channel_id: str
    code: str
    version: int
    approval_status: str
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    references: list[ReferenceOut] = []


class RelationshipIn(BaseModel):
    from_character_id: str
    to_character_id: str
    relation_type: str = Field(min_length=1, max_length=64)
    description: str = ""
    dynamics: str = ""


class RelationshipUpdate(BaseModel):
    relation_type: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = None
    dynamics: str | None = None


class RelationshipOut(ORM, RelationshipIn):
    id: str
    channel_id: str


# ---- locations -----------------------------------------------------------------------
class LocationFields(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    series_id: str | None = None
    description: str = ""
    architecture: str = ""
    colors: str = ""
    props: list[str] = []
    lighting: str = ""
    camera_angles: str = ""
    typical_characters: list[str] = []
    consistency_rules: str = ""
    position: int = 0


class LocationIn(LocationFields):
    code: str = Field(pattern=r"^[A-Z0-9][A-Z0-9_]{0,62}$")


class LocationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    series_id: str | None = None
    description: str | None = None
    architecture: str | None = None
    colors: str | None = None
    props: list[str] | None = None
    lighting: str | None = None
    camera_angles: str | None = None
    typical_characters: list[str] | None = None
    consistency_rules: str | None = None
    position: int | None = None


class LocationOut(ORM, LocationFields):
    id: str
    channel_id: str
    code: str
    archived_at: datetime | None


# ---- episodes -------------------------------------------------------------------------
class Shot(BaseModel):
    shot_type: str = Field(default="", max_length=64)
    camera: str = Field(default="", max_length=200)
    description: str = ""
    duration: float | None = Field(default=None, ge=0)


class DialogueIn(BaseModel):
    character_id: str | None = None
    speaker_label: str = Field(default="", max_length=100)
    line: str = Field(min_length=1)
    emotion: str = ""
    action_note: str = ""


class DialogueOut(ORM, DialogueIn):
    id: str
    position: int


class SceneIn(BaseModel):
    title: str = Field(default="", max_length=300)
    location_id: str | None = None
    summary: str = ""
    action: str = ""
    duration_seconds: float = Field(default=10.0, ge=1, le=900)
    sound_notes: str = ""


class SceneUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    location_id: str | None = None
    summary: str | None = None
    action: str | None = None
    duration_seconds: float | None = Field(default=None, ge=1, le=900)
    sound_notes: str | None = None
    position: int | None = Field(default=None, ge=0)


class StoryboardIn(BaseModel):
    storyboard: str = ""
    shots: list[Shot] = []


class DialogueReplace(BaseModel):
    lines: list[DialogueIn]


class SceneOut(ORM):
    id: str
    episode_id: str
    position: int
    title: str
    location_id: str | None
    summary: str
    action: str
    duration_seconds: float
    storyboard: str
    shots: list[Shot]
    sound_notes: str
    dialogue: list[DialogueOut]


class StatusEventOut(ORM):
    from_status: str | None
    to_status: str
    note: str
    at: datetime


class EpisodeBrief(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    logline: str | None = None
    premise: str | None = None
    pillar_id: str | None = None
    main_conflict: str | None = None
    platform: Platform | None = None
    format: Format | None = None
    target_duration_seconds: int | None = Field(default=None, ge=10, le=3600)
    hook: str | None = None
    context: str | None = None
    conflict: str | None = None
    escalation: str | None = None
    climax: str | None = None
    payoff: str | None = None
    ending: str | None = None
    next_tease: str | None = None
    script: str | None = None
    storyboard_notes: str | None = None
    asset_requirements: str | None = None
    voice_requirements: str | None = None
    sound_requirements: str | None = None
    review_status: Literal["none", "requested", "changes", "approved"] | None = None
    export_status: Literal["none", "rendered", "exported"] | None = None
    character_ids: list[str] | None = None
    location_ids: list[str] | None = None


class EpisodeCreate(BaseModel):
    series_id: str
    title: str = Field(min_length=1, max_length=300)
    premise: str = ""
    logline: str = ""
    pillar_id: str | None = None
    platform: Platform = "tiktok"
    format: Format = "short"
    target_duration_seconds: int = Field(default=75, ge=10, le=3600)
    character_ids: list[str] = []
    location_ids: list[str] = []


class EpisodeOut(ORM):
    id: str
    channel_id: str
    series_id: str
    number: int
    title: str
    logline: str
    premise: str
    pillar_id: str | None
    main_conflict: str
    platform: str
    format: str
    target_duration_seconds: int
    status: str
    review_status: str
    export_status: str
    project_id: str | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    character_ids: list[str] = []
    location_ids: list[str] = []
    scene_count: int = 0


class EpisodeDetail(EpisodeOut):
    hook: str
    context: str
    conflict: str
    escalation: str
    climax: str
    payoff: str
    ending: str
    next_tease: str
    script: str
    storyboard_notes: str
    asset_requirements: str
    voice_requirements: str
    sound_requirements: str
    scenes: list[SceneOut]
    status_events: list[StatusEventOut]


class StatusChange(BaseModel):
    status: str
    note: str = ""


class ChecklistItem(BaseModel):
    key: str
    label: str
    done: bool
    detail: str = ""


class EpisodePromptIn(BaseModel):
    topic: str = Field(min_length=3, max_length=1000)
    target_seconds: int = Field(default=73, ge=20, le=180)
    shot_count: int = Field(default=8, ge=3, le=15)


class EpisodeImportIn(BaseModel):
    text: str = Field(min_length=2, max_length=200_000)
    series_id: str | None = None
