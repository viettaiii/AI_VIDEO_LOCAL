"""Channel ecosystem use cases: brand, pillars, accounts, series, characters, world, episodes."""

import logging
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationFailed
from app.domain.episode_workflow import STATUSES, TransitionError, check_transition
from app.infrastructure.ffmpeg import FFmpegAdapter
from app.infrastructure.workspace import Workspace
from app.models import (
    Channel,
    ChannelBrandIdentity,
    ChannelPlatformAccount,
    Character,
    CharacterReferenceAsset,
    CharacterRelationship,
    ContentPillar,
    DialogueLine,
    Episode,
    EpisodeScene,
    EpisodeStatusEvent,
    Series,
    WorldLocation,
)
from app.models.base import utcnow

log = logging.getLogger(__name__)


def get_or_404(db: Session, model, item_id: str, label: str = "Item"):  # noqa: ANN001
    item = db.get(model, item_id)
    if item is None:
        raise NotFoundError(f"{label} not found")
    return item


def _commit(db: Session, message: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(message) from exc


def _apply(obj, data: dict) -> None:  # noqa: ANN001
    for k, v in data.items():
        setattr(obj, k, v)


def _active(q, model, include_archived: bool):  # noqa: ANN001
    return q if include_archived else q.where(model.archived_at.is_(None))


def channel(db: Session, channel_id: str) -> Channel:
    return get_or_404(db, Channel, channel_id, "Channel")


def _owned(db: Session, model, item_id: str, channel_id: str, label: str):  # noqa: ANN001
    item = get_or_404(db, model, item_id, label)
    if item.channel_id != channel_id:
        raise ValidationFailed(f"{label} belongs to another channel")
    return item


# ---- channel archive / overview ------------------------------------------------------
def archive_channel(db: Session, channel_id: str, archived: bool) -> Channel:
    ch = channel(db, channel_id)
    ch.archived_at = utcnow() if archived else None
    db.commit()
    return ch


def overview(db: Session, channel_id: str) -> dict:
    ch = channel(db, channel_id)

    def count(model, *extra):  # noqa: ANN001
        q = select(func.count()).select_from(model).where(model.channel_id == channel_id, *extra)
        if hasattr(model, "archived_at"):
            q = q.where(model.archived_at.is_(None))
        return db.scalar(q) or 0

    status_rows = db.execute(
        select(Episode.status, func.count())
        .where(Episode.channel_id == channel_id, Episode.archived_at.is_(None))
        .group_by(Episode.status)
    ).all()
    approved = (
        db.scalar(
            select(func.count())
            .select_from(Character)
            .where(
                Character.channel_id == channel_id,
                Character.archived_at.is_(None),
                Character.approval_status == "approved",
            )
        )
        or 0
    )
    return {
        "channel_id": ch.id,
        "series_count": count(Series),
        "character_count": count(Character),
        "approved_character_count": approved,
        "location_count": count(WorldLocation),
        "pillar_count": count(ContentPillar),
        "episode_count": count(Episode),
        "episodes_by_status": {s: n for s, n in status_rows},
        "accounts": list_accounts(db, channel_id),
        "brand_version": (current_brand(db, channel_id) or ChannelBrandIdentity(version=0)).version,
    }


# ---- brand -------------------------------------------------------------------------------
BRAND_FIELDS = (
    "positioning personality brand_voice tone_of_voice brand_story color_palette typography visual_rules "
    "logo_direction avatar_direction banner_direction intro_outro_direction logo_status avatar_status banner_status"
).split()


def current_brand(db: Session, channel_id: str) -> ChannelBrandIdentity | None:
    return db.scalar(
        select(ChannelBrandIdentity).where(
            ChannelBrandIdentity.channel_id == channel_id, ChannelBrandIdentity.is_current.is_(True)
        )
    )


def brand_versions(db: Session, channel_id: str) -> list[ChannelBrandIdentity]:
    channel(db, channel_id)
    return list(
        db.scalars(
            select(ChannelBrandIdentity)
            .where(ChannelBrandIdentity.channel_id == channel_id)
            .order_by(ChannelBrandIdentity.version.desc())
        )
    )


def update_brand(db: Session, channel_id: str, data: dict) -> ChannelBrandIdentity:
    """Every change creates a new version; previous versions are kept (never overwritten)."""
    channel(db, channel_id)
    prev = current_brand(db, channel_id)
    base = {f: getattr(prev, f) for f in BRAND_FIELDS} if prev else {}
    if "color_palette" in data and data["color_palette"] is not None:
        data["color_palette"] = [c if isinstance(c, dict) else c.model_dump() for c in data["color_palette"]]
    base.update(data)
    if prev:
        prev.is_current = False
        db.flush()
    row = ChannelBrandIdentity(
        channel_id=channel_id, version=(prev.version + 1) if prev else 1, is_current=True, **base
    )
    db.add(row)
    db.commit()
    return row


# ---- pillars / accounts ------------------------------------------------------------------
def list_pillars(db: Session, channel_id: str, include_archived: bool = False) -> list[ContentPillar]:
    channel(db, channel_id)
    q = _active(
        select(ContentPillar).where(ContentPillar.channel_id == channel_id), ContentPillar, include_archived
    )
    return list(db.scalars(q.order_by(ContentPillar.position, ContentPillar.created_at)))


def create_pillar(db: Session, channel_id: str, data: dict) -> ContentPillar:
    channel(db, channel_id)
    p = ContentPillar(channel_id=channel_id, **data)
    db.add(p)
    _commit(db, "A pillar with this slug already exists")
    return p


def update_pillar(db: Session, pillar_id: str, data: dict) -> ContentPillar:
    p = get_or_404(db, ContentPillar, pillar_id, "Pillar")
    _apply(p, data)
    db.commit()
    return p


def archive(db: Session, model, item_id: str, label: str, archived: bool = True):  # noqa: ANN001
    item = get_or_404(db, model, item_id, label)
    item.archived_at = utcnow() if archived else None
    db.commit()
    return item


def list_accounts(db: Session, channel_id: str) -> list[ChannelPlatformAccount]:
    return list(
        db.scalars(
            select(ChannelPlatformAccount)
            .where(ChannelPlatformAccount.channel_id == channel_id)
            .order_by(ChannelPlatformAccount.platform)
        )
    )


def create_account(db: Session, channel_id: str, data: dict) -> ChannelPlatformAccount:
    channel(db, channel_id)
    a = ChannelPlatformAccount(channel_id=channel_id, **data)
    db.add(a)
    _commit(db, "This channel already has an account for that platform")
    return a


def update_account(db: Session, account_id: str, data: dict) -> ChannelPlatformAccount:
    a = get_or_404(db, ChannelPlatformAccount, account_id, "Account")
    _apply(a, data)
    db.commit()
    return a


def delete_account(db: Session, account_id: str) -> None:
    db.delete(get_or_404(db, ChannelPlatformAccount, account_id, "Account"))
    db.commit()


# ---- series ---------------------------------------------------------------------------------
def list_series(db: Session, channel_id: str, include_archived: bool = False) -> list[Series]:
    channel(db, channel_id)
    q = _active(select(Series).where(Series.channel_id == channel_id), Series, include_archived)
    return list(db.scalars(q.order_by(Series.created_at)))


def episode_count(db: Session, series_id: str) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Episode)
            .where(Episode.series_id == series_id, Episode.archived_at.is_(None))
        )
        or 0
    )


