import logging
import threading

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError, ConflictError, NotFoundError, ValidationFailed
from app.domain.ass import build_ass
from app.domain.timeline import OverlayInput, SceneInput, SfxInput, plan_timeline
from app.infrastructure.ffmpeg import FFmpegAdapter, RenderCancelled, RenderSpec
from app.infrastructure.task_runner import TaskRunner
from app.infrastructure.workspace import Workspace
from app.models import MediaAsset, Project, RenderTask
from app.models.base import utcnow

log = logging.getLogger(__name__)
ACTIVE = ("PENDING", "RUNNING")


def get_task(db: Session, task_id: str) -> RenderTask:
    t = db.get(RenderTask, task_id)
    if t is None:
        raise NotFoundError("Task not found")
    return t


def list_tasks(db: Session, project_id: str | None = None, limit: int = 100) -> list[RenderTask]:
    q = select(RenderTask).order_by(RenderTask.created_at.desc()).limit(limit)
    if project_id:
        q = q.where(RenderTask.project_id == project_id)
    return list(db.scalars(q))


def recover_interrupted(factory: sessionmaker[Session]) -> int:
    """Tasks left active by a previous process can never finish; mark them failed."""
    with factory() as db:
        res = db.execute(
            update(RenderTask)
            .where(RenderTask.status.in_(ACTIVE))
            .values(status="FAILED", error="Interrupted by application restart", completed_at=utcnow())
        )
        db.commit()
        return res.rowcount or 0


def _resolve_asset(
    db: Session, ws: Workspace, ff: FFmpegAdapter, asset_id: str | None, problems: list[str]
) -> str | None:
    if not asset_id:
        return None
    a = db.get(MediaAsset, asset_id)
    if a is None or not ws.exists(a.relative_path):
        problems.append(a.original_name if a else asset_id)
        return None
    path = ws.resolve(a.relative_path)
    try:  # pre-flight: the file may have been altered since import
        info = ff.probe(path)
        ok = bool(info.width and info.height) if a.kind in ("image", "video") else info.has_audio
    except AppError:
        ok = False
    if not ok:
        problems.append(f"{a.original_name} (unreadable or corrupt)")
        return None
    return str(path)


def prepare_spec(db: Session, ws: Workspace, ff: FFmpegAdapter, project: Project) -> RenderSpec:
    if not project.scenes:
        raise ValidationFailed("Add at least one scene before rendering")
    missing: list[str] = []
    scenes = []
    for s in project.scenes:
        visual = db.get(MediaAsset, s.image_asset_id) if s.image_asset_id else None
        scenes.append(
            SceneInput(
                duration=s.duration_seconds,
                image_path=_resolve_asset(db, ws, ff, s.image_asset_id, missing),
                voice_path=_resolve_asset(db, ws, ff, s.voice_asset_id, missing),
                subtitles=[(st.text, st.start_ms, st.end_ms) for st in s.subtitles],
                is_video=bool(visual and visual.kind == "video"),
            )
        )
    music = _resolve_asset(db, ws, ff, project.music_asset_id, missing)
    overlays, sfx = [], []
    for o in project.overlays:
        path = _resolve_asset(db, ws, ff, o.asset_id, missing)
        if path:
            overlays.append(
                OverlayInput(path, o.x, o.y, o.width, o.height, o.start_seconds, o.end_seconds, o.opacity)
            )
    for e in project.sound_effects:
        path = _resolve_asset(db, ws, ff, e.asset_id, missing)
        if path:
            sfx.append(SfxInput(path, e.start_seconds, e.duration_seconds, e.volume))
    if missing:
        raise ValidationFailed("Missing or unreadable media files: " + ", ".join(sorted(set(missing))))
    try:
        timeline = plan_timeline(
            scenes,
            project.transition,
            project.transition_duration,
            music,
            project.music_volume,
            project.subtitles_enabled,
            overlays,
            sfx,
        )
    except ValueError as exc:
        raise ValidationFailed(str(exc)) from exc
    has_subs = any(c.subtitles for c in timeline.clips)
    return RenderSpec(
        timeline, project.width, project.height, project.fps, project.image_fit, has_subs, "subs.ass"
    )


