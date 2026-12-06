import logging
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, UnsafePathError, ValidationFailed
from app.infrastructure.ffmpeg import FFmpegAdapter
from app.infrastructure.workspace import Workspace
from app.models import MediaAsset, Overlay, Project, Scene, SoundEffect

log = logging.getLogger(__name__)
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
IMAGE_CODECS = {
    "png",
    "mjpeg",
    "webp",
    "bmp",
}  # ffprobe would otherwise "decode" arbitrary text as video (tty demuxer)
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}


def list_assets(db: Session, project_id: str, kind: str | None = None) -> list[MediaAsset]:
    q = select(MediaAsset).where(MediaAsset.project_id == project_id).order_by(MediaAsset.created_at)
    if kind:
        q = q.where(MediaAsset.kind == kind)
    return list(db.scalars(q))


def get_asset(db: Session, project_id: str, asset_id: str) -> MediaAsset:
    a = db.get(MediaAsset, asset_id)
    if a is None or a.project_id != project_id:
        raise NotFoundError("Asset not found")
    return a


def import_upload(
    db: Session, ws: Workspace, ff: FFmpegAdapter, project_id: str, upload: UploadFile, max_bytes: int
) -> MediaAsset:
    if db.get(Project, project_id) is None:
        raise NotFoundError("Project not found")
    original = Path(upload.filename or "upload").name  # strip any directory component
    suffix = Path(original).suffix.lower()
    if suffix in IMAGE_EXT:
        kind = "image"
    elif suffix in VIDEO_EXT:
        kind = "video"
    elif suffix in AUDIO_EXT:
        kind = "audio"
    else:
        raise ValidationFailed(
            f"Unsupported file type {suffix or '(none)'}. Images: {sorted(IMAGE_EXT)}; video: {sorted(VIDEO_EXT)}; audio: {sorted(AUDIO_EXT)}"
        )

    dest = ws.new_asset_path(project_id, kind, suffix)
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
        if kind == "image" and (
            not info.has_video or info.codec not in IMAGE_CODECS or not info.width or not info.height
        ):
            raise ValidationFailed("File is not a valid image")
        if kind == "video" and (
            not info.has_video
            or info.codec in IMAGE_CODECS
            or not info.width
            or not info.height
            or not info.duration
            or info.duration <= 0
        ):
            raise ValidationFailed("File is not a valid video clip")
        if kind == "audio" and not info.has_audio:
            raise ValidationFailed("File contains no audio stream")
    except Exception:
        dest.unlink(missing_ok=True)
        raise

    asset = MediaAsset(
        project_id=project_id,
        kind=kind,
        original_name=original[:255],
        stored_name=dest.name,
        relative_path=ws.relative(dest),
        size_bytes=size,
        duration_seconds=info.duration if kind in ("audio", "video") else None,
        width=info.width if kind != "audio" else None,
        height=info.height if kind != "audio" else None,
    )
    db.add(asset)
    db.commit()
    return asset


def asset_is_missing(ws: Workspace, asset: MediaAsset) -> bool:
    return not ws.exists(asset.relative_path)


def delete_asset(db: Session, ws: Workspace, project_id: str, asset_id: str) -> None:
    a = get_asset(db, project_id, asset_id)
    in_use = db.scalar(
        select(Scene.id).where((Scene.image_asset_id == a.id) | (Scene.voice_asset_id == a.id)).limit(1)
    )
    project = db.get(Project, project_id)
    in_tracks = db.scalar(select(Overlay.id).where(Overlay.asset_id == a.id).limit(1)) or db.scalar(
        select(SoundEffect.id).where(SoundEffect.asset_id == a.id).limit(1)
    )
    if in_use or in_tracks or (project and project.music_asset_id == a.id):
        raise ConflictError("Asset is used by the project; unassign it first")
    rel = a.relative_path
    db.delete(a)
    db.commit()
    try:
        ws.delete_file(rel)
    except UnsafePathError:  # tampered/legacy path: the row is gone, never touch files outside the workspace
        log.warning("Not deleting file with unsafe stored path for asset %s", asset_id)
