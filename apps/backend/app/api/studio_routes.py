from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api import studio_schemas as t
from app.api.deps import get_db, get_ffmpeg, get_workspace
from app.application import prompt_pack as pack_svc
from app.application import studio as svc
from app.core.errors import NotFoundError
from app.infrastructure.ffmpeg import FFmpegAdapter
from app.infrastructure.workspace import Workspace
from app.models import (
    Character,
    CharacterReferenceAsset,
    ContentPillar,
    Episode,
    Series,
    WorldLocation,
)

DB = Annotated[Session, Depends(get_db)]
WS = Annotated[Workspace, Depends(get_workspace)]
FF = Annotated[FFmpegAdapter, Depends(get_ffmpeg)]
router = APIRouter(prefix="/api", tags=["channel-studio"])


def _dump(body, **kw):  # noqa: ANN001, ANN003
    return body.model_dump(exclude_unset=True, **kw)


@router.post("/studio/seed/ua-hay")
def seed_ua_hay_data(db: DB) -> dict:
    """User-initiated, idempotent: creates the ỦA, HAY! starter data (draft only) if it is missing."""
    from app.seed.ua_hay import seed_ua_hay

    return seed_ua_hay(db)


# ---- channel level ------------------------------------------------------------------------------
@router.get("/channels/{channel_id}/overview")
def channel_overview(channel_id: str, db: DB) -> dict:
    data = svc.overview(db, channel_id)
    data["accounts"] = [t.AccountOut.model_validate(a).model_dump() for a in data["accounts"]]
    return data


@router.post("/channels/{channel_id}/archive")
def archive_channel(channel_id: str, db: DB) -> dict:
    ch = svc.archive_channel(db, channel_id, True)
    return {"id": ch.id, "archived_at": ch.archived_at}


@router.post("/channels/{channel_id}/unarchive")
def unarchive_channel(channel_id: str, db: DB) -> dict:
    ch = svc.archive_channel(db, channel_id, False)
    return {"id": ch.id, "archived_at": ch.archived_at}


# ---- brand ----------------------------------------------------------------------------------------
@router.get("/channels/{channel_id}/brand", response_model=t.BrandOut)
def get_brand(channel_id: str, db: DB):
    svc.channel(db, channel_id)
    b = svc.current_brand(db, channel_id)
    if b is None:
        raise NotFoundError("This channel has no brand identity yet")
    return b


@router.put("/channels/{channel_id}/brand", response_model=t.BrandOut)
def put_brand(channel_id: str, body: t.BrandUpdate, db: DB):
    return svc.update_brand(db, channel_id, body.model_dump(exclude_unset=True))


@router.get("/channels/{channel_id}/brand/versions", response_model=list[t.BrandOut])
def brand_versions(channel_id: str, db: DB):
    return svc.brand_versions(db, channel_id)


# ---- pillars / accounts -----------------------------------------------------------------------------
@router.get("/channels/{channel_id}/pillars", response_model=list[t.PillarOut])
def list_pillars(channel_id: str, db: DB, include_archived: bool = False):
    return svc.list_pillars(db, channel_id, include_archived)


@router.post("/channels/{channel_id}/pillars", response_model=t.PillarOut, status_code=201)
def create_pillar(channel_id: str, body: t.PillarIn, db: DB):
    return svc.create_pillar(db, channel_id, body.model_dump())


@router.patch("/pillars/{pillar_id}", response_model=t.PillarOut)
def update_pillar(pillar_id: str, body: t.PillarUpdate, db: DB):
    return svc.update_pillar(db, pillar_id, _dump(body))


@router.post("/pillars/{pillar_id}/archive", response_model=t.PillarOut)
def archive_pillar(pillar_id: str, db: DB):
    return svc.archive(db, ContentPillar, pillar_id, "Pillar")


@router.get("/channels/{channel_id}/platform-accounts", response_model=list[t.AccountOut])
def list_accounts(channel_id: str, db: DB):
    svc.channel(db, channel_id)
    return svc.list_accounts(db, channel_id)