def create_series(db: Session, channel_id: str, data: dict) -> Series:
    channel(db, channel_id)
    s = Series(channel_id=channel_id, **data)
    db.add(s)
    _commit(db, "A series with this slug already exists")
    return s


def update_series(db: Session, series_id: str, data: dict) -> Series:
    s = get_or_404(db, Series, series_id, "Series")
    _apply(s, data)
    db.commit()
    return s


# ---- characters --------------------------------------------------------------------------------
IDENTITY_FIELDS = (
    "description",
    "personality",
    "appearance",
    "outfit",
    "voice_profile",
    "prompt_template",
    "negative_prompt",
)


def list_characters(db: Session, channel_id: str, include_archived: bool = False) -> list[Character]:
    channel(db, channel_id)
    q = _active(select(Character).where(Character.channel_id == channel_id), Character, include_archived)
    return list(db.scalars(q.order_by(Character.created_at)))


def create_character(db: Session, channel_id: str, data: dict) -> Character:
    channel(db, channel_id)
    c = Character(channel_id=channel_id, **data)
    db.add(c)
    _commit(db, "A character with this code already exists")
    return c


def update_character(db: Session, character_id: str, data: dict) -> Character:
    c = get_or_404(db, Character, character_id, "Character")
    new_status = data.get("approval_status")
    if new_status == "approved" and not any(r.approval_status == "approved" for r in c.references):
        raise ValidationFailed("Approve at least one reference image before approving the character")
    changed_identity = any(k in data and data[k] != getattr(c, k) for k in IDENTITY_FIELDS)
    _apply(c, data)
    if changed_identity:
        c.version += 1  # references stay linked to the version they were made for
        if c.approval_status == "approved" and "approval_status" not in data:
            c.approval_status = "in_review"  # an approved look is never silently altered
    db.commit()
    return c


