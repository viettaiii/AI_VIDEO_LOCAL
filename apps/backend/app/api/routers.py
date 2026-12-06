import shutil
from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import __version__
from app.api import schemas as s
from app.api.deps import get_db, get_ffmpeg, get_runner, get_workspace
from app.application import assets as assets_svc
from app.application import channels as channels_svc
from app.application import export as export_svc
from app.application import projects as projects_svc
from app.application import render as render_svc
from app.application import tracks as tracks_svc
from app.core.errors import MediaToolError, NotFoundError, ValidationFailed
from app.domain.export import EXPORT_PRESETS
from app.infrastructure.ffmpeg import FFmpegAdapter
from app.infrastructure.task_runner import TaskRunner
from app.infrastructure.workspace import Workspace
from app.models import AppSetting, Project, Scene

DB = Annotated[Session, Depends(get_db)]
WS = Annotated[Workspace, Depends(get_workspace)]
FF = Annotated[FFmpegAdapter, Depends(get_ffmpeg)]
RUNNER = Annotated[TaskRunner, Depends(get_runner)]

router = APIRouter(prefix="/api")

ALLOWED_SETTINGS = {"default_aspect_ratio": {"9:16", "16:9", "1:1"}, "default_fps": None}


# ---- health / system -------------------------------------------------------
@router.get("/health")
def health(db: DB, ff: FF) -> dict:
    db.execute(text("SELECT 1"))
    try:
        media = {"available": True, **ff.check()}
    except MediaToolError as exc:
        media = {"available": False, "error": exc.message}
    return {"status": "ok", "version": __version__, "database": "ok", "media_tools": media}


@router.get("/system")
def system_info(ws: WS, ff: FF) -> dict:
    usage = shutil.disk_usage(ws.root)
    try:
        media = {"available": True, **ff.check()}
    except MediaToolError as exc:
        media = {"available": False, "error": exc.message}
    return {
        "workspace_root": str(ws.root),
        "disk_free_gb": round(usage.free / 1e9, 1),
        "disk_total_gb": round(usage.total / 1e9, 1),
        "media_tools": media,
    }


@router.get("/settings")
def get_settings_values(db: DB) -> dict[str, str]:
    return {r.key: r.value for r in db.query(AppSetting).all()}


@router.put("/settings/{key}")
def put_setting(key: str, body: s.SettingValue, db: DB) -> dict[str, str]:
    if key not in ALLOWED_SETTINGS:
        raise NotFoundError("Unknown setting")
    allowed = ALLOWED_SETTINGS[key]
    if allowed is not None and body.value not in allowed:
        raise ValidationFailed(f"{key} must be one of {sorted(allowed)}")
    if key == "default_fps" and not (body.value.isdigit() and 1 <= int(body.value) <= 60):
        raise ValidationFailed("default_fps must be 1-60")
    row = db.get(AppSetting, key)
    if row:
        row.value = body.value
    else:
        db.add(AppSetting(key=key, value=body.value))
    db.commit()
    return {key: body.value}


# ---- channels --------------------------------------------------------------
@router.get("/channels", response_model=list[s.ChannelOut])
def list_channels(db: DB, include_archived: bool = False):
    return channels_svc.list_channels(db, include_archived)


@router.post("/channels", response_model=s.ChannelOut, status_code=201)
def create_channel(body: s.ChannelIn, db: DB):
    return channels_svc.create_channel(db, body.model_dump())


@router.get("/channels/{channel_id}", response_model=s.ChannelOut)
def get_channel(channel_id: str, db: DB):
    return channels_svc.get_channel(db, channel_id)


@router.patch("/channels/{channel_id}", response_model=s.ChannelOut)
def update_channel(channel_id: str, body: s.ChannelUpdate, db: DB):
    return channels_svc.update_channel(db, channel_id, body.model_dump(exclude_unset=True))


@router.delete("/channels/{channel_id}", status_code=204)
def delete_channel(channel_id: str, db: DB):
    channels_svc.delete_channel(db, channel_id)
    return Response(status_code=204)


# ---- projects --------------------------------------------------------------
def _scene_out(scene: Scene) -> s.SceneOut:
    out = s.SceneOut.model_validate(scene)
    out.subtitle_text = scene.subtitles[0].text if scene.subtitles else ""
    return out


def _asset_out(a, ws: Workspace) -> s.AssetOut:
    out = s.AssetOut.model_validate(a)
    out.missing = assets_svc.asset_is_missing(ws, a)
    return out