@router.post("/channels/{channel_id}/platform-accounts", response_model=t.AccountOut, status_code=201)
def create_account(channel_id: str, body: t.AccountIn, db: DB):
    return svc.create_account(db, channel_id, body.model_dump())


@router.patch("/platform-accounts/{account_id}", response_model=t.AccountOut)
def update_account(account_id: str, body: t.AccountUpdate, db: DB):
    return svc.update_account(db, account_id, _dump(body))


@router.delete("/platform-accounts/{account_id}", status_code=204)
def delete_account(account_id: str, db: DB):
    svc.delete_account(db, account_id)
    return Response(status_code=204)


# ---- series ---------------------------------------------------------------------------------------------
def _series_out(db: Session, s: Series) -> t.SeriesOut:
    out = t.SeriesOut.model_validate(s)
    out.episode_count = svc.episode_count(db, s.id)
    return out


@router.get("/channels/{channel_id}/series", response_model=list[t.SeriesOut])
def list_series(channel_id: str, db: DB, include_archived: bool = False):
    return [_series_out(db, s) for s in svc.list_series(db, channel_id, include_archived)]


@router.post("/channels/{channel_id}/series", response_model=t.SeriesOut, status_code=201)
def create_series(channel_id: str, body: t.SeriesIn, db: DB):
    return _series_out(db, svc.create_series(db, channel_id, body.model_dump()))


@router.get("/series/{series_id}", response_model=t.SeriesOut)
def get_series(series_id: str, db: DB):
    return _series_out(db, svc.get_or_404(db, Series, series_id, "Series"))


@router.patch("/series/{series_id}", response_model=t.SeriesOut)
def update_series(series_id: str, body: t.SeriesUpdate, db: DB):
    return _series_out(db, svc.update_series(db, series_id, _dump(body)))


@router.post("/series/{series_id}/archive", response_model=t.SeriesOut)
def archive_series(series_id: str, db: DB):
    return _series_out(db, svc.archive(db, Series, series_id, "Series"))


# ---- characters -------------------------------------------------------------------------------------------
def _ref_out(r: CharacterReferenceAsset, ws: Workspace) -> t.ReferenceOut:
    out = t.ReferenceOut.model_validate(r)
    out.missing = not ws.exists(r.relative_path)
    return out


def _char_out(c: Character, ws: Workspace) -> t.CharacterOut:
    out = t.CharacterOut.model_validate(c)
    out.references = [_ref_out(r, ws) for r in c.references]
    return out


@router.get("/channels/{channel_id}/characters", response_model=list[t.CharacterOut])
def list_characters(channel_id: str, db: DB, ws: WS, include_archived: bool = False):
    return [_char_out(c, ws) for c in svc.list_characters(db, channel_id, include_archived)]


@router.post("/channels/{channel_id}/characters", response_model=t.CharacterOut, status_code=201)
def create_character(channel_id: str, body: t.CharacterIn, db: DB, ws: WS):
    return _char_out(svc.create_character(db, channel_id, body.model_dump()), ws)


@router.get("/characters/{character_id}", response_model=t.CharacterOut)
def get_character(character_id: str, db: DB, ws: WS):
    return _char_out(svc.get_or_404(db, Character, character_id, "Character"), ws)


@router.patch("/characters/{character_id}", response_model=t.CharacterOut)
def update_character(character_id: str, body: t.CharacterUpdate, db: DB, ws: WS):
    return _char_out(svc.update_character(db, character_id, _dump(body)), ws)


@router.post("/characters/{character_id}/archive", response_model=t.CharacterOut)
def archive_character(character_id: str, db: DB, ws: WS):
    return _char_out(svc.archive(db, Character, character_id, "Character"), ws)


@router.get("/channels/{channel_id}/relationships", response_model=list[t.RelationshipOut])
def list_relationships(channel_id: str, db: DB):
    return svc.list_relationships(db, channel_id)


@router.post("/channels/{channel_id}/relationships", response_model=t.RelationshipOut, status_code=201)
def create_relationship(channel_id: str, body: t.RelationshipIn, db: DB):
    return svc.create_relationship(db, channel_id, body.model_dump())