def create_relationship(db: Session, channel_id: str, data: dict) -> CharacterRelationship:
    if data["from_character_id"] == data["to_character_id"]:
        raise ValidationFailed("A character cannot have a relationship with itself")
    _owned(db, Character, data["from_character_id"], channel_id, "Character")
    _owned(db, Character, data["to_character_id"], channel_id, "Character")
    r = CharacterRelationship(channel_id=channel_id, **data)
    db.add(r)
    _commit(db, "This relationship already exists")
    return r


def list_relationships(db: Session, channel_id: str) -> list[CharacterRelationship]:
    channel(db, channel_id)
    return list(
        db.scalars(
            select(CharacterRelationship)
            .where(CharacterRelationship.channel_id == channel_id)
            .order_by(CharacterRelationship.created_at)
        )
    )


def update_relationship(db: Session, rel_id: str, data: dict) -> CharacterRelationship:
    r = get_or_404(db, CharacterRelationship, rel_id, "Relationship")
    _apply(r, data)
    _commit(db, "This relationship already exists")
    return r


def delete_relationship(db: Session, rel_id: str) -> None:
    db.delete(get_or_404(db, CharacterRelationship, rel_id, "Relationship"))
    db.commit()


# ---- character reference assets -------------------------------------------------------------------
REF_EXT = {".png", ".jpg", ".jpeg", ".webp"}
REF_CODECS = {"png", "mjpeg", "webp"}