def _detail(p: Project, ws: Workspace) -> s.ProjectDetail:
    base = s.ProjectOut.model_validate(p).model_dump()
    return s.ProjectDetail(
        **base,
        scenes=[_scene_out(sc) for sc in p.scenes],
        assets=[_asset_out(a, ws) for a in p.assets],
        overlays=[s.OverlayOut.model_validate(o) for o in p.overlays],
        sound_effects=[s.SfxOut.model_validate(e) for e in p.sound_effects],
    )


@router.get("/projects", response_model=list[s.ProjectOut])
def list_projects(db: DB, channel_id: str | None = None):
    return projects_svc.list_projects(db, channel_id)


@router.post("/projects", response_model=s.ProjectOut, status_code=201)
def create_project(body: s.ProjectIn, db: DB, ws: WS):
    data = body.model_dump(exclude_none=True)
    return projects_svc.create_project(db, ws, data)


@router.get("/projects/{project_id}", response_model=s.ProjectDetail)
def get_project(project_id: str, db: DB, ws: WS):
    return _detail(projects_svc.get_project(db, project_id), ws)


@router.patch("/projects/{project_id}", response_model=s.ProjectDetail)
def update_project(project_id: str, body: s.ProjectUpdate, db: DB, ws: WS):
    data = body.model_dump(exclude_unset=True)
    for non_nullable in ("name", "aspect_ratio", "fps", "image_fit", "transition", "subtitles_enabled"):
        if non_nullable in data and data[non_nullable] is None:
            raise ValidationFailed(f"{non_nullable} cannot be null")
    return _detail(projects_svc.update_project(db, project_id, data), ws)


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: str, db: DB, ws: WS):
    projects_svc.delete_project(db, ws, project_id)
    return Response(status_code=204)


# ---- scenes ----------------------------------------------------------------
@router.post("/projects/{project_id}/scenes", response_model=s.SceneOut, status_code=201)
def create_scene(project_id: str, body: s.SceneIn, db: DB):
    return _scene_out(projects_svc.create_scene(db, project_id, body.model_dump()))


@router.patch("/projects/{project_id}/scenes/{scene_id}", response_model=s.SceneOut)
def update_scene(project_id: str, scene_id: str, body: s.SceneUpdate, db: DB):
    data = body.model_dump(exclude_unset=True)
    if data.get("duration_seconds", 1) is None:
        raise ValidationFailed("duration_seconds cannot be null")
    return _scene_out(projects_svc.update_scene(db, project_id, scene_id, data))


@router.post("/projects/{project_id}/scenes/{scene_id}/review", response_model=s.SceneOut)
def review_scene(project_id: str, scene_id: str, body: s.SceneReview, db: DB):
    return _scene_out(projects_svc.review_scene(db, project_id, scene_id, body.status, body.note))


@router.delete("/projects/{project_id}/scenes/{scene_id}", status_code=204)
def delete_scene(project_id: str, scene_id: str, db: DB):
    projects_svc.delete_scene(db, project_id, scene_id)
    return Response(status_code=204)


# ---- overlays (V2) and sound effects (A3) ------------------------------------
@router.post("/projects/{project_id}/overlays", response_model=s.OverlayOut, status_code=201)
def create_overlay(project_id: str, body: s.OverlayIn, db: DB):
    return tracks_svc.create_overlay(db, project_id, body.model_dump())


@router.patch("/projects/{project_id}/overlays/{overlay_id}", response_model=s.OverlayOut)
def update_overlay(project_id: str, overlay_id: str, body: s.OverlayUpdate, db: DB):
    return tracks_svc.update_overlay(db, project_id, overlay_id, body.model_dump(exclude_none=True))


@router.delete("/projects/{project_id}/overlays/{overlay_id}", status_code=204)
def delete_overlay(project_id: str, overlay_id: str, db: DB):
    tracks_svc.delete_overlay(db, project_id, overlay_id)
    return Response(status_code=204)


@router.post("/projects/{project_id}/sound-effects", response_model=s.SfxOut, status_code=201)
def create_sfx(project_id: str, body: s.SfxIn, db: DB):
    return tracks_svc.create_sfx(db, project_id, body.model_dump())


