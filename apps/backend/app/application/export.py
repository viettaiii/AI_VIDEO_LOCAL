"""Quality check and publish metadata for a completed render."""

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.domain.export import EXPORT_PRESETS, qc_checks
from app.infrastructure.ffmpeg import FFmpegAdapter
from app.infrastructure.workspace import Workspace
from app.models import Project, RenderTask


def _completed(db: Session, ws: Workspace, task: RenderTask) -> Project:
    if (
        task.status != "COMPLETED"
        or not task.output_relative_path
        or not ws.exists(task.output_relative_path)
    ):
        raise NotFoundError("No rendered file available for this task")
    project = db.get(Project, task.project_id)
    if project is None:
        raise NotFoundError("Project not found")
    return project


def run_qc(db: Session, ws: Workspace, ff: FFmpegAdapter, task: RenderTask) -> dict:
    project = _completed(db, ws, task)
    info = ff.probe(ws.resolve(task.output_relative_path))
    snap = task.settings_snapshot
    preset = next((p for p in EXPORT_PRESETS.values() if p["aspect_ratio"] == snap.get("aspect_ratio")), None)
    checks = qc_checks(
        width=info.width,
        height=info.height,
        fps=info.fps,
        duration=info.duration,
        video_codec=info.codec if info.has_video else None,
        audio_codec=info.audio_codec,
        pix_fmt=info.pix_fmt,
        expected_w=snap["width"],
        expected_h=snap["height"],
        expected_fps=snap["fps"],
        expected_duration=snap["duration_seconds"],
        max_seconds=preset["recommended_max_seconds"] if preset else None,
    )
    return {
        "project_id": project.id,
        "passed": all(c.ok for c in checks),
        "checks": [c.__dict__ for c in checks],
    }


def build_metadata(db: Session, ws: Workspace, ff: FFmpegAdapter, task: RenderTask) -> dict:
    project = _completed(db, ws, task)
    qc = run_qc(db, ws, ff, task)
    info = ff.probe(ws.resolve(task.output_relative_path))
    tags = [t if t.startswith("#") else f"#{t}" for t in project.publish_hashtags]
    return {
        "title": project.publish_title or project.name,
        "caption": project.publish_caption or project.description,
        "hashtags": tags,
        "file": f"{task.id}.mp4",
        "video": {
            "width": info.width,
            "height": info.height,
            "fps": info.fps,
            "duration_seconds": info.duration,
            "video_codec": info.codec,
            "audio_codec": info.audio_codec,
        },
        "qc_passed": qc["passed"],
        "qc_failed_checks": [c["label"] for c in qc["checks"] if not c["ok"]],
        "status": "not published: upload manually after your own review",
    }