def add_reference(
    db: Session,
    ws: Workspace,
    ff: FFmpegAdapter,
    character_id: str,
    upload: UploadFile,
    kind: str,
    label: str,
    max_bytes: int,
) -> CharacterReferenceAsset:
    c = get_or_404(db, Character, character_id, "Character")
    original = Path(upload.filename or "upload").name
    suffix = Path(original).suffix.lower()
    if suffix not in REF_EXT:
        raise ValidationFailed(
            f"Unsupported reference image type {suffix or '(none)'}; use {sorted(REF_EXT)}"
        )
    if kind not in {"face", "full_body", "expression", "turnaround", "outfit", "other"}:
        raise ValidationFailed("Invalid reference kind")
    dest = ws.new_reference_path(c.channel_id, suffix)
    size = 0
    try:
        with dest.open("wb") as out:
            while chunk := upload.file.read(1024 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise ValidationFailed(f"File exceeds the {max_bytes // (1024 * 1024)} MB limit")
                out.write(chunk)
        if size == 0:
            raise ValidationFailed("File is empty")
        info = ff.probe(dest)
        if not info.has_video or info.codec not in REF_CODECS or not info.width or not info.height:
            raise ValidationFailed("File is not a valid image")
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    ref = CharacterReferenceAsset(
        character_id=c.id,
        kind=kind,
        label=label or original,
        original_name=original[:255],
        relative_path=ws.relative(dest),
        size_bytes=size,
        width=info.width,
        height=info.height,
        character_version=c.version,
    )
    db.add(ref)
    db.commit()
    return ref


def update_reference(db: Session, ref_id: str, data: dict) -> CharacterReferenceAsset:
    r = get_or_404(db, CharacterReferenceAsset, ref_id, "Reference")
    if data.get("is_primary"):
        if r.approval_status == "rejected" or data.get("approval_status") == "rejected":
            raise ValidationFailed("A rejected reference cannot be primary")
        for other in db.scalars(
            select(CharacterReferenceAsset).where(
                CharacterReferenceAsset.character_id == r.character_id, CharacterReferenceAsset.kind == r.kind
            )
        ):
            other.is_primary = False
    _apply(r, data)
    if r.approval_status == "rejected":
        r.is_primary = False
    db.commit()
    return r


def delete_reference(db: Session, ws: Workspace, ref_id: str) -> None:
    r = get_or_404(db, CharacterReferenceAsset, ref_id, "Reference")
    rel = r.relative_path
    db.delete(r)
    db.commit()
    try:
        ws.delete_file(rel)
    except Exception:  # unsafe/missing path: the row is gone, never touch files outside the workspace
        log.warning("Could not delete reference file %s", rel)


# ---- locations -----------------------------------------------------------------------------------
def list_locations(db: Session, channel_id: str, include_archived: bool = False) -> list[WorldLocation]:
    channel(db, channel_id)
    q = _active(
        select(WorldLocation).where(WorldLocation.channel_id == channel_id), WorldLocation, include_archived
    )
    return list(db.scalars(q.order_by(WorldLocation.position, WorldLocation.created_at)))


def _check_series(db: Session, channel_id: str, series_id: str | None) -> None:
    if series_id:
        _owned(db, Series, series_id, channel_id, "Series")


def create_location(db: Session, channel_id: str, data: dict) -> WorldLocation:
    channel(db, channel_id)
    _check_series(db, channel_id, data.get("series_id"))
    loc = WorldLocation(channel_id=channel_id, **data)
    db.add(loc)
    _commit(db, "A location with this code already exists")
    return loc


def update_location(db: Session, location_id: str, data: dict) -> WorldLocation:
    loc = get_or_404(db, WorldLocation, location_id, "Location")
    _check_series(db, loc.channel_id, data.get("series_id"))
    _apply(loc, data)
    db.commit()
    return loc


# ---- episodes -------------------------------------------------------------------------------------
def list_episodes(
    db: Session, channel_id: str, series_id: str | None, status: str | None, include_archived: bool = False
) -> list[Episode]:
    channel(db, channel_id)
    q = _active(select(Episode).where(Episode.channel_id == channel_id), Episode, include_archived)
    if series_id:
        q = q.where(Episode.series_id == series_id)
    if status:
        q = q.where(Episode.status == status)
    return list(db.scalars(q.order_by(Episode.series_id, Episode.number)))


def _resolve_many(db: Session, model, ids: list[str], channel_id: str, label: str) -> list:  # noqa: ANN001
    out = []
    for i in dict.fromkeys(ids):
        out.append(_owned(db, model, i, channel_id, label))
    return out


def _check_pillar(db: Session, channel_id: str, pillar_id: str | None) -> None:
    if pillar_id:
        _owned(db, ContentPillar, pillar_id, channel_id, "Pillar")


def create_episode(db: Session, channel_id: str, data: dict) -> Episode:
    channel(db, channel_id)
    series = _owned(db, Series, data["series_id"], channel_id, "Series")
    _check_pillar(db, channel_id, data.get("pillar_id"))
    chars = _resolve_many(db, Character, data.pop("character_ids", []), channel_id, "Character")
    locs = _resolve_many(db, WorldLocation, data.pop("location_ids", []), channel_id, "Location")
    number = (db.scalar(select(func.max(Episode.number)).where(Episode.series_id == series.id)) or 0) + 1
    ep = Episode(channel_id=channel_id, number=number, **data)
    ep.characters, ep.locations = chars, locs
    ep.status_events.append(EpisodeStatusEvent(from_status=None, to_status="idea", note="Created"))
    db.add(ep)
    db.commit()
    return ep


def update_episode(db: Session, episode_id: str, data: dict) -> Episode:
    ep = get_or_404(db, Episode, episode_id, "Episode")
    _check_pillar(db, ep.channel_id, data.get("pillar_id"))
    if "character_ids" in data:
        ep.characters = _resolve_many(
            db, Character, data.pop("character_ids") or [], ep.channel_id, "Character"
        )
    if "location_ids" in data:
        ep.locations = _resolve_many(
            db, WorldLocation, data.pop("location_ids") or [], ep.channel_id, "Location"
        )
    _apply(ep, {k: v for k, v in data.items() if v is not None or k == "pillar_id"})
    db.commit()
    return ep


def change_status(db: Session, episode_id: str, target: str, note: str) -> Episode:
    ep = get_or_404(db, Episode, episode_id, "Episode")
    try:
        check_transition(
            ep.status,
            target,
            premise=ep.premise,
            script=ep.script,
            scene_count=len(ep.scenes),
            export_status=ep.export_status,
        )
    except TransitionError as exc:
        raise ConflictError(str(exc)) from exc
    ep.status_events.append(EpisodeStatusEvent(from_status=ep.status, to_status=target, note=note))
    ep.status = target
    db.commit()
    return ep


def save_script(db: Session, episode_id: str, script: str) -> Episode:
    ep = get_or_404(db, Episode, episode_id, "Episode")
    ep.script = script
    db.commit()
    return ep


def _scene(db: Session, scene_id: str) -> EpisodeScene:
    return get_or_404(db, EpisodeScene, scene_id, "Scene")


def _check_location(db: Session, channel_id: str, location_id: str | None) -> None:
    if location_id:
        _owned(db, WorldLocation, location_id, channel_id, "Location")


def create_scene(db: Session, episode_id: str, data: dict) -> EpisodeScene:
    ep = get_or_404(db, Episode, episode_id, "Episode")
    _check_location(db, ep.channel_id, data.get("location_id"))
    sc = EpisodeScene(episode_id=ep.id, position=len(ep.scenes), **data)
    db.add(sc)
    db.commit()
    return sc


def update_scene(db: Session, scene_id: str, data: dict) -> EpisodeScene:
    sc = _scene(db, scene_id)
    ep = db.get(Episode, sc.episode_id)
    _check_location(db, ep.channel_id, data.get("location_id"))
    pos = data.pop("position", None)
    _apply(sc, {k: v for k, v in data.items() if v is not None or k == "location_id"})
    if pos is not None:
        siblings = [s for s in ep.scenes if s.id != sc.id]
        siblings.insert(max(0, min(pos, len(siblings))), sc)
        for i, s in enumerate(siblings):
            s.position = i
    db.commit()
    return sc


def delete_scene(db: Session, scene_id: str) -> None:
    sc = _scene(db, scene_id)
    ep = db.get(Episode, sc.episode_id)
    db.delete(sc)
    db.flush()
    for i, s in enumerate(x for x in ep.scenes if x.id != sc.id):
        s.position = i
    db.commit()


def save_storyboard(db: Session, scene_id: str, storyboard: str, shots: list[dict]) -> EpisodeScene:
    sc = _scene(db, scene_id)
    sc.storyboard = storyboard
    sc.shots = shots
    db.commit()
    return sc


def replace_dialogue(db: Session, scene_id: str, lines: list[dict]) -> EpisodeScene:
    sc = _scene(db, scene_id)
    ep = db.get(Episode, sc.episode_id)
    for ln in lines:
        if ln.get("character_id"):
            _owned(db, Character, ln["character_id"], ep.channel_id, "Character")
        elif not ln.get("speaker_label"):
            raise ValidationFailed("Each line needs a character or a speaker label")
    sc.dialogue.clear()
    db.flush()
    sc.dialogue.extend(DialogueLine(position=i, **ln) for i, ln in enumerate(lines))
    db.commit()
    return sc


def checklist(db: Session, episode_id: str) -> list[dict]:
    ep = get_or_404(db, Episode, episode_id, "Episode")
    scenes = ep.scenes
    ref_ok = [c for c in ep.characters if any(r.approval_status == "approved" for r in c.references)]
    total = sum(s.duration_seconds for s in scenes)
    items = [
        ("premise", "Premise written", bool(ep.premise.strip()), ""),
        (
            "structure",
            "Story beats filled (hook, conflict, escalation, climax, payoff, ending)",
            all(
                getattr(ep, f).strip()
                for f in ("hook", "conflict", "escalation", "climax", "payoff", "ending")
            ),
            "",
        ),
        ("cast", "Characters selected", bool(ep.characters), f"{len(ep.characters)} selected"),
        ("locations", "Locations selected", bool(ep.locations), f"{len(ep.locations)} selected"),
        ("script", "Script written", bool(ep.script.strip()), ""),
        (
            "scenes",
            "Scene breakdown",
            bool(scenes),
            f"{len(scenes)} scenes, {total:.0f}s of {ep.target_duration_seconds}s target",
        ),
        (
            "dialogue",
            "Every scene has dialogue or action",
            bool(scenes) and all(s.dialogue or s.action.strip() for s in scenes),
            "",
        ),
        (
            "storyboard",
            "Every scene has a storyboard",
            bool(scenes) and all(s.storyboard.strip() for s in scenes),
            "",
        ),
        (
            "script_approved",
            "Script approved by a human",
            STATUSES.index(ep.status) >= STATUSES.index("script_approved"),
            ep.status,
        ),
        (
            "references",
            "Approved reference image for every cast member",
            bool(ep.characters) and len(ref_ok) == len(ep.characters),
            f"{len(ref_ok)}/{len(ep.characters)}",
        ),
        ("project", "Video project created", ep.project_id is not None, ""),
        ("export", "Rendered / exported", ep.export_status != "none", ep.export_status),
    ]
    return [{"key": k, "label": label, "done": done, "detail": d} for k, label, done, d in items]


def create_video_project(db: Session, ws: Workspace, episode_id: str) -> Episode:
    from app.application import projects as projects_svc

    ep = get_or_404(db, Episode, episode_id, "Episode")
    if ep.project_id:
        raise ConflictError("This episode already has a video project")
    if not ep.scenes:
        raise ValidationFailed("Add scenes to the episode first")
    series = db.get(Series, ep.series_id)
    project = projects_svc.create_project(
        db,
        ws,
        {
            "channel_id": ep.channel_id,
            "name": f"{series.name} #{ep.number} - {ep.title}"[:200],
            "description": ep.logline,
            "aspect_ratio": "9:16" if ep.format == "short" else "16:9",
            "fps": 30,
        },
    )
    for sc in ep.scenes:
        projects_svc.create_scene(
            db,
            project.id,
            {
                "title": sc.title,
                "duration_seconds": max(0.5, sc.duration_seconds),
                "subtitle_text": "\n\n".join(d.line for d in sc.dialogue) or None,
            },
        )
    ep.project_id = project.id
    db.commit()
    return ep