@router.patch("/projects/{project_id}/sound-effects/{sfx_id}", response_model=s.SfxOut)
def update_sfx(project_id: str, sfx_id: str, body: s.SfxUpdate, db: DB):
    return tracks_svc.update_sfx(db, project_id, sfx_id, body.model_dump(exclude_none=True))


@router.delete("/projects/{project_id}/sound-effects/{sfx_id}", status_code=204)
def delete_sfx(project_id: str, sfx_id: str, db: DB):
    tracks_svc.delete_sfx(db, project_id, sfx_id)
    return Response(status_code=204)


# ---- assets ----------------------------------------------------------------
@router.get("/projects/{project_id}/assets", response_model=list[s.AssetOut])
def list_assets(project_id: str, db: DB, ws: WS, kind: str | None = None):
    projects_svc.get_project(db, project_id)
    return [_asset_out(a, ws) for a in assets_svc.list_assets(db, project_id, kind)]


@router.post("/projects/{project_id}/assets", response_model=s.AssetOut, status_code=201)
def upload_asset(
    project_id: str, request: Request, db: DB, ws: WS, ff: FF, file: Annotated[UploadFile, File()]
):
    max_bytes = request.app.state.settings.max_upload_mb * 1024 * 1024
    return _asset_out(assets_svc.import_upload(db, ws, ff, project_id, file, max_bytes), ws)


@router.get("/projects/{project_id}/assets/{asset_id}/content")
def asset_content(project_id: str, asset_id: str, db: DB, ws: WS):
    a = assets_svc.get_asset(db, project_id, asset_id)
    if not ws.exists(a.relative_path):
        raise NotFoundError("Asset file is missing on disk")
    return FileResponse(ws.resolve(a.relative_path))


@router.delete("/projects/{project_id}/assets/{asset_id}", status_code=204)
def delete_asset(project_id: str, asset_id: str, db: DB, ws: WS):
    assets_svc.delete_asset(db, ws, project_id, asset_id)
    return Response(status_code=204)


# ---- render tasks ----------------------------------------------------------
@router.post("/projects/{project_id}/render", response_model=s.TaskOut, status_code=202)
def start_render(
    project_id: str, request: Request, db: DB, ws: WS, ff: FF, runner: RUNNER, require_approved: bool = False
):
    return render_svc.start_render(
        db, request.app.state.session_factory, ws, ff, runner, project_id, require_approved
    )


@router.get("/tasks", response_model=list[s.TaskOut])
def list_tasks(db: DB, project_id: str | None = None):
    return render_svc.list_tasks(db, project_id)


@router.get("/tasks/{task_id}", response_model=s.TaskOut)
def get_task(task_id: str, db: DB):
    return render_svc.get_task(db, task_id)


@router.post("/tasks/{task_id}/cancel", response_model=s.TaskOut)
def cancel_task(task_id: str, db: DB, runner: RUNNER):
    return render_svc.cancel_task(db, runner, task_id)


@router.get("/export-presets")
def export_presets() -> dict:
    return EXPORT_PRESETS


@router.post("/projects/{project_id}/apply-preset", response_model=s.ProjectOut)
def apply_preset(project_id: str, body: s.PresetIn, db: DB):
    preset = EXPORT_PRESETS.get(body.preset)
    if preset is None:
        raise ValidationFailed(f"Unknown preset {body.preset!r}")
    data = {k: preset[k] for k in ("aspect_ratio", "width", "height", "fps")}
    return projects_svc.update_project(db, project_id, data)


@router.get("/tasks/{task_id}/qc")
def task_qc(task_id: str, db: DB, ws: WS, ff: FF) -> dict:
    return export_svc.run_qc(db, ws, ff, render_svc.get_task(db, task_id))


@router.get("/tasks/{task_id}/metadata")
def task_metadata(task_id: str, db: DB, ws: WS, ff: FF):
    data = export_svc.build_metadata(db, ws, ff, render_svc.get_task(db, task_id))
    return JSONResponse(
        data, headers={"Content-Disposition": f'attachment; filename="{task_id}.metadata.json"'}
    )


@router.get("/tasks/{task_id}/download")
def download_render(task_id: str, db: DB, ws: WS):
    t = render_svc.get_task(db, task_id)
    if t.status != "COMPLETED" or not t.output_relative_path or not ws.exists(t.output_relative_path):
        raise NotFoundError("No rendered file available for this task")
    return FileResponse(ws.resolve(t.output_relative_path), media_type="video/mp4", filename=f"{task_id}.mp4")
