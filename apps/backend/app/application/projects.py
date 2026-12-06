from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationFailed
from app.domain import presets
from app.infrastructure.workspace import Workspace
from app.models import MediaAsset, Project, RenderTask, Scene, Subtitle

ACTIVE = ("PENDING", "RUNNING")


def _validate_settings(data: dict) -> None:
    if "aspect_ratio" in data and data["aspect_ratio"] not in presets.ASPECT_PRESETS:
        raise ValidationFailed(f"aspect_ratio must be one of {list(presets.ASPECT_PRESETS)}")
    if "transition" in data and data["transition"] not in presets.TRANSITIONS:
        raise ValidationFailed(f"transition must be one of {list(presets.TRANSITIONS)}")
    if "image_fit" in data and data["image_fit"] not in ("contain", "cover"):
        raise ValidationFailed("image_fit must be 'contain' or 'cover'")
    for dim in ("width", "height"):
        if dim in data and not presets.MIN_DIM <= data[dim] <= presets.MAX_DIM:
            raise ValidationFailed(f"{dim} must be {presets.MIN_DIM}-{presets.MAX_DIM}")
        if dim in data and data[dim] % 2:
            raise ValidationFailed(f"{dim} must be even (H.264 requirement)")
    if "fps" in data and not presets.MIN_FPS <= data["fps"] <= presets.MAX_FPS:
        raise ValidationFailed(f"fps must be {presets.MIN_FPS}-{presets.MAX_FPS}")


def list_projects(db: Session, channel_id: str | None = None) -> list[Project]:
    q = select(Project).order_by(Project.updated_at.desc())
    if channel_id:
        q = q.where(Project.channel_id == channel_id)
    return list(db.scalars(q))


def get_project(db: Session, project_id: str) -> Project:
    p = db.get(Project, project_id)
    if p is None:
        raise NotFoundError("Project not found")
    return p


def create_project(db: Session, ws: Workspace, data: dict) -> Project:
    from app.application.channels import get_channel

    get_channel(db, data["channel_id"])
    if "width" not in data or "height" not in data:
        data["width"], data["height"] = presets.preset_resolution(data.get("aspect_ratio", "9:16"))
    _validate_settings(data)
    p = Project(**data)
    db.add(p)
    db.commit()
    ws.project_dir(p.id)
    return p


def update_project(db: Session, project_id: str, data: dict) -> Project:
    p = get_project(db, project_id)
    # Choosing an aspect ratio without explicit size resets to that preset's resolution.
    if "aspect_ratio" in data and "width" not in data and "height" not in data:
        data["width"], data["height"] = presets.preset_resolution(data["aspect_ratio"])
    _validate_settings(data)
    if data.get("music_asset_id"):
        asset = db.get(MediaAsset, data["music_asset_id"])
        if asset is None or asset.project_id != p.id or asset.kind != "audio":
            raise ValidationFailed("music_asset_id must be an audio asset of this project")
    for k, v in data.items():
        setattr(p, k, v)
    db.commit()
    return p


def delete_project(db: Session, ws: Workspace, project_id: str) -> None:
    p = get_project(db, project_id)
    if db.scalar(select(RenderTask.id).where(RenderTask.project_id == p.id, RenderTask.status.in_(ACTIVE))):
        raise ConflictError("A render is in progress for this project")
    db.query(RenderTask).filter(RenderTask.project_id == p.id).delete()
    db.delete(p)
    db.commit()
    ws.delete_tree(ws.root / "projects" / project_id)


# ---- scenes ---------------------------------------------------------------
def _check_asset(db: Session, project_id: str, asset_id: str | None, kind: str) -> None:
    if asset_id is None:
        return
    a = db.get(MediaAsset, asset_id)
    allowed = ("image", "video") if kind == "visual" else (kind,)
    if a is None or a.project_id != project_id or a.kind not in allowed:
        raise ValidationFailed(f"Asset must be an existing {' or '.join(allowed)} asset of this project")


def _check_duration(d: float) -> None:
    if not presets.MIN_SCENE_SECONDS <= d <= presets.MAX_SCENE_SECONDS:
        raise ValidationFailed(
            f"duration_seconds must be {presets.MIN_SCENE_SECONDS}-{presets.MAX_SCENE_SECONDS}"
        )


def _set_subtitle(scene: Scene, text: str | None) -> None:
    if text is None:
        return
    if text.strip():
        if scene.subtitles:
            scene.subtitles[0].text = text
            for extra in scene.subtitles[1:]:
                scene.subtitles.remove(extra)
        else:
            scene.subtitles.append(Subtitle(text=text, start_ms=0, end_ms=None))
    else:
        scene.subtitles.clear()


def _renumber(db: Session, project_id: str) -> None:
    scenes = db.scalars(select(Scene).where(Scene.project_id == project_id).order_by(Scene.position)).all()
    for i, s in enumerate(scenes):
        s.position = i


def create_scene(db: Session, project_id: str, data: dict) -> Scene:
    p = get_project(db, project_id)
    subtitle_text = data.pop("subtitle_text", None)
    _check_duration(data.get("duration_seconds", 3.0))
    _check_asset(db, p.id, data.get("image_asset_id"), "visual")
    _check_asset(db, p.id, data.get("voice_asset_id"), "audio")
    scene = Scene(project_id=p.id, position=len(p.scenes), **data)
    _set_subtitle(scene, subtitle_text)
    db.add(scene)
    db.commit()
    return scene


def get_scene(db: Session, project_id: str, scene_id: str) -> Scene:
    s = db.get(Scene, scene_id)
    if s is None or s.project_id != project_id:
        raise NotFoundError("Scene not found")
    return s


def update_scene(db: Session, project_id: str, scene_id: str, data: dict) -> Scene:
    s = get_scene(db, project_id, scene_id)
    subtitle_text = data.pop("subtitle_text", None)
    if "duration_seconds" in data:
        _check_duration(data["duration_seconds"])
    if "image_asset_id" in data:
        _check_asset(db, project_id, data["image_asset_id"], "visual")
    if "voice_asset_id" in data:
        _check_asset(db, project_id, data["voice_asset_id"], "audio")
    new_pos = data.pop("position", None)
    if "image_asset_id" in data and data["image_asset_id"] != s.image_asset_id:
        s.revision += 1  # new visual = new take; earlier approval no longer applies
        s.review_status, s.review_note = "draft", ""
    for k, v in data.items():
        setattr(s, k, v)
    _set_subtitle(s, subtitle_text)
    if new_pos is not None:
        siblings = [x for x in get_project(db, project_id).scenes if x.id != s.id]
        new_pos = max(0, min(new_pos, len(siblings)))
        siblings.insert(new_pos, s)
        for i, x in enumerate(siblings):
            x.position = i
    db.commit()
    return s


def review_scene(db: Session, project_id: str, scene_id: str, status: str, note: str) -> Scene:
    s = get_scene(db, project_id, scene_id)
    note = note.strip()
    if status == "approved" and not s.image_asset_id:
        raise ValidationFailed("Cannot approve a shot that has no image or clip")
    if status == "rejected" and not note:
        raise ValidationFailed("Say why the shot is rejected so it can be redone")
    s.review_status, s.review_note = status, note
    db.commit()
    return s


def delete_scene(db: Session, project_id: str, scene_id: str) -> None:
    s = get_scene(db, project_id, scene_id)
    db.delete(s)
    db.flush()
    _renumber(db, project_id)
    db.commit()