@router.patch("/relationships/{rel_id}", response_model=t.RelationshipOut)
def update_relationship(rel_id: str, body: t.RelationshipUpdate, db: DB):
    return svc.update_relationship(db, rel_id, _dump(body))


@router.delete("/relationships/{rel_id}", status_code=204)
def delete_relationship(rel_id: str, db: DB):
    svc.delete_relationship(db, rel_id)
    return Response(status_code=204)


@router.post("/characters/{character_id}/references", response_model=t.ReferenceOut, status_code=201)
def upload_reference(
    character_id: str,
    request: Request,
    db: DB,
    ws: WS,
    ff: FF,
    file: Annotated[UploadFile, File()],
    kind: Annotated[str, Form()] = "face",
    label: Annotated[str, Form()] = "",
):
    max_bytes = request.app.state.settings.max_upload_mb * 1024 * 1024
    return _ref_out(svc.add_reference(db, ws, ff, character_id, file, kind, label, max_bytes), ws)


@router.patch("/references/{ref_id}", response_model=t.ReferenceOut)
def update_reference(ref_id: str, body: t.ReferenceUpdate, db: DB, ws: WS):
    return _ref_out(svc.update_reference(db, ref_id, _dump(body)), ws)


@router.delete("/references/{ref_id}", status_code=204)
def delete_reference(ref_id: str, db: DB, ws: WS):
    svc.delete_reference(db, ws, ref_id)
    return Response(status_code=204)


@router.get("/references/{ref_id}/content")
def reference_content(ref_id: str, db: DB, ws: WS):
    r = svc.get_or_404(db, CharacterReferenceAsset, ref_id, "Reference")
    if not ws.exists(r.relative_path):
        raise NotFoundError("Reference file is missing on disk")
    return FileResponse(ws.resolve(r.relative_path))


# ---- locations ---------------------------------------------------------------------------------------------
@router.get("/channels/{channel_id}/locations", response_model=list[t.LocationOut])
def list_locations(channel_id: str, db: DB, include_archived: bool = False):
    return svc.list_locations(db, channel_id, include_archived)


@router.post("/channels/{channel_id}/locations", response_model=t.LocationOut, status_code=201)
def create_location(channel_id: str, body: t.LocationIn, db: DB):
    return svc.create_location(db, channel_id, body.model_dump())


@router.patch("/locations/{location_id}", response_model=t.LocationOut)
def update_location(location_id: str, body: t.LocationUpdate, db: DB):
    return svc.update_location(db, location_id, _dump(body))


@router.post("/locations/{location_id}/archive", response_model=t.LocationOut)
def archive_location(location_id: str, db: DB):
    return svc.archive(db, WorldLocation, location_id, "Location")


# ---- episodes -------------------------------------------------------------------------------------------------
def _ep_out(ep: Episode, detail: bool = False):
    cls = t.EpisodeDetail if detail else t.EpisodeOut
    out = cls.model_validate(ep)
    out.character_ids = [c.id for c in ep.characters]
    out.location_ids = [loc.id for loc in ep.locations]
    out.scene_count = len(ep.scenes)
    return out


@router.get("/channels/{channel_id}/episodes", response_model=list[t.EpisodeOut])
def list_episodes(
    channel_id: str,
    db: DB,
    series_id: str | None = None,
    status: str | None = None,
    include_archived: bool = False,
):
    return [_ep_out(e) for e in svc.list_episodes(db, channel_id, series_id, status, include_archived)]


@router.post("/channels/{channel_id}/episodes", response_model=t.EpisodeDetail, status_code=201)
def create_episode(channel_id: str, body: t.EpisodeCreate, db: DB):
    return _ep_out(svc.create_episode(db, channel_id, body.model_dump()), True)


@router.get("/episodes/{episode_id}", response_model=t.EpisodeDetail)
def get_episode(episode_id: str, db: DB):
    return _ep_out(svc.get_or_404(db, Episode, episode_id, "Episode"), True)


@router.patch("/episodes/{episode_id}", response_model=t.EpisodeDetail)
def update_episode(episode_id: str, body: t.EpisodeBrief, db: DB):
    return _ep_out(svc.update_episode(db, episode_id, _dump(body)), True)