def start_render(
    db: Session,
    factory: sessionmaker[Session],
    ws: Workspace,
    ff: FFmpegAdapter,
    runner: TaskRunner,
    project_id: str,
    require_approved: bool = False,
) -> RenderTask:
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project not found")
    if db.scalar(
        select(RenderTask.id).where(RenderTask.project_id == project_id, RenderTask.status.in_(ACTIVE))
    ):
        raise ConflictError("A render is already in progress for this project")
    if require_approved:
        pending = [str(i + 1) for i, sc in enumerate(project.scenes) if sc.review_status != "approved"]
        if pending:
            raise ValidationFailed("Shots not approved yet: " + ", ".join(pending))
    ff.check()  # clear error if FFmpeg is missing; never simulate success
    spec = prepare_spec(db, ws, ff, project)
    task = RenderTask(
        project_id=project_id,
        current_step="Queued",
        settings_snapshot={
            "width": spec.width,
            "height": spec.height,
            "fps": spec.fps,
            "aspect_ratio": project.aspect_ratio,
            "scenes": len(spec.timeline.clips),
            "duration_seconds": spec.timeline.total_duration,
            "transition": spec.timeline.transition,
            "image_fit": spec.image_fit,
            "music": bool(spec.timeline.music_path),
            "overlays": len(spec.timeline.overlays),
            "sound_effects": len(spec.timeline.sfx),
        },
    )
    db.add(task)
    db.commit()
    task_id = task.id
    runner.submit(task_id, lambda cancel: _run_job(factory, ws, ff, task_id, project_id, spec, cancel))
    return task


def cancel_task(db: Session, runner: TaskRunner, task_id: str) -> RenderTask:
    t = get_task(db, task_id)
    if t.status not in ACTIVE:
        raise ConflictError(f"Task is already {t.status}")
    if not runner.request_cancel(task_id):  # not owned by this process
        t.status, t.completed_at, t.message = "CANCELLED", utcnow(), "Cancelled"
        db.commit()
    else:
        t.message = "Cancellation requested"
        db.commit()
    return t


def _update(factory: sessionmaker[Session], task_id: str, **values) -> None:  # noqa: ANN003
    with factory() as db:
        db.execute(update(RenderTask).where(RenderTask.id == task_id).values(**values))
        db.commit()


def _run_job(
    factory: sessionmaker[Session],
    ws: Workspace,
    ff: FFmpegAdapter,
    task_id: str,
    project_id: str,
    spec: RenderSpec,
    cancel: threading.Event,
) -> None:
    if cancel.is_set():
        _update(factory, task_id, status="CANCELLED", completed_at=utcnow(), message="Cancelled before start")
        return
    _update(factory, task_id, status="RUNNING", started_at=utcnow(), current_step="Preparing")
    temp = ws.make_temp_dir(project_id, task_id)
    final = ws.render_output_path(project_id, task_id)
    part = temp / "output.part.mp4"
    try:
        if spec.has_subtitles:
            cues = [c for clip in spec.timeline.clips for c in clip.subtitles]
            (temp / spec.ass_filename).write_text(build_ass(cues, spec.width, spec.height), encoding="utf-8")
        args = ff.build_render_args(spec, part)
        _update(factory, task_id, current_step="Encoding")
        last = [0.0]

        def on_progress(pct: float) -> None:
            if pct - last[0] >= 1.0:
                last[0] = pct
                _update(factory, task_id, progress=round(pct, 1))

        ff.run_render(args, spec.timeline.total_duration, temp, on_progress, cancel)
        if not part.is_file() or part.stat().st_size == 0:
            raise AppError("FFmpeg finished without producing an output file")
        part.replace(final)
        _update(
            factory,
            task_id,
            status="COMPLETED",
            progress=100.0,
            current_step="Done",
            message="Render complete",
            output_relative_path=ws.relative(final),
            completed_at=utcnow(),
        )
    except RenderCancelled:
        _update(
            factory,
            task_id,
            status="CANCELLED",
            current_step="Cancelled",
            message="Cancelled by user",
            completed_at=utcnow(),
        )
    except Exception as exc:
        log.exception("Render %s failed", task_id)
        msg = exc.message if isinstance(exc, AppError) else f"{type(exc).__name__}: {exc}"
        _update(
            factory, task_id, status="FAILED", current_step="Failed", error=msg[:4000], completed_at=utcnow()
        )
    finally:
        ws.delete_tree(temp)