@router.post("/episodes/{episode_id}/archive", response_model=t.EpisodeDetail)
def archive_episode(episode_id: str, db: DB):
    return _ep_out(svc.archive(db, Episode, episode_id, "Episode"), True)


@router.post("/episodes/{episode_id}/status", response_model=t.EpisodeDetail)
def change_status(episode_id: str, body: t.StatusChange, db: DB):
    return _ep_out(svc.change_status(db, episode_id, body.status, body.note), True)


@router.put("/episodes/{episode_id}/script", response_model=t.EpisodeDetail)
def save_script(episode_id: str, body: dict, db: DB):
    return _ep_out(svc.save_script(db, episode_id, str(body.get("script", ""))), True)


@router.get("/episodes/{episode_id}/checklist", response_model=list[t.ChecklistItem])
def checklist(episode_id: str, db: DB):
    return svc.checklist(db, episode_id)


@router.post("/episodes/{episode_id}/video-project", response_model=t.EpisodeDetail, status_code=201)
def create_video_project(episode_id: str, db: DB, ws: WS):
    return _ep_out(svc.create_video_project(db, ws, episode_id), True)


@router.post("/episodes/{episode_id}/scenes", response_model=t.SceneOut, status_code=201)
def create_scene(episode_id: str, body: t.SceneIn, db: DB):
    return svc.create_scene(db, episode_id, body.model_dump())


@router.patch("/episode-scenes/{scene_id}", response_model=t.SceneOut)
def update_scene(scene_id: str, body: t.SceneUpdate, db: DB):
    return svc.update_scene(db, scene_id, _dump(body))


@router.delete("/episode-scenes/{scene_id}", status_code=204)
def delete_scene(scene_id: str, db: DB):
    svc.delete_scene(db, scene_id)
    return Response(status_code=204)


@router.put("/episode-scenes/{scene_id}/storyboard", response_model=t.SceneOut)
def save_storyboard(scene_id: str, body: t.StoryboardIn, db: DB):
    return svc.save_storyboard(db, scene_id, body.storyboard, [s.model_dump() for s in body.shots])


@router.put("/episode-scenes/{scene_id}/dialogue", response_model=t.SceneOut)
def replace_dialogue(scene_id: str, body: t.DialogueReplace, db: DB):
    return svc.replace_dialogue(db, scene_id, [ln.model_dump() for ln in body.lines])


# ---- prompt packs (copy to an external AI, paste the result back) --------------------------------------------
@router.post("/channels/{channel_id}/episode-prompt")
def episode_prompt(channel_id: str, body: t.EpisodePromptIn, db: DB) -> dict:
    return {
        "prompt": pack_svc.episode_prompt(db, channel_id, body.topic, body.target_seconds, body.shot_count)
    }


@router.post("/channels/{channel_id}/episodes/import-preview")
def import_preview(channel_id: str, body: t.EpisodeImportIn, db: DB) -> dict:
    parsed = pack_svc.preview_import(db, channel_id, body.text)
    return {
        "title": parsed.fields["title"],
        "scene_count": len(parsed.scenes),
        "total_seconds": sum(s.duration_seconds for s in parsed.scenes),
        "warnings": parsed.warnings,
    }


@router.post("/channels/{channel_id}/episodes/import", status_code=201)
def import_episode(channel_id: str, body: t.EpisodeImportIn, db: DB) -> dict:
    if not body.series_id:
        raise NotFoundError("series_id is required")
    ep, warnings = pack_svc.import_episode(db, channel_id, body.series_id, body.text)
    return {"episode_id": ep.id, "warnings": warnings}


@router.get("/episode-scenes/{scene_id}/prompts")
def scene_prompts(scene_id: str, db: DB) -> dict:
    return pack_svc.shot_prompts(db, scene_id)


@router.get("/episodes/{episode_id}/voice-script")
def episode_voice_script(episode_id: str, db: DB) -> dict:
    return {"text": pack_svc.voice_script(db, episode_id)}
